"""Known corrections for specific forms whose widget names do not describe their boxes.

Some PDFs carry field names that were shifted when the form was built: on the Weehope TX
application, the widget named "48 Present Carrier for Texas Practice" is really the carrier's
mailing address box. A profile replaces those names with what the box asks, read from the page.
A profile applies only when every one of its required field names is present in the form.
"""
from __future__ import annotations

from typing import Any


def _carrier(prefix: str, names: tuple[str, str, str, str, str, str]) -> dict[str, str]:
    name, address, phone, policy, occurrence, aggregate = names
    return {
        name: f"{prefix} Name",
        address: f"{prefix} Mailing Address",
        phone: f"{prefix} Phone Number",
        policy: f"{prefix} Policy No",
        occurrence: f"{prefix} Occurrence Coverage Amount",
        aggregate: f"{prefix} Aggregate Coverage Amount",
    }


PROFILES: list[dict[str, Any]] = [
    {
        "name": "Weehope TX credentialing application",
        "requires": {"48 Present Carrier for Texas Practice", "Attach additional sheets if necessary", "17 Texas Medical license No"},
        "descriptors": {
            # Page 13: each box's name belongs to the box before it.
            "Attach additional sheets if necessary": "Present Carrier",
            "48 Present Carrier for Texas Practice": "Present Carrier Mailing Address",
            "Mailing Address_2": "Present Carrier Phone Number",
            "Phone Number_3": "Policy No",
            "Effective Date": "Present Carrier Occurrence Coverage Amount",
            "Expiration Date_2": "Present Carrier Aggregate Coverage Amount",
            **_carrier("Second Previous Carrier", ("undefined", "49 PreviousCarrier", "Mailing Address_3", "Phone Number_4", "Effective Date_2", "Expiration Date_3")),
            **_carrier("Third Previous Carrier", ("undefined_2", "50 PreviousCarrier", "Mailing Address_4", "Phone Number_5", "Effective Date_3", "Expiration Date_4")),
        },
    },
]


def apply_profile(fields: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach a corrected descriptor to misnamed fields of a recognised form."""
    names = {f.get("field_name") for f in fields}
    for profile in PROFILES:
        if profile["requires"] <= names:
            fixes = profile["descriptors"]
            return [{**f, "descriptor": fixes[f["field_name"]]} if f.get("field_name") in fixes else f for f in fields]
    return fields
