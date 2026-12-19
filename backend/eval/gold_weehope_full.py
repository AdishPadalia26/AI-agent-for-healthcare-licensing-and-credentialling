"""Full-form answer key for the Weehope TX application, drafted from the rendered pages.

Status: DRAFT, written by the same assistant that wrote the mapping rules. It needs a human check
before its scores are trusted; see eval/gold_weehope_full.csv for a review sheet.

Each form field name maps to one expectation:
  "skip"                     not scored: ambiguous, composite, or outside the record schema's reach
  None                       the record cannot answer this box; any auto-filled value is wrong
  "full_name"                a record key path
  "@license:texas:<leaf>"    the Texas state license entry; "@license:dea:<leaf>" the DEA entry
  "@edu:premed:<leaf>"       first non-medical education entry; "@edu:medical:<leaf>" the MD/DO/MBBS entry
  "@pg:<kind>:<n>:<leaf>"    nth postgraduate entry whose type contains kind (intern, residen, fellow)
  "@board:<n>:<leaf>"        nth board certification
  "@leaf:<root>:<leaf>"      any entry of a list root with that leaf; row order on the form is not graded
  "@languages"               all languages joined
  {"checkbox": key, "when": bool}   box should be checked exactly when record[key] == when
"""

GOLD: dict[str, object] = {}


def put(names, expectation):
    for name in names if isinstance(names, (list, tuple)) else [names]:
        GOLD[name] = expectation


def texts(start, end):
    return [f"Text{n}" for n in range(start, end + 1)]


# ---- Page 2: personal data
put("1 Name", "full_name")
put("EMail Address", "contact_information.email")
put("2 Other NamesPreviously Used", None)
put("3 Social Security Number", "ssn")
put("4 NPI National Provider Identifier", "npi")
put("5 Place ofBirth", "place_of_birth")
put("6 Gender", "gender")
put("Citizenship", "citizenship")
put(["8 lfNot US Citizen Visa", "Status", "Expiration Date"], "skip")  # depends on citizenship
put("9 Name of SpouseSignificant OtherDomestic Partner", None)
put("10 LocalResidenceREQUIRED", "contact_information.address")
put("Practitioners BeeperCell Number", "contact_information.phone")
put(["Answering Service Number", "11 Practitioner Call Coverage", "12 Date of Relocation to TX If Applicable",
     "Date Expected toBeginPractice", "Admit Privileges YESNO lfNO Alternate Arrangements With Whom"], None)
put("Specialty", "board_certifications[0].specialty")

# ---- Page 3: office information and licenses
put(["13 Local Primaiy PracticeGroup Name", "Complete Office Address"], "skip")  # may be the current employer
put(["Office Phone", "FAX Number", "Email", "Preferred Method of Contact Phone", "Fax", "Email_2", "13A TaxID",
     "Name Affiliated wfaxID", "14 OfficeCredentialing Contact Name Address", "Title", "Phone Number",
     "FAX Number_2", "Email_3", "15 Secondary Office Address", "Title_2", "Phone Number_2", "FAX Number_3",
     "Email_4"], None)
put("16 Languagesother than EnglishSpokenin Your Office by You", "@languages")
put("17 Texas Medical license No", "@license:texas:license_number")
put("Date lssued", "@license:texas:issue_date")
put("Date Expires", "@license:texas:expiration_date")
put(["State 1", "State 2", "State 3", "State 4"], "skip")  # one box holds state, number, and dates

# ---- Page 4: DEA, examinations, certifications, pre-medical education
put("18 Federal DEARegistrationNo", "@license:dea:license_number")
put("Date Expires_2", "@license:dea:expiration_date")
put(["TX DPS No", "DateExpires", "FLEX Exam", "Date Taken", "USMLENo", "Date Taken_2",
     "National Board ofMedical Examiners", "Date Taken_3", "TYPE"], None)
put("ECFMGNo", "ecfmg_certification_number")
put("Date of Certification", "ecfmg_issue_date")
for kind in ("ACLS", "ATLS", "BLS", "NALS", "PALS", "OTHER", "OTHER_2"):
    put([f"DATE OF CERTIFICATION{kind}", f"EXPIRATION DATE{kind}"], None)
put("Facility Name", "@edu:premed:institution")
put("Mailing Address", "@edu:premed:location")
put(["Phone", "FAX"], None)
put("FROMMoNr", "@edu:premed:start_date")
put("TOMoNr", "@edu:premed:end_date")
put("Degree Earned", "@edu:premed:degree")

# ---- Page 5: medical education and internships
put("Text1", "@edu:medical:institution")
put("Text2", "@edu:medical:location")
put(texts(3, 4), None)
put("Text5", "@edu:medical:start_date")
put("Text6", "@edu:medical:end_date")
put("Text7", "@edu:medical:degree")


def training(first, kind, n):
    """Type/specialty, facility, address, phone, fax, from, to, director, email, phone."""
    put(f"Text{first}", f"@pg:{kind}:{n}:specialty")
    put(f"Text{first + 1}", f"@pg:{kind}:{n}:institution")
    put(texts(first + 2, first + 4), None)
    put(f"Text{first + 5}", f"@pg:{kind}:{n}:start_date")
    put(f"Text{first + 6}", f"@pg:{kind}:{n}:end_date")
    put(texts(first + 7, first + 9), None)


training(8, "intern", 0)
training(18, "intern", 1)
# ---- Page 6: residencies and fellowship
training(28, "residen", 0)
training(38, "residen", 1)
training(48, "fellow", 0)

# ---- Page 7: fifth pathway and other postgraduate education
put(texts(58, 66), None)
put(texts(67, 86), "skip")  # could hold further training or degrees; ambiguous

# ---- Page 8: board certifications and military service
put("Text87", "@board:0:board")
put("Text88", None)
put("Text89", "@board:0:start_date")
put("Text90", "@board:0:end_date")
put(texts(91, 92), None)
put("Text93", "@board:1:board")
put("Text94", None)
put("Text95", "@board:1:start_date")
put("Text96", "@board:1:end_date")
put("Text97", "skip")
put("Check Box98", {"checkbox": "has_military_service", "when": True})
put("Check Box99", {"checkbox": "has_military_service", "when": False})
put(texts(100, 105), "skip")  # only answerable for veterans

# ---- Page 9: employed and academic positions (rows are not graded by order)
for first in (106, 116, 126):
    put(f"Text{first}", "@leaf:employment_history:employer")
    put(f"Text{first + 1}", "@leaf:employment_history:start_date")
    put(f"Text{first + 2}", "@leaf:employment_history:end_date")
    put(texts(first + 3, first + 9), None)

# ---- Pages 10 and 11: private practice and other affiliations
for first, last in ((136, 143), (144, 150), (151, 157), (158, 164), (165, 171), (172, 178)):
    put(f"Text{first}", "@leaf:employment_history:employer")
    put(f"Text{first + 1}", "@leaf:employment_history:start_date")
    put(f"Text{first + 2}", "@leaf:employment_history:end_date")
    put(texts(first + 3, last), None)

# ---- Pages 11 and 12: hospital memberships
for first in (179, 188, 196, 204):
    put(f"Text{first}", "@leaf:hospital_privileges:hospital")
    put(f"Text{first + 1}", "@leaf:hospital_privileges:start_date")
    put(f"Text{first + 2}", "@leaf:hospital_privileges:end_date")
    put(texts(first + 3, first + 6), None)
    put(f"Text{first + 7}" if first != 179 else "Text186", "skip")  # staff category
put(["Check Box187", "Check Box212", "Check Box213", "Check Box214"], None)

# ---- Page 13: malpractice insurance. Field names here are misaligned with their boxes.
put("Attach additional sheets if necessary", "professional_liability_insurance.carrier")  # the carrier box
put("48 Present Carrier for Texas Practice", None)  # really the mailing address box
put("Mailing Address_2", None)  # really the phone box
put("Phone Number_3", "professional_liability_insurance.policy_number")  # really the policy number box
put(["Effective Date", "Expiration Date_2"], "skip")  # really occurrence and aggregate amounts
put(["undefined", "49 PreviousCarrier", "Mailing Address_3", "Phone Number_4", "Effective Date_2", "Expiration Date_3",
     "undefined_2", "50 PreviousCarrier", "Mailing Address_4", "Phone Number_5", "Effective Date_3", "Expiration Date_4"], None)

# ---- Page 14: earlier carriers and medical references
put(texts(215, 231) + ["Text320"], None)
for first in (232, 238):
    put(f"Text{first}", "@leaf:peer_references:name")
    put(f"Text{first + 1}", "skip")  # specialty is not in the record
    put(f"Text{first + 2}", "skip")
    put(f"Text{first + 3}", "@leaf:peer_references:phone")
    put(f"Text{first + 4}", None)
    put(f"Text{first + 5}", "@leaf:peer_references:email")
# ---- Page 15: third reference and questionnaire
put("Text244", "@leaf:peer_references:name")
put(["Text245", "Text246"], "skip")
put("Text247", "@leaf:peer_references:phone")
put("Text248", None)
put("Text249", "@leaf:peer_references:email")
QUESTIONS = {  # question letter: (yes box, no box, record fact or None)
    "A1": (250, 251, None), "A2": (252, 253, "has_license_disciplinary_action"), "B": (254, 255, None),
    "C": (256, 257, None), "D": (258, 259, None), "E": (260, 261, None), "F": (262, 263, None), "G": (264, 265, None),
    "H": (266, 267, None), "I": (268, 269, None), "J1": (270, 271, "has_malpractice_history"), "J2": (272, 273, None),
    "K": (274, 275, None), "L": (276, 277, None), "M": (278, 279, None), "N": (280, 281, None), "O": (282, 283, None),
    "P": (284, 285, "has_criminal_history"), "Q": (286, 287, None), "R": (288, 289, None), "S": (290, 291, None),
}
for yes, no, fact in QUESTIONS.values():
    put(f"Check Box{yes}", {"checkbox": fact, "when": True} if fact else "skip")
    put(f"Check Box{no}", {"checkbox": fact, "when": False} if fact else "skip")

# ---- Page 16: attestation
put("Text292", "full_name")
put("Signature295", "skip")
put("Text296", None)  # signing date

# ---- Page 17: malpractice claim worksheet
put("Text297", "full_name")
put(texts(298, 319), "skip")
