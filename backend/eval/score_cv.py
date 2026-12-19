#!/usr/bin/env python3
"""Score how well a CV PDF is read into a provider record, against the persona's true facts.

Usage (from backend/):
  python eval/score_cv.py p1 p3            read samples/personas/p1.pdf and p3.pdf with the configured LLM
  python eval/score_cv.py p1 --offline     text layer and labelled-text extraction only, no API calls

Per fact in the truth file (every non-empty scalar and every list-entry detail):
  found     the same value sits under the same record section in the extracted record
  misplaced the value was read but put under a different section
  missed    the value is nowhere in the extracted record
Invented: extracted values that appear neither in the truth file nor in the text read from the CV.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
REPO = BACKEND.parent

from credentialing.config import get_settings  # noqa: E402
from credentialing.extract import build_provider_record  # noqa: E402
from credentialing.llm import LocalProvider, build_llm  # noqa: E402
from credentialing.normalize import normalize_date  # noqa: E402
from credentialing.ocr import DocumentRef, OcrError, build_ocr  # noqa: E402
from credentialing.schema import INTERNAL_KEYS, flatten  # noqa: E402

# Free-text notes are not form facts.
UNSCORED_ROOTS = {"clinical_interests", "peer_review_notes", "professional_concerns", "publications"}


def squash(value: Any) -> str:
    text = str(value).strip()
    if re.search(r"\d", text) and len(text) <= 24:
        text = normalize_date(text)
    return re.sub(r"[^a-z0-9]", "", text.lower())


def root_of(key: str) -> str:
    return re.split(r"[.\[]", key, maxsplit=1)[0]


def facts(record: dict[str, Any]) -> list[tuple[str, str]]:
    usable = {k: v for k, v in record.items() if k not in INTERNAL_KEYS and k not in UNSCORED_ROOTS}
    return [(key, squash(value)) for key, value in flatten(usable).items() if value not in (None, "", [], False, True) and squash(value)]


def similar(a: str, b: str) -> bool:
    """Same value allowing for extra words on one side ("MD" vs "MD, Doctor of Medicine")."""
    return a == b or (min(len(a), len(b)) >= 4 and (a in b or b in a))


def score(truth: dict[str, Any], extracted: dict[str, Any], text: str) -> dict[str, Any]:
    got = facts(extracted)
    by_root: dict[str, list[str]] = {}
    for key, value in got:
        by_root.setdefault(root_of(key), []).append(value)
    everything = [value for _, value in got]
    outcome = {"found": 0, "misplaced": 0, "missed": 0}
    missed, misplaced = [], []
    for key, value in facts(truth):
        if any(similar(value, other) for other in by_root.get(root_of(key), [])):
            outcome["found"] += 1
        elif any(similar(value, other) for other in everything):
            outcome["misplaced"] += 1
            misplaced.append(key)
        else:
            outcome["missed"] += 1
            missed.append(key)
    truth_values = [value for _, value in facts(truth)]
    page = re.sub(r"[^a-z0-9]", "", text.lower())
    invented = [key for key, value in got if len(value) >= 4 and value not in page and not any(similar(value, t) for t in truth_values)]
    total = sum(outcome.values())
    return {
        **outcome,
        "facts": total,
        "found_pct": round(100 * outcome["found"] / total, 1) if total else None,
        "read_pct": round(100 * (outcome["found"] + outcome["misplaced"]) / total, 1) if total else None,
        "invented": len(invented),
        "missed_keys": missed[:40],
        "misplaced_keys": misplaced[:20],
        "invented_keys": invented[:20],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("personas", nargs="+")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--out")
    args = parser.parse_args()

    settings = replace(get_settings(), elasticsearch_url=None, ocr_provider="local" if args.offline else "auto")
    llm = LocalProvider() if args.offline else build_llm(settings)
    ocr = build_ocr(settings, llm)
    results: dict[str, Any] = {"mode": "offline" if args.offline else f"live {llm.name}"}
    for name in args.personas:
        truth = json.loads((REPO / "samples" / "personas" / f"{name}.json").read_text(encoding="utf-8"))
        data = (REPO / "samples" / "personas" / f"{name}.pdf").read_bytes()
        started = time.perf_counter()
        try:
            read = ocr.analyze(DocumentRef(data=data))
        except OcrError as exc:
            results[name] = {"error": f"could not read the document: {exc}"}
            print(name, results[name])
            continue
        read_seconds = round(time.perf_counter() - started, 1)
        started = time.perf_counter()
        record = build_provider_record(read, llm)
        result = score(truth, record, read.text)
        result.update(read_seconds=read_seconds, extract_seconds=round(time.perf_counter() - started, 1),
                      text_chars=len(read.text), warnings=record.get("_warnings", []))
        results[name] = result
        print(name, {k: result[k] for k in ("facts", "found_pct", "read_pct", "missed", "misplaced", "invented", "read_seconds", "extract_seconds")})
    out = Path(args.out) if args.out else BACKEND / "eval" / f"results_cv_{'offline' if args.offline else 'live'}.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"details: {out.name}")


if __name__ == "__main__":
    main()
