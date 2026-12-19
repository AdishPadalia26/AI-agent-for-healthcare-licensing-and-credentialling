"""Map form fields to provider keys through layered, explainable strategies.

Order: regex rules, neighbour anchoring, confirmed past mappings, LLM with retrieved
context, then fuzzy matching. Every result records which layer decided and why.
"""
from __future__ import annotations

import collections
import hashlib
import logging
import time
import json
import re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from rapidfuzz import fuzz

from .config import Settings
from .fields import describe
from .form_profiles import apply_profile
from .structure import derived_candidates, map_sections
from .llm import LLMError, LLMProvider
from .normalize import normalize_value, value_kind
from .retrieval import NullStore, RetrievalStore
from .schema import mapping_candidates
from .validators import is_email, is_npi, is_phone, is_ssn

log = logging.getLogger(__name__)
LLM_BATCH = 50
# Decisions made by a model rather than a rule or a person; scored at 25 to 33% auto-fill precision.
AI_LAYERS = {"llm", "llm_repeated", "fuzzy", "remembered"}
MAX_EXCERPTS_PER_BATCH = 8
MAX_CANDIDATES_PER_BATCH = 60
# A request must fit the provider's tokens-per-minute cap together with its reply budget. Forms with
# long box names are sent in smaller batches: about 9,000 characters of boxes is roughly 2,500 tokens.
MAX_BATCH_CHARS = 9000
_MAX_FIELD_TEXT = 160
_REMEMBERED_CONFIDENCE, _REMEMBERED_ENTRY_CONFIDENCE = 0.85, 0.6

# Words that show a batch of form fields is about a record section.
ROOT_HINTS = {
    "contact_information": ("phone", "email", "fax", "address", "contact", "residence", "beeper", "cell"),
    "address_history": ("address", "residence", "resided", "lived"),
    "education": ("education", "school", "college", "university", "degree", "graduat", "medical", "dental"),
    "postgraduate_training": ("internship", "residency", "fellowship", "training", "program", "director"),
    "licensure": ("licen", "dea", "dps", "registration", "state", "controlled"),
    "board_certifications": ("board", "certif", "specialty", "recertif"),
    "employment_history": ("employ", "practice", "position", "work", "group", "military", "gap"),
    "hospital_privileges": ("hospital", "privilege", "affiliat", "facility", "staff", "admit"),
    "professional_liability_insurance": ("insurance", "carrier", "liability", "malpractice", "policy", "coverage"),
    "peer_references": ("reference", "peer", "colleague"),
    "languages_spoken": ("language",),
}


# Sections whose fields describe an entry (a hospital, an employer), never the provider.
ENTRY_ROOTS = (
    "hospital_privileges", "employment_history", "education", "postgraduate_training", "board_certifications",
    "licensure", "peer_references", "professional_liability_insurance",
)
PROVIDER_ONLY_ROOTS = {
    "contact_information", "full_name", "date_of_birth", "ssn", "npi", "place_of_birth", "citizenship", "gender",
    "marital_status", "race", "ethnicity",
}


def entry_section(field: dict[str, Any]) -> str | None:
    """The list section a field sits in: from its heading and label, else from the text around it."""
    for keys in (("section", "label"), ("context",)):
        text = " ".join(str(field.get(k) or "") for k in keys).lower()
        scores = {root: sum(text.count(hint) for hint in ROOT_HINTS[root]) for root in ENTRY_ROOTS}
        best = max(scores, key=scores.get)
        if scores[best] > 0:
            return best
    return None


def breaks_section(field: dict[str, Any], key: str) -> bool:
    """True when a field about a list entry was given one of the provider's own details."""
    return _root(key) in PROVIDER_ONLY_ROOTS and entry_section(field) is not None


def _root(key: str) -> str:
    return re.split(r"[.\[]", key, maxsplit=1)[0]


def relevant_candidates(batch: list[dict[str, Any]], candidates: dict[str, Any]) -> dict[str, Any]:
    """Keep the keys a batch can plausibly use: every simple fact, plus record sections the batch mentions."""
    text = " ".join(str(f.get(k) or "") for f in batch for k in ("section", "label", "field_name", "context")).lower()
    scores: dict[str, int] = {}
    for key in candidates:
        root = _root(key)
        if root not in scores:
            hints = ROOT_HINTS.get(root, tuple(root.split("_")))
            scores[root] = sum(text.count(hint) for hint in hints)
    chosen = {k: v for k, v in candidates.items() if "." not in k and "[" not in k and not k.startswith("@")}
    for root in sorted((r for r, score in scores.items() if score > 0), key=lambda r: -scores[r]):
        section = {k: v for k, v in candidates.items() if _root(k) == root and k not in chosen}
        if len(chosen) + len(section) > MAX_CANDIDATES_PER_BATCH and len(chosen) > 20:
            break
        chosen.update(section)
    return chosen


class FormMemory:
    """Remembers which record key each field of a given form took, so repeat runs skip the LLM.

    Stores form field ids and record key paths only, never provider values.
    """

    def __init__(self, directory: Path):
        self._directory = directory

    @staticmethod
    def fingerprint(fields: list[dict[str, Any]]) -> str:
        return hashlib.sha1("|".join(sorted(f["id"] for f in fields)).encode()).hexdigest()[:20]

    def load(self, fields: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        path = self._directory / f"{self.fingerprint(fields)}.json"
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def save(self, fields: list[dict[str, Any]], decisions: dict[str, dict[str, Any]]) -> None:
        if not decisions:
            return
        memory = {**self.load(fields), **decisions}
        self._directory.mkdir(parents=True, exist_ok=True)
        (self._directory / f"{self.fingerprint(fields)}.json").write_text(json.dumps(memory), encoding="utf-8")
FILLABLE = {"text", "checkbox", "radio", "combobox", "listbox"}
CONFIRMED_MIN_SIMILARITY = 0.8
FUZZY_MIN_SCORE = 85
_ANCHOR_REACH = 0  # Only the field directly before may anchor; wider reach copied dates into other entries.

_RULE_CONFIDENCE, _ANCHOR_CONFIDENCE, _CONFIRMED_CONFIDENCE = 0.95, 0.85, 0.9
_LLM_CAP, _FUZZY_CAP, _REPEATED_CONFIDENCE = 0.9, 0.6, 0.6
_STRUCTURE_CONFIDENCE = 0.9
_STRUCTURE_LABEL_CONFIDENCE = 0.6  # the box was read from a nearby printed label, not an authored name
CHECKED_KEY = "@checked"  # a tick the section mapper decided, e.g. the "Residency" box of a residency entry


def fits_box(descriptor: str, raw: Any) -> bool:
    """False when a value is the wrong kind of thing for what the box asks (a name in a date box)."""
    text, low = str(raw).strip(), (descriptor or "").lower()
    count = len(re.sub(r"\D", "", text))
    kind = value_kind(descriptor)
    if kind == "date":
        return 0 < count <= 8 and "@" not in text and len(text) <= 40
    if kind == "phone":
        return 7 <= count <= 15 and "@" not in text
    if kind == "ssn":
        return count == 9
    if re.search(r"\be-?\s?mail\b", low):
        return "@" in text
    if re.search(r"\bzip\b|postal", low):
        return count >= 5 and len(text) <= 10
    if kind in ("first_name", "last_name", "middle_name") or re.search(r"\bname\b", low):
        return count == 0 and "@" not in text
    if re.search(r"\b(number|no|npi|dea)\b|#", low):
        return count > 0 and "@" not in text
    return True


def _license_where(candidates: dict[str, Any], needle: str, leaf: str, attr: str = "state") -> str | None:
    for key, value in candidates.items():
        match = re.fullmatch(rf"licensure\[(\d+)\]\.{attr}", key)
        if match and re.search(needle, str(value), re.I):
            target = f"licensure[{match.group(1)}].{leaf}"
            if target in candidates:
                return target
    return None


def _first_present(candidates: dict[str, Any], *keys: str) -> str | None:
    return next((k for k in keys if k in candidates), None)


# (pattern on the field descriptor, resolver). Resolvers return a candidate key or None.
_RULES: list[tuple[re.Pattern[str], Any]] = [
    (re.compile(r"^(applicant |provider |practitioner )?(full )?name$", re.I), lambda c: _first_present(c, "full_name")),
    (re.compile(r"^(first|last|middle)( name\b.*)?$", re.I), lambda c: _first_present(c, "full_name")),
    (re.compile(r"^e-?\s?mail( address)?$", re.I), lambda c: _first_present(c, "contact_information.email")),
    (re.compile(r"social security|^ssn\b", re.I), lambda c: _first_present(c, "ssn")),
    (re.compile(r"\bnpi\b|national provider", re.I), lambda c: _first_present(c, "npi")),
    (re.compile(r"place of birth|birth\s?place", re.I), lambda c: _first_present(c, "place_of_birth")),
    (re.compile(r"date of birth|birth\s?date|^dob$", re.I), lambda c: _first_present(c, "date_of_birth")),
    (re.compile(r"^gender$|^sex$", re.I), lambda c: _first_present(c, "gender")),
    (re.compile(r"^citizenship$", re.I), lambda c: _first_present(c, "citizenship")),
    (re.compile(r"local residence|home (mailing )?address|residence address", re.I), lambda c: _first_present(c, "contact_information.address")),
    (re.compile(r"\bhome (phone|telephone)\b", re.I), lambda c: _first_present(c, "contact_information.phone")),
    (re.compile(r"(beeper|cell|mobile).*(number)?$", re.I), lambda c: _first_present(c, "contact_information.phone")),
    (re.compile(r"^specialty$", re.I), lambda c: _first_present(c, "board_certifications[0].specialty", "postgraduate_training[0].specialty")),
    (re.compile(r"^languages?", re.I), lambda c: _first_present(c, "languages_spoken")),
    (re.compile(r"\bdea\b", re.I), lambda c: _license_where(c, r"\bdea\b", "license_number", "type") or _first_present(c, "dea.number")),
    (re.compile(r"^ecfmg.*\b(date|issued?)\b", re.I), lambda c: _first_present(c, "ecfmg_issue_date")),
    (re.compile(r"^ecfmg", re.I), lambda c: _first_present(c, "ecfmg_certification_number")),
    (re.compile(r"^(present|current) carrier( for .*)?$", re.I), lambda c: _first_present(c, "professional_liability_insurance.carrier")),
    (re.compile(r"^policy (no|number)$", re.I), lambda c: _first_present(c, "professional_liability_insurance.policy_number")),
]

# Generic labels whose meaning comes from the record entry the previous field used.
_ANCHOR_LEAVES: list[tuple[re.Pattern[str], tuple[str, ...]]] = [
    (re.compile(r"date ?issued|issue date|date of certification|effective date", re.I), ("issue_date", "effective_start_date", "ecfmg_issue_date")),
    (re.compile(r"date ?expires|expiration date|expiry", re.I), ("expiration_date", "effective_end_date", "end_date")),
    (re.compile(r"^policy", re.I), ("policy_number",)),
]


_IDENTITY_PROBE = {key: "x" for key in (
    "ssn", "npi", "date_of_birth", "place_of_birth", "citizenship", "gender", "ecfmg_certification_number", "ecfmg_issue_date",
)}


def _is_identity_rule(descriptor: str) -> bool:
    """True for a box that can only be one of the provider's own identifiers, wherever it sits on the form."""
    return any(pattern.search(descriptor) and resolve(_IDENTITY_PROBE) for pattern, resolve in _RULES)


# Record facts with a small set of answers that forms print as one tick box per answer.
_CHOICE_FACTS = ("gender", "marital_status")


def _fact_ticks(fields: list[dict[str, Any]], record: dict[str, Any]) -> dict[str, bool]:
    """Tick boxes named after one answer of a known fact, such as "Male" and "Female".

    Applies only when the form has a box for the record's answer and at least one other answer of
    the same fact, so a lone box called "Single" is left alone.
    """
    answers = {
        "gender": {"male", "female"},
        "marital_status": {"single", "married", "divorced", "widowed", "separated"},
    }
    ticks: dict[str, bool] = {}
    for fact in _CHOICE_FACTS:
        held = str(record.get(fact) or "").strip().lower()
        boxes = [f for f in fields if f.get("field_type") == "checkbox" and describe(f).strip().lower() in answers[fact]]
        names = {describe(f).strip().lower() for f in boxes}
        if held in names and len(names) > 1:
            ticks.update({f["id"]: describe(f).strip().lower() == held for f in boxes})
    return ticks


def _combine_lists(candidates: dict[str, Any]) -> dict[str, Any]:
    """Expose simple string lists as one joined value, e.g. languages_spoken."""
    joined: dict[str, list[str]] = {}
    for key, value in candidates.items():
        match = re.fullmatch(r"([a-z_]+)\[\d+\]", key)
        if match and isinstance(value, str):
            joined.setdefault(match.group(1), []).append(value)
    return {**candidates, **{key: ", ".join(values) for key, values in joined.items()}}


def _humanize(key: str) -> str:
    return re.sub(r"\[\d+\]", " ", key).replace(".", " ").replace("_", " ").strip()


def fuzzy_match(descriptor: str, candidates: dict[str, Any]) -> tuple[str | None, float]:
    text = descriptor.lower().strip()
    if len(text) < 3:
        return None, 0.0
    best, best_score = None, 0.0
    for key in candidates:
        if "[" in key:  # Which list entry a generic label means is not a string-similarity question.
            continue
        leaf = _humanize(key.rsplit(".", 1)[-1])
        depth = key.count(".") + key.count("[")
        score = max(fuzz.ratio(text, leaf), fuzz.token_sort_ratio(text, _humanize(key))) - 2 * depth
        if score > best_score:
            best, best_score = key, score
    return (best, best_score) if best_score >= FUZZY_MIN_SCORE else (None, best_score)


def _value_check(kind: str, value: Any) -> bool | None:
    checks = {"phone": is_phone, "ssn": is_ssn}
    return checks[kind](value) if kind in checks else None


def _grounded(value: Any, full_text: str) -> bool:
    squash = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())
    needle = squash(value)
    return len(needle) >= 3 and needle in squash(full_text)


def score_field(
    layer_confidence: float, key: str, raw_value: Any, kind: str, record: dict[str, Any]
) -> tuple[float, list[str]]:
    """Combine how sure the mapping is with how much evidence backs the value."""
    score, reasons = layer_confidence, []
    provenance = (record.get("_provenance") or {}).get(key)
    if isinstance(provenance, dict):
        score *= provenance.get("confidence", 1.0)
        reasons.append(f"value evidence: {provenance.get('status')}")
    elif record.get("full_text") and "#" not in key and not key.startswith("@"):
        if _grounded(raw_value, record["full_text"]):
            reasons.append("value found verbatim in source document")
        else:
            score *= 0.75
            reasons.append("value not found verbatim in source document")
    valid = _value_check(kind, raw_value)
    if valid is False:
        score *= 0.6
        reasons.append(f"value failed {kind} format check")
    if key == "npi" and not is_npi(raw_value):
        reasons.append("NPI failed checksum")
    if key.endswith("email") and not is_email(raw_value):
        score *= 0.6
    return round(score, 3), reasons


def band_for(score: float, has_value: bool, settings: Settings) -> str:
    if not has_value:
        return "blank"
    if score >= settings.auto_fill_threshold:
        return "auto_fill"
    return "needs_review" if score >= settings.review_threshold else "blank"


class Mapper:
    def __init__(
        self, llm: LLMProvider, settings: Settings, store: RetrievalStore | None = None,
        memory: FormMemory | None = None, section_guard: bool = True, structure: bool = True,
    ):
        self._section_guard = section_guard
        self._structure = structure
        self._llm = llm
        self._settings = settings
        self._store = store or NullStore()
        self._memory = memory
        self.warnings: list[str] = []

    def _rule(self, descriptor: str, candidates: dict[str, Any]) -> str | None:
        for pattern, resolve in _RULES:
            if pattern.search(descriptor):
                return resolve(candidates)
        return None

    def _anchor(self, descriptor: str, previous_key: str | None, candidates: dict[str, Any]) -> str | None:
        if not previous_key or "." not in previous_key and "[" not in previous_key:
            return None
        parent = previous_key.rsplit(".", 1)[0]
        for pattern, leaves in _ANCHOR_LEAVES:
            if pattern.search(descriptor):
                return next((f"{parent}.{leaf}" for leaf in leaves if f"{parent}.{leaf}" in candidates), None)
        return None

    def _confirmed(self, descriptor: str, candidates: dict[str, Any]) -> str | None:
        for hit in self._store.search_confirmed(descriptor, k=3):
            if hit.score >= CONFIRMED_MIN_SIMILARITY and hit.chosen_key in candidates:
                return hit.chosen_key
        return None

    def _prepare(self, pending: list[dict[str, Any]], job_id: str | None) -> list[tuple[list[dict], list[str]]]:
        """Build batches. Each excerpt is sent once per batch and fields point at it by index."""
        queries = {f["id"]: " ".join(filter(None, [f.get("section"), describe(f), f.get("context")])) for f in pending}
        self._store.prime([q for q in queries.values() if q])
        size = self._settings.map_batch_size or LLM_BATCH
        clip = lambda text: text[:_MAX_FIELD_TEXT] if isinstance(text, str) else text
        cost = lambda f: sum(len(str(f.get(k) or "")[:_MAX_FIELD_TEXT]) for k in ("field_name", "label", "section", "context")) + 90
        groups: list[list[dict[str, Any]]] = [[]]
        used = 0
        for field in pending:
            if groups[-1] and (len(groups[-1]) >= size or used + cost(field) > MAX_BATCH_CHARS):
                groups.append([])
                used = 0
            groups[-1].append(field)
            used += cost(field)
        prepared = []
        for group in groups:
            batch: list[dict[str, Any]] = []
            excerpts: list[str] = []
            for field in group:
                query = queries[field["id"]]
                refs = []
                for text in self._store.search_chunks(job_id, query, k=2) if job_id and query else []:
                    if text not in excerpts and len(excerpts) < MAX_EXCERPTS_PER_BATCH:
                        excerpts.append(text)
                    if text in excerpts:
                        refs.append(excerpts.index(text))
                similar = self._store.search_confirmed(query, k=2) if query else []
                batch.append(
                    {
                        "id": field["id"],
                        "field_name": None if field.get("descriptor") else clip(field.get("field_name")),
                        "label": clip(field.get("descriptor") or field.get("label")),
                        "section": clip(field.get("section")),
                        "context": clip(field.get("context")),
                        "type": field.get("field_type"),
                        "excerpt_refs": refs,
                        "similar_confirmed_mappings": [{"field": hit.descriptor, "key": hit.chosen_key} for hit in similar],
                    }
                )
            prepared.append((batch, excerpts))
        return prepared

    def _ask_llm(self, pending: list[dict[str, Any]], candidates: dict[str, Any], job_id: str | None) -> dict[str, dict[str, Any]]:
        prepared = self._prepare(pending, job_id)
        total = len(prepared)

        def run(numbered: tuple[int, tuple[list[dict], list[str]]]) -> list[dict[str, Any]]:
            number, (batch, excerpts) = numbered
            started = time.monotonic()
            log.info("batch %s/%s: %s fields sent", number, total, len(batch))
            try:
                answers = self._llm.map_fields(batch, relevant_candidates(batch, candidates), excerpts)
                log.info("batch %s/%s: %s answers in %.1fs", number, total, len(answers), time.monotonic() - started)
                return answers
            except LLMError as exc:
                log.warning("batch %s/%s: failed after %.1fs (%s), fuzzy fallback used", number, total, time.monotonic() - started, exc)
                self.warnings.append(f"LLM mapping failed for a batch, using fuzzy fallback: {exc}")
                return []

        workers = max(1, min(getattr(self._llm, "parallelism", 1), len(prepared)))
        log.info("mapping: %s fields to AI in %s batches across %s parallel lanes", len(pending), total, workers)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(run, enumerate(prepared, start=1)))
        return {item["id"]: item for mapped in results for item in mapped if isinstance(item, dict) and item.get("id")}

    def map(self, fields: list[dict[str, Any]], record: dict[str, Any], job_id: str | None = None) -> list[dict[str, Any]]:
        candidates = derived_candidates(_combine_lists(mapping_candidates(record)))
        candidates[CHECKED_KEY] = "Yes"
        decisions: dict[str, tuple[str | None, float, str]] = {}
        self._lanes: dict[str, str] = {}
        pending: list[dict[str, Any]] = []
        previous_key: str | None = None
        previous_page, misses = None, 0
        fields = apply_profile(fields)
        used: set[str] = set()
        repeats = collections.Counter(describe(f).lower() for f in fields if describe(f))
        fillable = [f for f in fields if f.get("field_type") in FILLABLE]
        sections, zones = map_sections(fillable, candidates, _is_identity_rule) if self._structure else ({}, {})

        def in_entry(field: dict[str, Any], key: str) -> bool:
            """A provider's own detail offered for a box that sits inside a list entry."""
            if _root(key) not in PROVIDER_ONLY_ROOTS or not self._section_guard:
                return False
            if self._structure:
                return zones.get(field["id"], "contact_information") != "contact_information"
            return entry_section(field) is not None

        ticks = _fact_ticks(fillable, record) if self._structure else {}

        for field in fields:
            if field.get("field_type") not in FILLABLE:
                decisions[field["id"]] = (None, 0.0, "unsupported")
                continue
            if field["page"] != previous_page or misses > _ANCHOR_REACH:
                previous_key, misses = None, 0
            previous_page = field["page"]
            descriptor = describe(field)
            if field["id"] in ticks:
                decisions[field["id"]] = (CHECKED_KEY if ticks[field["id"]] else None, _RULE_CONFIDENCE if ticks[field["id"]] else 0.0, "fact_tick")
                continue
            if field["id"] in sections:
                key, layer, authored = sections[field["id"]]
                sure = _STRUCTURE_CONFIDENCE if authored else _STRUCTURE_LABEL_CONFIDENCE
                decisions[field["id"]] = (key, sure if key else 0.0, layer)
                previous_key, misses = key, 0
                if key:
                    used.add(key)
                continue
            key = self._rule(descriptor, candidates) if descriptor else None
            layer, confidence = "rule", _RULE_CONFIDENCE
            if key is not None and repeats[descriptor.lower()] > 1:
                # "Email" under an office contact is not necessarily the provider's email.
                layer, confidence = "rule_repeated", _REPEATED_CONFIDENCE
                if in_entry(field, key):
                    key = None  # an entry section's "Email" is that entry's, never the provider's
            if key is None and descriptor:
                key = self._anchor(descriptor, previous_key, candidates)
                if key in used:
                    key = None  # e.g. a DEA expiry already placed must not also fill the next registration's expiry
                layer, confidence = "anchor", _ANCHOR_CONFIDENCE
            if key is None and descriptor:
                key = self._confirmed(descriptor, candidates)
                layer, confidence = "confirmed", _CONFIRMED_CONFIDENCE
            if key is None:
                pending.append(field)
                misses += 1
                continue
            decisions[field["id"]] = (key, confidence, layer)
            used.add(key)
            previous_key, misses = key, 0

        # D: reuse what the LLM chose for this same form before. A list entry index may point at a
        # different entry for another provider, so those go to review instead of auto-fill.
        remembered = self._memory.load(fields) if self._memory else {}
        still_pending = []
        for field in pending:
            hint = remembered.get(field["id"])
            if (
                hint and hint.get("chosen_key") in candidates
                and fits_box(describe(field), candidates[hint["chosen_key"]])
                and not (self._section_guard and breaks_section(field, hint["chosen_key"]))
            ):
                indexed = "[" in hint["chosen_key"]
                cap = _REMEMBERED_ENTRY_CONFIDENCE if indexed else _REMEMBERED_CONFIDENCE
                decisions[field["id"]] = (hint["chosen_key"], min(float(hint.get("confidence", 0)), cap), "remembered")
            else:
                still_pending.append(field)
        log.info("mapping: %s fields decided by rules, %s remembered from this form, %s left for AI", len(decisions) - len(remembered_used := [f for f in decisions if decisions[f][2] == "remembered"]), len(remembered_used), len(still_pending))
        pending = still_pending

        answers = self._ask_llm(pending, candidates, job_id) if pending else {}
        chosen_counts = collections.Counter(a.get("chosen_key") for a in answers.values() if a.get("chosen_key") in candidates)
        for field in pending:
            answer = answers.get(field["id"]) or {}
            key = answer.get("chosen_key")
            if answer.get("_lane"):
                self._lanes[field["id"]] = answer["_lane"]
            if key in candidates and self._section_guard and breaks_section(field, key):
                decisions[field["id"]] = (None, 0.0, "section_guard")
                continue
            if key == CHECKED_KEY or (key in candidates and not fits_box(describe(field), candidates[key])):
                decisions[field["id"]] = (None, 0.0, "type_guard")
                continue
            if key in candidates and chosen_counts[key] > 1:
                # One value offered for several boxes was right 4 times in 58 when measured; none are shown.
                decisions[field["id"]] = (None, 0.0, "repeat_guard")
                continue
            if key in candidates:
                try:
                    confidence = max(0.0, min(float(answer.get("confidence") or 0.0), 1.0))
                except (TypeError, ValueError):
                    confidence = 0.0
                # One value in several boxes usually means split date parts or another list entry.
                reused = chosen_counts[key] > 1
                decisions[field["id"]] = (key, min(confidence, _REPEATED_CONFIDENCE if reused else _LLM_CAP), "llm_repeated" if reused else "llm")
                continue
            key, score = fuzzy_match(describe(field), candidates)
            if key and ((self._section_guard and breaks_section(field, key)) or not fits_box(describe(field), candidates[key])):
                key = None
            decisions[field["id"]] = (key, min(score / 100.0, _FUZZY_CAP), "fuzzy") if key else (None, 0.0, "none")

        if self._memory:
            learned = {
                fid: {"chosen_key": key, "confidence": conf}
                for fid, (key, conf, layer) in decisions.items()
                if layer == "llm" and key and conf >= 0.85
            }
            self._memory.save(fields, learned)
        return [self._result(field, decisions[field["id"]], candidates, record) for field in fields]

    def _result(self, field, decision, candidates, record) -> dict[str, Any]:
        key, layer_confidence, layer = decision
        descriptor = describe(field)
        raw = candidates.get(key) if key else None
        kind = value_kind(descriptor, key)
        confidence, reasons = score_field(layer_confidence, key, raw, kind, record) if key else (0.0, [])
        if layer == "rule_repeated":
            reasons = ["this label repeats in the form", *reasons]
        if layer == "llm_repeated":
            reasons = ["this value was matched to several fields", *reasons]
        if layer == "remembered":
            reasons = ["reused from an earlier run of this form", *reasons]
        lane = getattr(self, "_lanes", {}).get(field["id"])
        if lane and layer in ("llm", "llm_repeated"):
            reasons = [*reasons, f"answered by {lane.removeprefix('openrouter:')}"]
        band = band_for(confidence, raw is not None, self._settings)
        if band == "auto_fill" and layer in AI_LAYERS and not self._settings.llm_auto_fill:
            band = "needs_review"
            reasons = [*reasons, "AI suggestion: confirm before it is used"]
        if band == "auto_fill" and record.get("_from_image") and re.search(r"\d", str(raw)) and key != CHECKED_KEY:
            band = "needs_review"
            reasons = [*reasons, "read from an image: check the digits"]
        keep = band != "blank"
        return {
            **field,
            "chosen_key": key if keep else None,
            "raw_value": raw if keep else None,
            "value": (raw if "#" in key or key.startswith("@") else normalize_value(descriptor, raw, key)) if keep else None,
            "confidence": confidence,
            "band": band,
            "layer": layer,
            "reasons": reasons,
        }
