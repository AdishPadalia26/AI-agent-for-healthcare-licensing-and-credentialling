"""LLM providers. Pipeline code depends only on the LLMProvider interface."""
from __future__ import annotations

import hashlib
import itertools
import json
import logging
import math
import re
import threading
import time
import base64
import urllib.error
import urllib.request
from typing import Any, Protocol

from .config import Settings
from .validators import DOB_RE, EMAIL_RE, NPI_RE, PHONE_RE, SSN_RE

log = logging.getLogger(__name__)
SENSITIVE_KEYS = re.compile(r"(^|\.)(ssn|date_of_birth)$")
EMBEDDING_DIMS = 768

EXTRACT_PROMPT = """You are an expert information extractor for physician CVs.
Read the CV text and return structured data as valid JSON. Use null when the CV does not state
a value. Never guess. Copy identifiers exactly.

Fields: full_name, date_of_birth, place_of_birth, citizenship, gender, race, ethnicity, ssn,
marital_status, npi, ecfmg_certification_number, ecfmg_issue_date, other_names [former or maiden names],
contact_information {address, phone, email},
address_history [{address, start_date, end_date}],
education [{degree, institution, location, start_date, end_date, graduation_year}],
postgraduate_training [{type, specialty, institution, location, program_director, start_date, end_date}],
licensure [{type, state, license_number, status, issue_date, expiration_date}],
board_certifications [{board, specialty, status, start_date, end_date}],
employment_history [{position, employer, location, start_date, end_date}],
hospital_privileges [{hospital, status, start_date, end_date}],
languages_spoken, clinical_interests, peer_review_notes,
peer_references [{name, position, institution, phone, email}],
professional_liability_insurance {carrier, policy_number, coverage_amount, effective_start_date, effective_end_date}
(the current policy only),
previous_insurance [{carrier, policy_number, coverage_amount, effective_start_date, effective_end_date}],
professional_concerns, has_malpractice_history, has_license_disciplinary_action,
has_criminal_history, has_military_service.

CV TEXT:
"""

MAP_PROMPT = """Match PDF form fields to provider record keys.
Rules:
- For each field choose exactly one key from "candidates", or null if none fits. Never invent keys.
- Use "section", "label", "field_name", and "context" together. Labels can be unreliable.
- Repeated sections map to successive list entries, e.g. education[0] then education[1].
- A field inside a list section (hospitals, employers, practices, references, schools, training programs, boards,
  licenses, insurers) describes that entry, never the provider. Do not map it to contact_information, full_name, or
  personal identifiers; use null when the entry lacks that detail.
- "document_excerpts" is source text from the provider's document; each field's "excerpt_refs" lists the excerpts near it.
- confidence is 0 to 1. Use below 0.5 if unsure.
Return JSON: {"mappings": [{"id": "<field id>", "chosen_key": "<key or null>", "confidence": 0.0}]}
"""


TRANSCRIBE_PROMPT = """Transcribe all text in this document exactly, top to bottom, one line of the
document per line of output. Keep labels with their values. Return plain text only."""
RATE_LIMIT_BACKOFF_SECONDS = 30
REQUEST_TIMEOUT_MS = 180_000
# Output reservations. Mapping replies are short; extraction returns the whole provider record.
EXTRACT_MAX_TOKENS = 4096
MAP_MAX_TOKENS = 3072
# Pause a model when fewer tokens than one mapping request remain in its minute.
LOW_TOKEN_BUDGET = 5000
MAX_WAIT_SECONDS = 90.0


class RateLimited(RuntimeError):
    """An HTTP error that may say how long to wait."""

    retry_after: float | None = None


def _duration_seconds(value: str | None) -> float | None:
    """Parse Groq durations such as "7.66s", "1m2.5s", or "450ms"."""
    if not value:
        return None
    total, found = 0.0, False
    for number, unit in re.findall(r"([\d.]+)(ms|h|m|s)", value):
        found = True
        total += float(number) * {"ms": 0.001, "s": 1, "m": 60, "h": 3600}[unit]
    return total if found else None


def _retry_after(headers: Any) -> float | None:
    if headers is None:
        return None
    raw = headers.get("retry-after")
    try:
        return float(raw) if raw is not None else None
    except ValueError:
        return _duration_seconds(raw)


class LLMError(RuntimeError):
    """The provider failed after retries."""


def _is_billing_error(exc: BaseException | None) -> bool:
    text = f"{exc}".lower()
    return "prepayment credits" in text or text.startswith("402")


def _is_overloaded(exc: BaseException | None) -> bool:
    text = f"{type(exc).__name__} {exc}"
    return "503" in text or "UNAVAILABLE" in text


def _is_rate_limit(exc: BaseException | None) -> bool:
    text = f"{type(exc).__name__} {exc}"
    return "429" in text or "RESOURCE_EXHAUSTED" in text


class LLMProvider(Protocol):
    name: str

    def extract_provider(self, text: str) -> dict[str, Any]: ...

    def map_fields(
        self, fields: list[dict[str, Any]], candidates: dict[str, Any], excerpts: list[str] | None = None
    ) -> list[dict[str, Any]]: ...

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class BadOutput(ValueError):
    """The model answered, but not with usable JSON (cut off, or prose around it)."""


def parse_json(text: str) -> Any:
    """Read the JSON object in a reply, tolerating reasoning tags, code fences, or prose around it."""
    cleaned = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    cleaned = cleaned.replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass
        raise BadOutput("reply was not valid JSON") from None


def _is_bad_output(exc: BaseException | None) -> bool:
    return isinstance(exc, (BadOutput, json.JSONDecodeError, KeyError, IndexError))


def redact_candidates(candidates: dict[str, Any]) -> list[dict[str, str]]:
    """Mapping needs the key and a sense of the value, not the identifiers themselves."""
    return [
        {"key": k, "value": "[redacted]" if SENSITIVE_KEYS.search(k) else str(v)[:120]}
        for k, v in candidates.items()
    ]


class _ResilientProvider:
    """Pacing, retries, and model fallback shared by hosted providers."""

    label = "LLM"

    def __init__(self, model: str, fallback_models: tuple[str, ...], min_interval: float, retries: int):
        self.model = model
        self.name = model
        self._fallback_models = fallback_models
        self._min_interval = min_interval
        self._retries = retries
        self._next_call: dict[str, float] = {}
        self._pace_lock = threading.Lock()
        self._turn = itertools.count()
        self._local = threading.local()

    def _json(self, prompt: str, max_tokens: int = EXTRACT_MAX_TOKENS, start: int = 0) -> Any:
        raise NotImplementedError

    def extract_provider(self, text: str) -> dict[str, Any]:
        data = self._json(EXTRACT_PROMPT + text, max_tokens=EXTRACT_MAX_TOKENS)
        return data if isinstance(data, dict) else {}

    def map_fields(self, fields, candidates, excerpts=None):
        payload = json.dumps({"document_excerpts": excerpts or [], "fields": fields, "candidates": redact_candidates(candidates)})
        # Rotate the starting model so parallel batches spread across every model's own limit.
        data = self._json(MAP_PROMPT + payload, max_tokens=MAP_MAX_TOKENS, start=next(self._turn))
        mappings = data.get("mappings", []) if isinstance(data, dict) else []
        lane = getattr(self._local, "lane", None)
        return [{**item, "_lane": lane} for item in mappings if isinstance(item, dict)]

    @property
    def parallelism(self) -> int:
        """Each model has its own rate limit, so batches can run on all of them at once."""
        return 1 + len(self._fallback_models)

    def _models_from(self, start: int) -> tuple[str, ...]:
        models = (self.model, *self._fallback_models)
        offset = start % len(models)
        return models[offset:] + models[:offset]

    def _pace(self, model: str) -> None:
        """Reserve the model's next free slot, then wait for it outside the lock."""
        with self._pace_lock:
            now = time.monotonic()
            slot = max(now, self._next_call.get(model, 0.0))
            self._next_call[model] = slot + self._min_interval
        if slot > now:
            time.sleep(slot - now)

    def _hold(self, model: str, seconds: float) -> None:
        """Keep a model idle until its token budget refills, as the provider reported."""
        with self._pace_lock:
            until = time.monotonic() + min(seconds, MAX_WAIT_SECONDS)
            self._next_call[model] = max(self._next_call.get(model, 0.0), until)

    def _with_retry(self, call, model: str = "default"):
        last: Exception | None = None
        for attempt in range(self._retries):
            try:
                self._pace(model)
                started = time.monotonic()
                result = call()
                log.info("lane %s: ok in %.1fs", model, time.monotonic() - started)
                self._local.lane = model
                return result
            except Exception as exc:  # provider SDKs raise many transport types
                last = exc
                log.warning("lane %s: attempt %s failed: %s", model, attempt + 1, str(exc)[:40])
                if _is_bad_output(exc):  # Asking the same model again tends to fail the same way.
                    raise LLMError(f"{self.label} returned an unreadable reply") from exc
                if _is_billing_error(exc):  # Waiting cannot help, so do not spend minutes retrying.
                    raise LLMError(f"{self.label} credits are depleted for this account. Check billing.") from exc
                if attempt < self._retries - 1:
                    retry_after = getattr(exc, "retry_after", None)
                    if retry_after is not None:
                        self._hold(model, retry_after)
                    else:
                        time.sleep(RATE_LIMIT_BACKOFF_SECONDS * (attempt + 1) if _is_rate_limit(exc) else 2**attempt)
        if _is_rate_limit(last):
            raise LLMError(f"{self.label} quota or rate limit reached. Try again later or use a key with higher limits.") from last
        raise LLMError(f"{self.label} request failed: {type(last).__name__}") from last

    def _with_fallback(self, call, start: int = 0):
        """Try each configured model, moving on only when the current one is overloaded or out of quota."""
        models = self._models_from(start)
        for index, model in enumerate(models):
            try:
                return self._with_retry(lambda: call(model), model)
            except LLMError as exc:
                cause = exc.__cause__
                can_switch = _is_overloaded(cause) or _is_bad_output(cause) or (_is_rate_limit(cause) and not _is_billing_error(cause))
                if index == len(models) - 1 or not can_switch:
                    raise
                log.info("lane %s: unavailable or unreadable reply, moving batch to %s", model, models[index + 1])

class GeminiProvider(_ResilientProvider):
    label = "Gemini"

    def __init__(self, settings: Settings, client: Any = None, retries: int = 3):
        if client is None:
            if not settings.gemini_api_key:
                raise LLMError("GEMINI_API_KEY is not set")
            from google import genai
            from google.genai import types

            client = genai.Client(
                api_key=settings.gemini_api_key, http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS)
            )
        super().__init__(settings.gemini_model, settings.gemini_fallback_models, settings.gemini_min_interval_seconds, retries)
        self._client = client
        self.embedding_model = settings.gemini_embedding_model

    def read_document(self, data: bytes, mime_type: str) -> str:
        """Transcribe a scanned PDF or image, replacing Textract for local use."""
        from google.genai import types

        def call(model: str):
            response = self._client.models.generate_content(
                model=model,
                contents=[types.Part.from_bytes(data=data, mime_type=mime_type), TRANSCRIBE_PROMPT],
                config=types.GenerateContentConfig(temperature=0),
            )
            return response.text or ""

        return self._with_fallback(call)

    def _json(self, prompt: str, max_tokens: int = EXTRACT_MAX_TOKENS, start: int = 0) -> Any:
        from google.genai import types

        def call(model: str):
            response = self._client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json", temperature=0
                ),
            )
            return parse_json(response.text)

        return self._with_fallback(call, start)

    def embed(self, texts):
        from google.genai import types

        def call():
            response = self._client.models.embed_content(
                model=self.embedding_model,
                contents=texts,
                config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIMS),
            )
            return [list(e.values) for e in response.embeddings]

        return self._with_retry(call, self.embedding_model)


OPENROUTER_PREFIX = "openrouter:"


VISION_MAX_TOKENS = 9000  # thinking tokens count against this, and a dense page needs about 1,500 for its text
VISION_DPI = 160
TRANSCRIBE_PROMPT = (
    "Transcribe every piece of text on this page exactly as written, line by line, in reading order. "
    "For two columns, finish the left column before the right. Keep numbers, dates, and names character for character. "
    "Do not summarise, correct, translate, or add anything. If a word cannot be read, write [illegible]. "
    "Reply with the transcription only."
)


def _page_images(data: bytes, mime_type: str) -> list[bytes]:
    """JPEG bytes for each page of a PDF, or the image itself."""
    import pymupdf

    with pymupdf.open(stream=data, filetype="pdf" if mime_type == "application/pdf" else mime_type.split("/")[-1]) as doc:
        return [page.get_pixmap(dpi=VISION_DPI).tobytes("jpg", jpg_quality=80) for page in doc]


class GroqProvider(_ResilientProvider):
    """A pool of OpenAI-compatible lanes: Groq models, plus OpenRouter models when that key is set.

    Every lane has its own rate limit, so batches run on all of them at once. No vision or
    embeddings, so scans need Gemini or Textract.
    """

    def __init__(self, settings: Settings, transport: Any = None, retries: int = 3):
        lanes = (settings.groq_model, *settings.groq_fallback_models) if settings.groq_api_key or transport else ()
        if settings.openrouter_api_key:
            lanes += tuple(OPENROUTER_PREFIX + model for model in settings.openrouter_models)
        if not lanes:
            raise LLMError("GROQ_API_KEY or OPENROUTER_API_KEY is not set")
        super().__init__(lanes[0], lanes[1:], settings.groq_min_interval_seconds, retries)
        self.label = "Groq/OpenRouter" if settings.openrouter_api_key else "Groq"
        self._routes = {
            "groq": (settings.groq_base_url.rstrip("/") + "/chat/completions", settings.groq_api_key),
            "openrouter": (settings.openrouter_base_url.rstrip("/") + "/chat/completions", settings.openrouter_api_key),
        }
        self._transport = transport
        self._vision_models = settings.openrouter_vision_models
        self._vision_retries = max(1, retries)

    def _post(self, lane: str, payload: dict[str, Any]) -> dict[str, Any]:
        url, key = self._routes["openrouter" if lane.startswith(OPENROUTER_PREFIX) else "groq"]
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "FormAI/1.0", "X-Title": "FormAI"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_MS / 1000) as response:
                self._note_budget(lane, response.headers)
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            # Keep the status code first: retry and fallback decisions read it.
            error = RateLimited(f"{exc.code} {exc.read().decode(errors='replace')[:300]}")
            error.retry_after = _retry_after(exc.headers)
            raise error from None

    def _note_budget(self, model: str, headers: Any) -> None:
        """Pause a model before it hits the limit, using the budget Groq reports on every reply."""
        try:
            remaining = int(headers.get("x-ratelimit-remaining-tokens", ""))
        except ValueError:
            return
        reset = _duration_seconds(headers.get("x-ratelimit-reset-tokens"))
        if remaining < LOW_TOKEN_BUDGET and reset:
            self._hold(model, reset)

    def _json(self, prompt: str, max_tokens: int = EXTRACT_MAX_TOKENS, start: int = 0) -> Any:
        def call(lane: str):
            openrouter = lane.startswith(OPENROUTER_PREFIX)
            payload: dict[str, Any] = {
                "model": lane.removeprefix(OPENROUTER_PREFIX),
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
                "temperature": 0,
                ("max_tokens" if openrouter else "max_completion_tokens"): max_tokens,
            }
            if not openrouter and lane.startswith("openai/gpt-oss"):
                payload["reasoning_effort"] = "low"  # Reasoning tokens count against the per-minute token limit.
            data = self._transport(payload) if self._transport else self._post(lane, payload)
            choice = data["choices"][0]
            if choice.get("finish_reason") == "length":
                raise BadOutput("reply was cut off at the token limit")
            return parse_json(choice["message"].get("content") or "")

        return self._with_fallback(call, start)

    def read_document(self, data: bytes, mime_type: str) -> str:
        """Transcribe a scanned or handwritten document, one page image per request."""
        if not self._vision_models or not (self._transport or self._routes["openrouter"][1]):
            raise LLMError("Reading scanned documents needs OPENROUTER_API_KEY and a model in OPENROUTER_VISION_MODELS.")
        pages = []
        for number, image in enumerate(_page_images(data, mime_type), start=1):
            started = time.monotonic()
            pages.append(self._read_page(image))
            log.info("vision: page %s read in %.1fs (%s characters)", number, time.monotonic() - started, len(pages[-1]))
        return "\n".join(pages)

    def _read_page(self, image: bytes) -> str:
        content = [
            {"type": "text", "text": TRANSCRIBE_PROMPT},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(image).decode()}},
        ]
        last: Exception | None = None
        for model in self._vision_models:
            payload = {
                "model": model, "messages": [{"role": "user", "content": content}], "temperature": 0,
                "max_tokens": VISION_MAX_TOKENS,
            }
            if "openrouter.ai" in self._routes["openrouter"][0]:
                payload["reasoning"] = {"effort": "low"}  # an OpenRouter extension; other hosts may reject it
            for attempt in range(self._vision_retries):
                try:
                    data = self._transport(payload) if self._transport else self._post(OPENROUTER_PREFIX + model, payload)
                    choice = data["choices"][0]
                    text = (choice["message"].get("content") or "").strip()
                    if choice.get("finish_reason") == "length":
                        raise BadOutput("the page transcription was cut off")
                    if text:
                        return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
                    last = BadOutput("the model returned no text")
                except Exception as exc:  # try again, then the next model
                    last = exc
                    log.warning("vision: %s attempt %s failed: %s", model, attempt + 1, str(exc)[:120])
                    time.sleep(min(getattr(exc, "retry_after", None) or 2 * (attempt + 1), 20))
        raise LLMError(f"No vision model could read the page: {last}")

    def embed(self, texts):
        return LocalProvider().embed(texts)


class LocalProvider:
    """Offline mode for demos and tests: regex extraction, no generative mapping.

    It reads labelled values from digital text. It is not a substitute for Gemini,
    so unmatched fields are left for review rather than guessed.
    """

    name = "local-heuristic"

    def extract_provider(self, text: str) -> dict[str, Any]:
        def labelled(*labels: str) -> str | None:
            for label in labels:
                match = re.search(rf"{label}\s*[:\-]\s*(.+)", text, re.I)
                if match:
                    return match.group(1).strip()
            return None

        def found(pattern: re.Pattern[str]) -> str | None:
            match = pattern.search(text)
            return (match.group(1) if match.groups() else match.group(0)) if match else None

        first_line = next((ln.strip() for ln in text.splitlines() if ln.strip()), None)
        return {
            "full_name": labelled("full name", "name") or first_line,
            "date_of_birth": found(DOB_RE),
            "place_of_birth": labelled("place of birth"),
            "citizenship": labelled("citizenship"),
            "gender": labelled("gender", "sex"),
            "ssn": found(SSN_RE),
            "npi": found(NPI_RE),
            "contact_information": {
                "address": labelled("home address", "address"),
                "phone": found(PHONE_RE),
                "email": found(EMAIL_RE),
            },
        }

    def map_fields(self, fields, candidates, excerpts=None):
        return []

    def embed(self, texts):
        return [_hash_embedding(text) for text in texts]


def _hash_embedding(text: str) -> list[float]:
    vector = [0.0] * EMBEDDING_DIMS
    for token in re.findall(r"[a-z0-9]+", text.lower()):
        index = int(hashlib.sha1(token.encode()).hexdigest(), 16) % EMBEDDING_DIMS
        vector[index] += 1.0
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]


def build_llm(settings: Settings) -> LLMProvider:
    provider = settings.llm_provider
    if provider == "auto":
        hosted = settings.groq_api_key or settings.openrouter_api_key
        provider = "groq" if hosted else "gemini" if settings.gemini_api_key else "local"
    if provider == "local":
        return LocalProvider()
    return GroqProvider(settings) if provider == "groq" else GeminiProvider(settings)


def build_embedder(settings: Settings, llm: LLMProvider):
    """Local hashing by default: one job would otherwise spend hundreds of API calls."""
    return llm.embed if settings.embedding_provider == "gemini" else LocalProvider().embed
