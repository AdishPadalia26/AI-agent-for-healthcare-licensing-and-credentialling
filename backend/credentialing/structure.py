"""Map repeating form sections (education, licenses, work history, ...) one entry at a time.

Nothing here knows a particular form. A walk over the fields in reading order keeps track of
which record section the form is asking about (from the words in each box's name, label, and
heading) and which entry of that section the current boxes belong to (a repeated label starts
the next entry). Each box is then matched to one detail of that entry.

Derived values are exposed as extra candidate keys:
  <address key>#street / #city / #state / #zip     parts of a one-line address
  <entry>#dates                                     "start to end" for boxes that ask for both
"""
from __future__ import annotations

import re
from typing import Any

from .fields import clean_field_name, describe
from .normalize import normalize_date

LAYER = "structure"
BLANK_LAYER = "structure_blank"

_STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
    "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
    "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
    "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
    "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC",
    "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX",
    "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV",
    "wisconsin": "WI", "wyoming": "WY", "district of columbia": "DC",
}
_STATE_NAME = re.compile(r"\b(" + "|".join(sorted(_STATES, key=len, reverse=True)) + r")\b", re.I)
_ADDRESS = re.compile(
    r"^(?:(?P<street>.+),\s*)?(?P<city>[^,\d]+),\s*(?P<state>[A-Za-z][A-Za-z .]{1,24}?)\.?(?:,?\s+(?P<zip>\d{5}(?:-\d{4})?))?$"
)
_DATE_PAIRS = (("start_date", "end_date"), ("effective_start_date", "effective_end_date"), ("issue_date", "expiration_date"))
_ADDRESS_LEAVES = ("address", "location", "mailing_address")
_MEDICAL = re.compile(r"\b(m\.?d|d\.?o|mbbs|mbchb|d\.?d\.?s|d\.?m\.?d|d\.?p\.?m|doctor of (medicine|osteopath|dental))\b", re.I)
_BACHELOR = re.compile(r"\b(b\.?s|b\.?a|b\.?sc|bachelor|undergraduate|associate)\b", re.I)


def same_state(a: Any, b: Any) -> bool:
    norm = lambda v: _STATES.get(str(v or "").strip().lower(), str(v or "").strip().upper())
    return bool(a) and bool(b) and norm(a) == norm(b)


def parse_address(text: Any, place_only: bool = False) -> dict[str, str]:
    """Split "12 Oak St, Dallas, TX 75201" or "Dallas, TX" into parts. Empty when the shape is unclear.

    `place_only` is for values known to be a place ("Accra, Ghana"), where the second part may be a country.
    """
    match = _ADDRESS.match(str(text or "").strip())
    if not match:
        return {}
    parts = {k: v.strip() for k, v in match.groupdict().items() if v and v.strip()}
    state = parts.get("state", "")
    if len(state) != 2 and state.lower() not in _STATES and not parts.get("zip"):
        if not (place_only and "street" not in parts):
            return {}  # "Department of Surgery, Mayo Clinic" is not a city and state
    return parts


def derived_candidates(candidates: dict[str, Any]) -> dict[str, Any]:
    """Add address parts and date ranges so boxes that ask for a part can be filled."""
    extra: dict[str, Any] = {}
    for key, value in candidates.items():
        leaf = key.rsplit(".", 1)[-1]
        if isinstance(value, str) and leaf in _ADDRESS_LEAVES:
            for part, text in parse_address(value, place_only=leaf == "location").items():
                extra[f"{key}#{part}"] = text
        for first, second in _DATE_PAIRS:
            if leaf == first:
                prefix = key[: -len(first) - 1]
                end = candidates.get(f"{prefix}.{second}")
                if end not in (None, ""):
                    extra[f"{prefix}#dates"] = f"{normalize_date(str(value))} to {normalize_date(str(end))}"
    return {**candidates, **extra}


# ---- what a box's words say -------------------------------------------------------------

# First match wins, so narrower sections come before broader ones.
_TRIGGERS: list[tuple[str, re.Pattern[str]]] = [
    ("education", re.compile(r"master'?s? degree|degree program|graduate school", re.I)),
    ("professional_liability_insurance", re.compile(r"insurance|carrier|liability|policy", re.I)),
    ("peer_references", re.compile(r"reference", re.I)),
    ("licensure", re.compile(r"licen[sc]|\blic\b|registration|\bdea\b|\bdps\b|\bcds\b|controlled substance|drug enforcement", re.I)),
    ("board_certifications", re.compile(
        r"board cert|certifying board|board name|specialty board|issuing board|(primary|secondary|additional)\s+specialty|recertif|initial certif|date certified", re.I)),
    ("postgraduate_training", re.compile(r"post-?\s?graduate|internship|residenc|fellowship|program director", re.I)),
    ("employment_history", re.compile(r"employer|employment|work history|practice name|practice/employer", re.I)),
    ("hospital_privileges", re.compile(r"hospital.{0,40}(affiliation|privilege)|privileg|admitting|where privileged", re.I)),
    ("education", re.compile(
        r"medical school|professional school|professional degree|issuing institution|under\s?graduate|pre-?\s?med|\bcollege\b|university|graduate-?\s?level|dental school|school name", re.I)),
    ("education", re.compile(r"education", re.I)),
    ("contact_information", re.compile(r"\bhome\b|residence|residential", re.I)),
]
# Words that mean the boxes describe someone or something the record does not hold.
_FOREIGN = re.compile(
    r"colleague|covering|coverage\b(?! amount)|partner|spouse|emergency|supervis|office manager|credentialing contact|billing|"
    r"correspondence|\bgaps?\b|military|branch of service|claim|attorney|office (address|phone|information)|practice location|"
    r"secondary office|tax\s?id|answering service|previous carrier|prior carrier",
    re.I,
)
_FORMAT_HINT = re.compile(r"\(?(?:m\s?m)?\W{0,2}(?:d\s?d)?\W{0,2}yy(?:yy)?\)?|\bmm\b", re.I)

_COMMON_LEAVES: list[tuple[str, re.Pattern[str]]] = [
    ("city", re.compile(r"\bcit\s?y\b", re.I)),
    ("zip", re.compile(r"\bzip\b|postal", re.I)),
    ("state", re.compile(r"\bstate\b", re.I)),
    ("email", re.compile(r"\be-?\s?mail\b", re.I)),
    ("street", re.compile(r"address|street", re.I)),
    ("fax", re.compile(r"\bfax\b", re.I)),
    ("phone", re.compile(r"phone|telephone", re.I)),
    # A range box names both ends or neither: "Dates attended", "From ... to ...". "Dates attended from" is a start box.
    ("dates", re.compile(r"start date\s?/\s?end date|\bfrom\b.{0,25}\bto\b|date.{0,14}\bto\b|\bdates\b(?!.*\bfrom\b)", re.I)),
    ("start", re.compile(r"\bfrom\b|\bstart|\bbegin|effective date|date\s?issued|issue date|date of issue|initial certif|date certified|certification date|appointment date|date of appointment", re.I)),
    ("end", re.compile(r"\bto\b|\bend\b|expir|\bexp\b|completion|date completed|graduation|grad date", re.I)),
]
_ROOT_LEAVES: dict[str, list[tuple[str, re.Pattern[str]]]] = {
    "education": [("degree", re.compile(r"degree", re.I)), ("institution", re.compile(r"institution|school|college|university", re.I))],
    "postgraduate_training": [
        ("director", re.compile(r"director", re.I)),
        ("type", re.compile(r"type of (internship|residency|fellowship|training|program)", re.I)),
        ("specialty", re.compile(r"specialty|department", re.I)),
        ("institution", re.compile(r"institution|hospital|facility|school|program name|name of (the )?program", re.I)),
    ],
    "licensure": [
        ("type", re.compile(r"licen[sc]e type|type of licen", re.I)),
        ("license_state", re.compile(r"\bstate\b", re.I)),
        ("start", re.compile(r"date\s?issued|issue", re.I)),
        ("end", re.compile(r"expir|\bexp\b", re.I)),
        ("number", re.compile(r"number|\bno\b\.?|#|licen[sc]e$", re.I)),
    ],
    "board_certifications": [
        ("board", re.compile(r"\bboard\b", re.I)),
        ("recert", re.compile(r"recertif", re.I)),
        ("end", re.compile(r"expir", re.I)),
        ("start", re.compile(r"initial|date certified|certification date|certified", re.I)),
        ("specialty", re.compile(r"specialty", re.I)),
    ],
    "employment_history": [
        ("position", re.compile(r"position|\btitle\b", re.I)),
        ("employer", re.compile(r"employer|practice|organization|company|group", re.I)),
    ],
    "hospital_privileges": [
        ("status", re.compile(r"status|category|type of", re.I)),
        ("hospital", re.compile(r"hospital|facility|institution|\bname\b", re.I)),
    ],
    "peer_references": [
        ("position", re.compile(r"\btitle\b|position|specialty", re.I)),
        ("institution", re.compile(r"institution|organization|hospital|affiliation", re.I)),
        ("name", re.compile(r"name", re.I)),
    ],
    "professional_liability_insurance": [
        ("policy", re.compile(r"policy", re.I)),
        ("amount", re.compile(r"amount|limit|per occurrence|aggregate", re.I)),
        ("carrier", re.compile(r"carrier|insurer|company", re.I)),
    ],
    "contact_information": [],
}
# Record leaf names an LLM or a person may have used for each detail.
_RECORD_LEAVES: dict[str, tuple[str, ...]] = {
    "institution": ("institution", "school", "hospital", "program", "organization", "facility", "name"),
    "degree": ("degree",),
    "specialty": ("specialty", "program", "field"),
    "director": ("program_director", "director"),
    "type": ("type", "license_type"),
    "license_state": ("state",),
    "number": ("license_number", "number", "certificate_number"),
    "start": ("start_date", "issue_date", "effective_start_date", "date_issued", "certification_date"),
    "end": ("end_date", "expiration_date", "effective_end_date", "graduation_date", "graduation_year"),
    "board": ("board", "certifying_board", "name"),
    "employer": ("employer", "organization", "practice", "company", "name"),
    "position": ("position", "title"),
    "hospital": ("hospital", "name", "facility", "institution"),
    "status": ("status",),
    "name": ("name", "full_name"),
    "carrier": ("carrier", "company"),
    "policy": ("policy_number",),
    "amount": ("coverage_amount",),
    "phone": ("phone",),
    "fax": ("fax",),
    "email": ("email",),
}
_PARTS = ("street", "city", "state", "zip")
_TRAINING_KINDS = ("intern", "residen", "fellow")


def _is_heading(text: str) -> bool:
    """A numbered line in capitals ("10. RESIDENCIES") titles a section; "17. Texas license no" labels one box."""
    letters = [c for c in re.sub(r"\(.*", "", text) if c.isalpha()]  # ignore "(attach additional sheet ...)"
    return len(letters) >= 5 and sum(c.isupper() for c in letters) / len(letters) > 0.6


def _signature(text: str) -> str:
    return re.sub(r"[^a-z]", "", _FORMAT_HINT.sub(" ", text.lower()))


def _trigger(text: str) -> str | None:
    return next((root for root, pattern in _TRIGGERS if pattern.search(text)), None)


def _leaf(root: str, text: str) -> str | None:
    """The detail a box asks for. A long name ends with the box's own label, so the last match wins."""
    cleaned = _FORMAT_HINT.sub(" ", text)
    best, best_at = None, -1
    # "Carrier mailing address" asks for the address, so contact details compete with the section's own details.
    contact = [(name, pattern) for name, pattern in _COMMON_LEAVES if name in _CONTACT_DETAILS]
    for name, pattern in [*_ROOT_LEAVES.get(root, []), *contact]:
        for match in pattern.finditer(cleaned):
            if match.start() > best_at:
                best, best_at = name, match.start()
    if best:
        return best
    found = next((name for name, pattern in _COMMON_LEAVES if pattern.search(cleaned)), None)
    if found in ("start", "end", "dates") and len(cleaned.split()) > _MAX_DATE_LABEL_WORDS and not re.search(r"date|expir", cleaned, re.I):
        return None
    return found


# The detail that names an entry. A second box for it means the form moved to the next entry.
_IDENTITY = {
    "education": "institution", "postgraduate_training": "institution", "licensure": "number",
    "board_certifications": "specialty", "employment_history": "employer", "hospital_privileges": "hospital",
    "peer_references": "name", "professional_liability_insurance": "carrier",
}
_CONTACT_DETAILS = ("street", "phone", "fax", "email", "city", "zip")
_MAX_NAME_WORDS, _MAX_LABEL_WORDS = 10, 7
_MAX_DATE_LABEL_WORDS = 4
_FOREIGN_REACH = 8  # boxes after "Covering colleague" that still belong to the colleague


def _readable(field: dict[str, Any]) -> tuple[str, bool]:
    """(descriptor, authored): authored names are trusted more than labels guessed from page position."""
    authored = bool(field.get("descriptor") or clean_field_name(field.get("field_name")))
    text = re.sub(r"(?<=[A-Za-z])\d+\b", "", describe(field))  # "City1", "Institution2": row numbers glued to the label
    if len(text.split()) > (_MAX_NAME_WORDS if authored else _MAX_LABEL_WORDS):
        return "", authored  # an instruction sentence, not a label
    return text, authored


def _qualifier(root: str, text: str) -> str:
    """Which entry of a section a heading asks for, e.g. the medical degree or the DEA registration."""
    low = text.lower()
    if root == "education":
        if re.search(r"medical|professional (degree|school)|dental|chiropract|podiatr", low):
            return "medical"
        if re.search(r"under\s?grad|pre-?\s?med|\bcollege\b|bachelor", low):
            return "undergraduate"
        if re.search(r"other|graduate-?\s?level|additional|master|degree program|graduate school", low):
            return "other"
    if root == "licensure":
        if re.search(r"\bdea\b|drug enforcement", low):
            return "dea"
        if re.search(r"\bdps\b|\bcds\b|controlled|medicare|medicaid|upin", low):
            return "none"
        state = _STATE_NAME.search(low)
        if state:
            return f"state:{_STATES[state.group(1).lower()]}"
    if root == "postgraduate_training":
        kinds = [k for k in _TRAINING_KINDS if k in low]
        if len(kinds) == 1:
            return kinds[0]
    return ""


class _Record:
    """Read access to the flattened record by section, entry, and detail."""

    def __init__(self, candidates: dict[str, Any]):
        self._c = candidates
        self._counts: dict[str, int] = {}
        for key in candidates:
            match = re.match(r"([a-z_]+)\[(\d+)\]", key)
            if match:
                self._counts[match.group(1)] = max(self._counts.get(match.group(1), 0), int(match.group(2)) + 1)

    def is_list(self, root: str) -> bool:
        return root in self._counts

    def count(self, root: str) -> int:
        return self._counts.get(root, 0)

    def prefix(self, root: str, index: int | None) -> str | None:
        if index is None:
            return None
        return f"{root}[{index}]" if self.is_list(root) else root

    def get(self, root: str, index: int, leaf: str) -> Any:
        return self._c.get(f"{self.prefix(root, index)}.{leaf}")

    def key_for(self, root: str, index: int | None, detail: str, has_parts: bool) -> str | None:
        prefix = self.prefix(root, index)
        if prefix is None:
            return None
        if detail in _PARTS:
            for leaf in _ADDRESS_LEAVES:
                base = f"{prefix}.{leaf}"
                if detail != "street":
                    key = f"{base}#{detail}"
                elif has_parts:
                    # With separate city and state boxes the address box takes the street only.
                    key = f"{base}#street" if f"{base}#city" in self._c else base
                else:
                    key = base
                if key in self._c:
                    return key
            if detail == "state" and root == "licensure":
                return self._first(prefix, _RECORD_LEAVES["license_state"])
            return None
        if detail == "dates":
            if f"{prefix}#dates" in self._c:
                return f"{prefix}#dates"
            return self._first(prefix, _RECORD_LEAVES["start"]) or self._first(prefix, _RECORD_LEAVES["end"])
        return self._first(prefix, _RECORD_LEAVES.get(detail, ()))

    def _first(self, prefix: str, leaves: tuple[str, ...]) -> str | None:
        return next((f"{prefix}.{leaf}" for leaf in leaves if f"{prefix}.{leaf}" in self._c), None)

    def matching(self, root: str, qualifier: str) -> list[int]:
        """Entries a heading can mean, in record order."""
        if not self.is_list(root):
            return [0] if any(k.startswith(f"{root}.") for k in self._c) else []
        indexes = list(range(self.count(root)))
        text = lambda i, leaf: str(self.get(root, i, leaf) or "")
        if root == "education":
            medical = [i for i in indexes if _MEDICAL.search(text(i, "degree"))]
            if qualifier == "medical":
                return medical
            if qualifier == "undergraduate":
                rest = [i for i in indexes if i not in medical]
                return [i for i in rest if _BACHELOR.search(text(i, "degree"))] or rest
            if qualifier == "other":
                return [i for i in indexes if i not in medical and not _BACHELOR.search(text(i, "degree"))]
        if root == "licensure":
            dea = [i for i in indexes if "dea" in text(i, "type").lower()]
            if qualifier == "dea":
                return dea
            if qualifier == "none":
                return []
            plain = [i for i in indexes if i not in dea]
            if qualifier.startswith("state:"):
                return [i for i in plain if same_state(text(i, "state"), qualifier[6:])]
            return plain
        if root == "postgraduate_training" and qualifier in _TRAINING_KINDS:
            return [i for i in indexes if qualifier in text(i, "type").lower()]
        return indexes


class _Entry:
    def __init__(self, qualifier: str, index: int | None):
        self.qualifier, self.index = qualifier, index
        self.seen: set[str] = set()
        self.filled: set[str] = set()
        self.field_ids: dict[str, str] = {}  # detail -> field id, for the street/part fix-up


def map_sections(fields: list[dict[str, Any]], candidates: dict[str, Any], is_provider_rule):
    """Return ({field id: (record key or None, layer, authored)}, {field id: section}) for boxes in a repeating section.

    `is_provider_rule(descriptor)` says whether a box asks for one of the provider's own details
    (name, SSN, NPI); such a box ends the current section.
    """
    record = _Record(candidates)
    decisions: dict[str, tuple[str | None, str, bool]] = {}
    zones: dict[str, str] = {}  # field id -> the record section its part of the form is about
    entries: dict[str, _Entry] = {}
    used: dict[str, set[int]] = {}
    current: str | None = None
    last_section = None
    from_heading: dict[str, str] = {}
    closed = False
    titled = False
    foreign = 0

    def start(root: str, qualifier: str) -> _Entry:
        taken = used.setdefault(root, set())
        previous = entries.get(root)
        if previous and not previous.filled and previous.index is not None:
            taken.discard(previous.index)  # a heading opened it, but no box used it
        index = next((i for i in record.matching(root, qualifier) if i not in taken), None)
        if index is not None:
            taken.add(index)
        entries[root] = _Entry(qualifier, index)
        return entries[root]

    def enter(root: str, text: str, may_start: bool, heading: bool = False) -> None:
        nonlocal current
        qualifier = _qualifier(root, text) if may_start else ""
        if heading:
            from_heading[root] = qualifier
        elif from_heading.get(root):
            qualifier = ""  # the heading already said which entries these boxes are for
        entry = entries.get(root)
        if entry is None:
            start(root, qualifier)
        elif (qualifier and qualifier != entry.qualifier) or (current != root and entry.seen and may_start):
            start(root, qualifier or "")
        current = root

    for field in fields:
        kind = field.get("field_type")
        descriptor, authored = _readable(field)
        numbered = _is_heading(field.get("block") or "")
        titled = titled or numbered
        # Once a form shows numbered section titles, only those change the section: a continuation
        # page has none, and its boxes still belong to the last title.
        section = (field.get("block") or "") if numbered else (last_section if titled else field.get("section") or "")
        if section != last_section:
            last_section = section
            foreign = 0
            root = _trigger(section) if section else None
            if root:
                if root != current or _qualifier(root, section) != entries[root].qualifier:
                    enter(root, section, may_start=True, heading=True)
            elif section and (numbered or _FOREIGN.search(section)):
                current = None  # a heading for something the record does not hold
            if not root:
                from_heading.clear()
            closed = bool(section) and numbered and not root
        if not descriptor:
            continue
        if _FOREIGN.search(descriptor):
            current, foreign = None, _FOREIGN_REACH  # the next few boxes describe that other person or place
            continue
        root = _trigger(descriptor)
        is_text = kind in ("text", "combobox", "listbox")
        if (closed or foreign > 0) and root != "contact_information":
            root = None  # under a section about something else, a stray word does not open a record section
        foreign -= 1
        if root:
            enter(root, descriptor, may_start=is_text)
        if current is None:
            continue
        entry = entries[current]
        signature = f"{'t' if is_text else 'c'}:{_signature(descriptor)}"
        selector = kind == "checkbox" and current == "postgraduate_training" and descriptor.lower().startswith(_TRAINING_KINDS)
        if (is_text or selector) and signature in entry.seen:
            entry = start(current, entry.qualifier)
        entry.seen.add(signature)
        zones[field["id"]] = current

        if not is_text:
            if kind == "checkbox" and current == "postgraduate_training" and entry.index is not None:
                wanted = next((k for k in _TRAINING_KINDS if descriptor.lower().startswith(k)), None)
                if wanted:
                    held = str(record.get(current, entry.index, "type") or "").lower()
                    decisions[field["id"]] = ("@checked" if wanted in held else None, LAYER if wanted in held else BLANK_LAYER, authored)
            continue
        if is_provider_rule(descriptor) and _trigger(descriptor) != current:
            current = None
            zones.pop(field["id"], None)
            continue
        detail = _leaf(current, descriptor)
        if current == "contact_information" and detail not in _PARTS:
            detail = None
        if detail == "amount" and re.search(r"occurrence|aggregate", descriptor, re.I):
            detail = "split_amount"  # the record holds one combined figure; half of it must not be guessed
        if detail is None:
            if entry.index is None and current != "contact_information":
                decisions[field["id"]] = (None, BLANK_LAYER, authored)  # the record has no such entry
            continue
        if detail in entry.filled and detail not in (*_PARTS, "end"):
            if detail != _IDENTITY.get(current):
                decisions[field["id"]] = (None, BLANK_LAYER, authored)  # a second box for a detail already placed
                continue
            entry = start(current, entry.qualifier)  # "Previous employer" after "Current employer"
            entry.seen.add(signature)
        has_parts = bool(entry.filled & {"city", "state", "zip"}) or detail in ("city", "state", "zip")
        key = record.key_for(current, entry.index, detail, has_parts)
        entry.filled.add(detail)
        entry.field_ids[detail] = field["id"]
        decisions[field["id"]] = (key, LAYER if key else BLANK_LAYER, authored)
        if detail in ("city", "state", "zip") and "street" in entry.field_ids:
            street_key = record.key_for(current, entry.index, "street", has_parts=True)
            decisions[entry.field_ids["street"]] = (street_key, LAYER if street_key else BLANK_LAYER, authored)
    return decisions, zones
