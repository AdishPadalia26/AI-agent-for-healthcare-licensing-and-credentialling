#!/usr/bin/env python3
"""Score the whole pipeline: CV PDF in, filled form out, with the configured LLM.

Usage (from backend/):
  python eval/score_e2e.py texas:p1 colorado:p2      form:persona pairs

Runs the same `run_pipeline` the app's job worker calls (read the CV, extract the record, map,
fill), then scores every keyed box against the persona's true facts. Nothing is remembered
between runs.
"""
from __future__ import annotations

import collections
import importlib
import json
import logging
import sys
import time
from dataclasses import replace
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "eval"))
REPO = BACKEND.parent

import pymupdf  # noqa: E402
from score_full import FORMS, score_field, summarize  # noqa: E402

from credentialing.config import get_settings  # noqa: E402
from credentialing.llm import LocalProvider, build_llm  # noqa: E402
from credentialing.ocr import DocumentRef, build_ocr  # noqa: E402
from credentialing.pipeline import run_pipeline  # noqa: E402
from credentialing.retrieval import InMemoryStore  # noqa: E402


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    settings = replace(get_settings(), elasticsearch_url=None, ocr_provider="auto")
    llm = build_llm(settings)
    ocr = build_ocr(settings, llm)
    results = {"mode": f"live {llm.name}", "runs": {}}
    out = BACKEND / "eval" / "results_e2e_live.json"
    if out.exists():
        results["runs"] = json.loads(out.read_text(encoding="utf-8")).get("runs", {})
    for pair in sys.argv[1:]:
        form, persona = pair.split(":")
        form_path, gold_module, role = FORMS[form]
        gold = importlib.import_module(gold_module).GOLD
        truth = json.loads((REPO / "samples" / "personas" / f"{persona}.json").read_text(encoding="utf-8"))
        cv = (REPO / "samples" / "personas" / f"{persona}.pdf").read_bytes()
        started = time.perf_counter()
        result = run_pipeline(
            DocumentRef(data=cv), (REPO / form_path).read_bytes(), ocr, llm,
            InMemoryStore(LocalProvider().embed), settings, job_id=f"e2e-{form}-{persona}",
        )
        seconds = round(time.perf_counter() - started, 1)
        outcomes: collections.Counter = collections.Counter()
        by_layer: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        errors = []
        for field in result.mapped:
            outcome = score_field(field, gold.get(field["field_name"], "skip"), truth)
            if outcome is None:
                continue
            outcomes[outcome] += 1
            by_layer[field["layer"]][outcome] += 1
            if outcome.startswith("wrong") or outcome == "noise_review":
                errors.append({"page": field["page"] + 1, "field": field["field_name"], "outcome": outcome, "layer": field["layer"],
                               "chosen_key": field.get("chosen_key"), "value": field.get("value")})
        with pymupdf.open(stream=result.filled_pdf, filetype="pdf") as doc:
            written = sum(1 for page in doc for w in page.widgets() or [] if w.field_value not in (None, "", "Off"))
        bands = collections.Counter(m["band"] for m in result.mapped)
        summary = {
            "form_role": role, "seconds": seconds, "boxes_in_form": len(result.mapped), "bands": dict(bands),
            "values_written_to_pdf": written, **summarize(outcomes),
            "by_layer": {layer: dict(counter) for layer, counter in sorted(by_layer.items())},
            "warnings": result.warnings, "errors": errors[:60],
        }
        results["runs"][pair] = summary
        out.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(pair, json.dumps({k: summary[k] for k in (
            "seconds", "boxes_in_form", "bands", "values_written_to_pdf", "auto_fill_precision_pct", "wrong_auto_fills",
            "coverage_of_answerable_pct", "review_precision_pct")}))
        print("  layers:", summary["by_layer"])


if __name__ == "__main__":
    main()
