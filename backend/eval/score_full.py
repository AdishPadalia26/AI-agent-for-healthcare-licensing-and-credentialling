#!/usr/bin/env python3
"""Score mapping accuracy on the whole Weehope form against eval/gold_weehope_full.py.

Usage (from backend/):
  python eval/score_full.py                       offline: rules only, no API calls
  python eval/score_full.py --live                with the configured LLM pool
  python eval/score_full.py --live --no-guard     same, with the section guard switched off
  python eval/score_full.py --review-sheet        also write eval/gold_weehope_full.csv for human review

Outcomes per field:
  correct_auto / wrong_auto       auto-filled, right or wrong
  correct_review / wrong_review   suggested for review, right or wrong
  missed                          answerable but left blank
  ok_blank                        not answerable and left blank
  noise_review                    not answerable but suggested for review
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import re
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "eval"))
REPO = BACKEND.parent

import importlib  # noqa: E402

from credentialing.config import get_settings  # noqa: E402
from credentialing.fields import describe, extract_fields  # noqa: E402
from credentialing.llm import LocalProvider, build_llm  # noqa: E402
from credentialing.mapping import Mapper  # noqa: E402
from credentialing.normalize import normalize_date, normalize_value  # noqa: E402
from credentialing.structure import parse_address, same_state  # noqa: E402
from credentialing.retrieval import InMemoryStore  # noqa: E402

DEFAULT_RECORDS = ("synthetic_cv_3.json", "synthetic_cv_1.json")
# name: (form PDF, answer-key module, role). Logic is tuned on "tuning" forms only.
FORMS = {
    "weehope": ("samples/forms/weehope_tx_application.pdf", "gold_weehope_full", "tuning"),
    "texas": ("samples/forms/holdout/texas_lhl234.pdf", "gold_texas", "tuning"),
    "colorado": ("samples/forms/holdout/colorado.pdf", "gold_colorado", "held back"),
    "washington": ("samples/forms/holdout/washington.pdf", "gold_washington", "held back"),
}


def load_record(name: str) -> dict:
    for folder in ("samples/provider_records", "samples/personas"):
        path = REPO / folder / name
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    raise SystemExit(f"record not found: {name}")


# Same list the section mapper uses for a professional degree: physicians, dentists, podiatrists.
MEDICAL_DEGREE = re.compile(r"\b(M\.?D|D\.?O|MBBS|MBChB|D\.?D\.?S|D\.?M\.?D|D\.?P\.?M|doctor of (medicine|osteopathic|dental))\b", re.I)
CHECKED = {"yes", "true", "on", "1", "checked", "x", "y"}


def _entries(record: dict, root: str) -> list[tuple[int, dict]]:
    return [(i, e) for i, e in enumerate(record.get(root) or []) if isinstance(e, dict)]


def resolve(spec: str, record: dict) -> tuple[str | None, Any]:
    """Return (record key path, raw value) for an expectation, or (None, None) when the record lacks it."""
    if spec == "@languages":
        langs = [str(x) for x in record.get("languages_spoken") or []]
        return ("languages_spoken", ", ".join(langs)) if langs else (None, None)
    spec, _, part = spec.partition("#") if not spec.endswith("#dates") else (spec, "", "")
    if part:  # "<spec>#city": one part of a one-line address
        key, raw = resolve(spec, record)
        return (f"{key}#{part}", parse_address(raw, place_only=key.endswith("location")).get(part)) if key else (None, None)
    if spec.endswith(":#dates"):  # "start to end" of the selected entry
        key, _ = resolve(spec[: -len("#dates")] + "start_date", record)
        if not key:
            return None, None
        prefix = key.rsplit(".", 1)[0]
        _, start = resolve(prefix + ".start_date", record)
        _, end = resolve(prefix + ".end_date", record)
        if start in (None, "") or end in (None, ""):
            return None, None
        return f"{prefix}#dates", f"{normalize_date(str(start))} to {normalize_date(str(end))}"
    parts = spec.split(":")
    if spec.startswith("@list:"):  # "@list:<root>:<n>:<leaf>": nth entry in record order
        _, root, n, leaf = parts
        entries = _entries(record, root)
        if int(n) < len(entries):
            i, entry = entries[int(n)]
            return f"{root}[{i}].{leaf}", entry.get(leaf)
        return None, None
    if spec.startswith("@license:state:"):  # nth licence that is not a DEA registration
        _, _, n, leaf = parts
        plain = [(i, e) for i, e in _entries(record, "licensure") if "dea" not in str(e.get("type", "")).lower()]
        if int(n) < len(plain):
            i, entry = plain[int(n)]
            return f"licensure[{i}].{leaf}", entry.get(leaf)
        return None, None
    if spec.startswith("@license:st:"):  # the licence of one state, by postal abbreviation
        _, _, state, leaf = parts
        for i, entry in _entries(record, "licensure"):
            if "dea" not in str(entry.get("type", "")).lower() and same_state(entry.get("state"), state):
                return f"licensure[{i}].{leaf}", entry.get(leaf)
        return None, None
    if spec.startswith("@license:"):
        _, which, leaf = parts
        for i, entry in _entries(record, "licensure"):
            is_dea = "dea" in str(entry.get("type", "")).lower()
            texas = str(entry.get("state", "")).lower() in {"tx", "texas"}
            if (which == "dea" and is_dea) or (which == "texas" and texas and not is_dea):
                return f"licensure[{i}].{leaf}", entry.get(leaf)
        return None, None
    if spec.startswith("@edu:"):
        _, which, leaf = parts
        for i, entry in _entries(record, "education"):
            medical = bool(MEDICAL_DEGREE.search(str(entry.get("degree", ""))))
            if medical == (which == "medical"):
                return f"education[{i}].{leaf}", entry.get(leaf)
        return None, None
    if spec.startswith("@pg:"):
        _, kind, n, leaf = parts
        matches = [(i, e) for i, e in _entries(record, "postgraduate_training") if kind in str(e.get("type", "")).lower()]
        if int(n) < len(matches):
            i, entry = matches[int(n)]
            return f"postgraduate_training[{i}].{leaf}", entry.get(leaf)
        return None, None
    if spec.startswith("@board:"):
        _, n, leaf = parts
        entries = _entries(record, "board_certifications")
        if int(n) < len(entries):
            i, entry = entries[int(n)]
            return f"board_certifications[{i}].{leaf}", entry.get(leaf)
        return None, None
    value: Any = record
    for token in re.findall(r"[^.\[\]]+", spec):
        value = value[int(token)] if isinstance(value, list) and token.isdigit() and int(token) < len(value) else (
            value.get(token) if isinstance(value, dict) else None)
    return spec, value


def squash(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def score_field(field: dict, spec: Any, record: dict) -> str | None:
    if spec == "skip":
        return None
    band, value, key = field["band"], field.get("value"), field.get("chosen_key") or ""
    shown = band in ("auto_fill", "needs_review") and value not in (None, "")
    if isinstance(spec, dict):  # checkbox
        if "tick_if" in spec:  # {"tick_if": <spec>, "contains": text}: ticked when that record value contains the text
            _, raw = resolve(spec["tick_if"], record)
            if raw in (None, ""):
                return None
            text = str(raw).strip().lower()
            expected = text == spec["equals"] if "equals" in spec else spec["contains"] in text
        else:
            fact = record.get(spec["checkbox"])
            if fact is None:
                return None
            expected = fact == spec["when"]
        checked = shown and str(value).strip().lower() in CHECKED
        if not shown:
            return "missed" if expected else "ok_blank"
        prefix = "correct" if checked == expected else "wrong"
        return f"{prefix}_{'auto' if band == 'auto_fill' else 'review'}"
    if spec is None:
        if not shown:
            return "ok_blank"
        return "wrong_auto" if band == "auto_fill" else "noise_review"
    if spec.startswith("@leaf:"):
        _, root, leaf = spec.split(":")
        answerable = any(e.get(leaf) for _, e in _entries(record, root))
        if not answerable:
            return None
        if not shown:
            return "missed"
        good = re.fullmatch(rf"{root}\[\d+\]\.{leaf}", key) is not None
    else:
        exp_key, raw = resolve(spec, record)
        if raw in (None, "", []):
            return ("wrong_auto" if band == "auto_fill" else "noise_review") if shown else "ok_blank"
        if not shown:
            return "missed"
        expected = raw if "#" in (exp_key or "") else normalize_value(describe(field), raw, exp_key)
        good = squash(value) == squash(expected)
    return f"{'correct' if good else 'wrong'}_{'auto' if band == 'auto_fill' else 'review'}"


def summarize(outcomes: collections.Counter) -> dict[str, Any]:
    auto = outcomes["correct_auto"] + outcomes["wrong_auto"]
    review = outcomes["correct_review"] + outcomes["wrong_review"] + outcomes["noise_review"]
    answerable = outcomes["correct_auto"] + outcomes["wrong_auto"] + outcomes["correct_review"] + outcomes["wrong_review"] + outcomes["missed"]
    pct = lambda a, b: round(100 * a / b, 1) if b else None
    return {
        "auto_fill_precision_pct": pct(outcomes["correct_auto"], auto),
        "wrong_auto_fills": outcomes["wrong_auto"],
        "coverage_of_answerable_pct": pct(outcomes["correct_auto"] + outcomes["correct_review"], answerable),
        "review_precision_pct": pct(outcomes["correct_review"], review),
        "answerable": answerable,
        "outcomes": dict(outcomes),
    }


def write_review_sheet(fields: list[dict], path: Path, GOLD: dict) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["page", "field_name", "expected", "correct? (yes/no)", "fix"])
        for field in fields:
            spec = GOLD.get(field["field_name"], "skip")
            shown = "blank (not answerable)" if spec is None else json.dumps(spec) if isinstance(spec, dict) else spec
            writer.writerow([field["page"] + 1, field["field_name"], shown, "", ""])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--no-guard", action="store_true")
    parser.add_argument("--records", nargs="*", default=list(DEFAULT_RECORDS))
    parser.add_argument("--review-sheet", action="store_true")
    parser.add_argument("--out")
    parser.add_argument("--form", default="weehope", choices=sorted(FORMS))
    parser.add_argument("--no-structure", action="store_true")
    args = parser.parse_args()
    form_path, gold_module, role = FORMS[args.form]
    GOLD = importlib.import_module(gold_module).GOLD

    settings = replace(get_settings(), elasticsearch_url=None)
    fields = extract_fields(str(REPO / form_path))
    if args.review_sheet:
        write_review_sheet(fields, BACKEND / "eval" / f"{gold_module}.csv", GOLD)
    llm = build_llm(settings) if args.live else LocalProvider()

    total = collections.Counter()
    by_page: dict[int, collections.Counter] = collections.defaultdict(collections.Counter)
    by_lane: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    by_layer: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    wrong: list[dict[str, Any]] = []
    timings = []
    for name in args.records:
        record = load_record(name)
        started = time.perf_counter()
        mapper = Mapper(llm, settings, InMemoryStore(LocalProvider().embed), memory=None, section_guard=not args.no_guard, structure=not args.no_structure)
        mapped = mapper.map(fields, record)
        timings.append(round(time.perf_counter() - started, 1))
        for field in mapped:
            outcome = score_field(field, GOLD.get(field["field_name"], "skip"), record)
            if outcome is None:
                continue
            total[outcome] += 1
            by_page[field["page"] + 1][outcome] += 1
            by_layer[field["layer"]][outcome] += 1
            lane = next((r.split("answered by ", 1)[1] for r in field.get("reasons", []) if r.startswith("answered by ")), None)
            if lane:
                by_lane[lane][outcome] += 1
            if outcome.startswith("wrong") or outcome == "noise_review":
                wrong.append({"record": name, "page": field["page"] + 1, "field": field["field_name"], "outcome": outcome,
                              "layer": field["layer"], "chosen_key": field.get("chosen_key"), "lane": lane})

    result = {
        "form": args.form,
        "form_role": role,
        "mode": ("live " + llm.name) if args.live else "offline (rules only)",
        "section_guard": not args.no_guard,
        "records": args.records,
        "seconds_per_record": timings,
        "overall": summarize(total),
        "by_page": {page: summarize(c) for page, c in sorted(by_page.items())},
        "by_layer": {layer: summarize(c) for layer, c in sorted(by_layer.items())},
        "by_lane": {lane: summarize(c) for lane, c in sorted(by_lane.items())},
        "errors": wrong,
        "note": "Answer key is a draft by the rules' author; scores are provisional until a person reviews it.",
    }
    suffix = "" if args.form == "weehope" else f"_{args.form}"
    out = Path(args.out) if args.out else BACKEND / "eval" / f"results_full_{'live' if args.live else 'offline'}{'_noguard' if args.no_guard else ''}{suffix}.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("mode", "section_guard", "seconds_per_record", "overall")}, indent=2))
    print("pages:", {p: (s["auto_fill_precision_pct"], s["coverage_of_answerable_pct"], s["wrong_auto_fills"]) for p, s in result["by_page"].items()})
    print("layers:", {l: (s["auto_fill_precision_pct"], s["wrong_auto_fills"], s["outcomes"]) for l, s in result["by_layer"].items()})
    if result["by_lane"]:
        print("lanes:", {l: (s["review_precision_pct"], s["auto_fill_precision_pct"], s["outcomes"]) for l, s in result["by_lane"].items()})
    print(f"errors: {len(wrong)} (see {out.name})")


if __name__ == "__main__":
    main()
