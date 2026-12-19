"""Answer key for the core pages (3, 6, 7, 8) of the Washington Practitioner Application packet.

Status: DRAFT. HELD-BACK form: written from the field names and printed labels of the form before
the mapping code was ever run on it, and never used to tune that code. Spec language: gold_texas.py,
plus "@license:st:<XX>:<leaf>" for the licence of one state. Sections 9, 10, 11 of this form are
internship, residency, and fellowship. Boxes not listed are not scored.
"""

GOLD: dict[str, object] = {}


def put(names, expectation):
    for name in names if isinstance(names, (list, tuple)) else [names]:
        GOLD[name] = expectation


HOME = "contact_information.address"

# ---- Page 3: personal
put(["Last Name include suffix Jr Sr III", "First"], "full_name")
put("List any other names under which you have been known by reference licensing and or educational institutions", None)
put("Home Mailing Address", f"{HOME}#street")
put("City", f"{HOME}#city")
put("State", f"{HOME}#state")
put("Zip Code", f"{HOME}#zip")
put("EMail Address", "contact_information.email")
put("Birth Date mmddyyyy", "date_of_birth")
put("Birth Place city state country", "place_of_birth")
put("Citizenship", "citizenship")
put("Social Security Number", "ssn")
put("Languages Fluently Spoken by Practitioner", "@languages")
put("NPI", "npi")
put(["Medicare Number WA", "Medicaid DSHS Numbers", "L  I Numbers"], None)

# ---- Pages 4 and 5: "admitting physician" rows describe another doctor, not the applicant's own affiliations
put(["Name of Admitting PhysicianPracticeClinicGroupRow1", "Hospital Where privilegedRow1",
     "Name of Admitting PhysicianPracticeClinicGroupRow2", "Hospital Where privilegedRow2",
     "Hospital Where privilegedRow12", "Name of Admitting PhysicianPracticeClinicGroupRow22",
     "Hospital Where privilegedRow22"], None)

# ---- Page 6: licences, registrations, education
put("Washington State Professional License/registration Cert Number", "@license:st:WA:license_number")
put("Issue Date", "@license:st:WA:issue_date")
put("Expiration Date", "@license:st:WA:expiration_date")
put("Name of Sponsor if required by licensure eg Physicians Assistant", None)
put("Drug Enforcement Administration DEA Registration Number", "@license:dea:license_number")
put("ECFMG Number applicable to foreign medical graduates", "ecfmg_certification_number")
put("Date Issued", "ecfmg_issue_date")
# Other state licences: the first row is scored (any licence); how many more rows fill depends on the record.
put("State_4", "@leaf:licensure:state")
put("LicRegCert Number", "@leaf:licensure:license_number")
put("Exp Date", "@leaf:licensure:expiration_date")
for suffix in ("", "_2", "_3"):
    put([f"Yr Relinquish{suffix}", f"Reason{suffix}"], None)
put("College or University Name", "@edu:premed:institution")
put("6 - Degree Received", "@edu:premed:degree")
put("6 - Grad Date", "@edu:premed:end_date")
put("Mailing Address", "@edu:premed:location#street")
put("City_4", "@edu:premed:location#city")
put("State_7", "@edu:premed:location#state")
put("Zip Code_4", "@edu:premed:location#zip")
put("MedicalProfessional School", "@edu:medical:institution")
put("Start Date mmyyyy", "@edu:medical:start_date")
put("Graduation Date mmyyyy", "@edu:medical:end_date")
put("Degree Received", "@edu:medical:degree")
put("Mailing Address_3", "@edu:medical:location#street")
put("City_6", "@edu:medical:location#city")
put("State_9", "@edu:medical:location#state")
put("Zip Code_6", "@edu:medical:location#zip")
# A second medical school row: a record may hold two medical degrees, so not scored.
put(["MedicalProfessional School_2", "Degree Received_2", "Start Date mmyyyy_2", "Graduation Date mmyyyy_2"], "skip")

# ---- Page 7: internship (9), residencies (10), fellowships (11)
for section, kind, rows in (("9", "intern", (1,)), ("10", "residen", (1, 2)), ("11", "fellow", (1, 2))):
    for row in rows:
        entry = f"@pg:{kind}:{row - 1}"
        put(f"{section} - Institution{row}", f"{entry}:institution")
        put(f"{section} - From mmyyyy{row}", f"{entry}:start_date")
        put(f"{section} - To mmyyyy{row}", f"{entry}:end_date")
        if section != "11":
            put(f"{section} - Specialty{row}", f"{entry}:specialty")
        put([f"{section} - Program Director{row}", f"{section} - Phone Number{row}", f"{section} - Fax Number{row}"], None)

# ---- Page 8: board certification rows, hospital affiliations
for row in (1, 2, 3):
    entry = f"@board:{row - 1}"
    put(f"14 - Issuing BoardEntity and State IssuedRow{row}", f"{entry}:board")
    put(f"14 - SpecialtyRow{row}", f"{entry}:specialty")
    put(f"14 - Date CertifiedRow{row}", f"{entry}:start_date")
    put(f"14 - Expiration Date if anyRow{row}", f"{entry}:end_date")
    put(f"14 - Date RecertifiedRow{row}", None)
put("16A - Name of Primary Admitting Hospital", "@list:hospital_privileges:0:hospital")
put("16A - Status active provisional courtesy temporary etc", "@list:hospital_privileges:0:status")
put("16A - Appointment Date", "@list:hospital_privileges:0:start_date")
put("16A - Name of Secondary Admitting Hospital", "@list:hospital_privileges:1:hospital")
put("16A - Status", "@list:hospital_privileges:1:status")
put("16A - Appointment Date_2", "@list:hospital_privileges:1:start_date")
put(["16A - Fax Number_14", "16A - Fax Number_15", "16A - Department", "16A - Department_2"], None)
