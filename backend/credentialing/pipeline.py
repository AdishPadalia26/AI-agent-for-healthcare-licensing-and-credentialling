"""End-to-end orchestration used by the API, CLI wrappers, and evaluation."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

from .config import Settings
from .extract import build_provider_record
from .fields import extract_fields
from .fill import FillReport, fill_pdf
from .llm import LLMProvider, LocalProvider
from .mapping import Mapper
from .ocr import DocumentRef, OcrProvider
from .retrieval import RetrievalStore, chunk_lines


log = logging.getLogger(__name__)


class FormError(ValueError):
    """The target PDF cannot be processed."""


@dataclass
class PipelineResult:
    record: dict[str, Any]
    mapped: list[dict[str, Any]]
    filled_pdf: bytes
    report: FillReport
    warnings: list[str]


def filled_values(mapped: list[dict[str, Any]], include_review: bool) -> list[dict[str, Any]]:
    """Fields to write: reviewed always, auto-fill always, unreviewed guesses only on request."""
    allowed = {"auto_fill", "reviewed"} | ({"needs_review"} if include_review else set())
    return [m for m in mapped if m.get("band") in allowed]


def run_pipeline(
    document: DocumentRef,
    form_pdf: bytes,
    ocr: OcrProvider,
    llm: LLMProvider,
    store: RetrievalStore,
    settings: Settings,
    job_id: str | None = None,
    on_stage: Any = None,
    memory: Any = None,
) -> PipelineResult:
    def stage(name: str) -> None:
        if on_stage:
            on_stage(name)

    fields = extract_fields(form_pdf)
    if not fields:
        raise FormError("This PDF has no fillable form fields.")

    log.info("form: %s fillable fields found", len(fields))
    stage("extracting")
    started = time.monotonic()
    result = ocr.analyze(document)
    log.info("ocr: %s text lines read in %.1fs", len(result.lines), time.monotonic() - started)
    started = time.monotonic()
    record = build_provider_record(result, llm)
    log.info("extraction: provider record built by %s in %.1fs", llm.name, time.monotonic() - started)

    stage("mapping")
    if job_id:
        store.index_chunks(job_id, chunk_lines(result.lines))
    mapper = Mapper(llm, settings, store, memory)
    started = time.monotonic()
    mapped = mapper.map(fields, record, job_id)
    log.info("mapping: finished in %.1fs", time.monotonic() - started)

    stage("filling")
    pdf, report = fill_pdf(form_pdf, filled_values(mapped, include_review=False))
    warnings = [*record.get("_warnings", []), *mapper.warnings]
    if llm.name == LocalProvider.name:
        warnings.insert(0, "Offline mode: no Gemini key, so only clearly labelled fields were filled.")
    return PipelineResult(record, mapped, pdf, report, warnings)
