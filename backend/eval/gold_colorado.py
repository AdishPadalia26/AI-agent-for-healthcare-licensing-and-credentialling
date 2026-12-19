"""Answer key for the core pages (4, 5, 7, 8, 9) of the Colorado Health Care Professional Credentials Application.

Status: DRAFT. HELD-BACK form: written from the field names and printed labels of the form before
the mapping code was ever run on it, and never used to tune that code. Spec language: gold_texas.py.
Boxes not listed are not scored.
"""

GOLD: dict[str, object] = {}


def put(names, expectation):
    for name in names if isinstance(names, (list, tuple)) else [names]:
        GOLD[name] = expectation


HOME = "contact_information.address"

# ---- Page 4: personal
put(["Last Name", "First"], "full_name")
put(["Other Name used", "Dates used mmddyyyy From", "To", "Name", "Dates used mmddyyyy From_2", "To_2", "Name_2"], None)
put("C Home Address", f"{HOME}#street")
put("City", f"{HOME}#city")
put("State", f"{HOME}#state")
put("Zip", f"{HOME}#zip")
put("D Home Telephone Number", "contact_information.phone")
put("Cell Phone", "skip")  # the records hold one phone number
put("Email", "contact_information.email")
put("Social Security Number", "ssn")
put("Place of birth", "place_of_birth")
put("National Provider Identifier #", "npi")

# ---- Page 5: practice details the records do not hold
put(["Office Fax #", "Office Managers Telephone Number", "Office Manager Email", "Credentialing Email", "Pager Number",
     "Answering Service Number", "Federal Tax ID Number for this Practice Address", "Medicare Provider",
     "Colorado Medicaid Provider", "Provider Website"], None)

# ---- Page 7: licences
for n, (kind, number, state, expires, obtained, relinquished) in enumerate([
    ("Type of License Certificate or Registration", "Number", "StateInstitution", "Expiration Date mmyy", "Year Obtained", "Year Relinquished"),
    ("Type of License Certificate or Registration_2", "Number_2", "StateInstitution_2", "Expiration Date", "Year Obtained_1", "Year Relinquished_1"),
    ("Type of License Certificate or Registration_3", "Number_3", "StateInstitution_3", "Expiration Date mmyy_2", "Year Obtained_2", "Year Relinquished_2"),
]):
    entry = f"@license:state:{n}"
    put(kind, f"{entry}:type")
    put(number, f"{entry}:license_number")
    put(state, f"{entry}:state")
    put(expires, f"{entry}:expiration_date")
    put(obtained, f"{entry}:issue_date")
    put(relinquished, None)
put("DEA Registration Number", "@license:dea:license_number")
put("Expiration Date mmyy_3", "@license:dea:expiration_date")
put(["Prescriptive Authority #", "Date Issued mm/yy"], None)

# ---- Page 8: ECFMG and education, in record order
put("ECFMG Number", "ecfmg_certification_number")
put("Date Issued mmyy", "ecfmg_issue_date")
put(["Fifth Pathway", "Date of Attendance From mmddyyy", "To_4"], None)
for n, (school, degree, graduated, major, address, email, phone, fax, start, end) in enumerate([
    ("Complete School Name", "DegreesCertification Received", "Graduation Datemmyy", "Course of Study or Major", "Address 111",
     "Email 111", "Telephone 111", "Fax 111", "Dates Attended From mmyy", "To_5"),
    ("Complete School Name_2", "DegreesCertification Received_2", "Graduation Datemmyy_2", "Course of Study or Major_2", "Address 222",
     "Email 222", "Telephone 222", "Fax 222", "Dates Attended From mmyy_2", "To_6"),
    ("Complete School Name_3", "DegreesCertification Received_3", "Graduation Datemmyy_3", "Course of Study or Major_3", "Address 333",
     "Email 333", "Telephone_3", "Fax_3", "Dates Attended From mmyy_3", "To_7"),
]):
    entry = f"@list:education:{n}"
    put(school, f"{entry}:institution")
    put(degree, f"{entry}:degree")
    put(graduated, f"{entry}:end_date")
    put(start, f"{entry}:start_date")
    put(end, f"{entry}:end_date")
    put(address, "skip")  # the form has one address box; the records hold a city and state only
    put([major, email, phone, fax], None)

# ---- Page 9: internship, residency, fellowship, in record order
for n, suffix in enumerate(["", "_2", "_3"]):
    entry = f"@list:postgraduate_training:{n}"
    first = "Pg9" if n < 2 else "pg9"
    put(f"{first}_Institution Name{suffix}", f"{entry}:institution")
    put(f"pg9_Specialty{suffix}", f"{entry}:specialty")
    put(f"Dates Attended mmyy From{suffix}", f"{entry}:start_date")
    put(f"pg9_To_{4 + n}", f"{entry}:end_date")
    put(f"Date of Completion mmyy{suffix}", f"{entry}:end_date")
    put(f"pg9_Address{suffix}", f"{entry}:location#street")
    put(f"pg9_City_{5 + n}", f"{entry}:location#city")
    put(f"pg9_State{n + 1}", f"{entry}:location#state")
    put(f"pg9_Zip_{5 + n}", f"{entry}:location#zip")
    put([f"Name of Program Director{suffix}", f"pg9_Fax{suffix}", f"pg9_Telephone Number_{2 + n}", f"Email{n + 1}_pg9"], None)
    for box, kind in zip((f"Internship{suffix}", f"Residency{suffix}", f"Fellowship{suffix}"), ("intern", "residen", "fellow")):
        put(box, {"tick_if": f"{entry}:type", "contains": kind})
