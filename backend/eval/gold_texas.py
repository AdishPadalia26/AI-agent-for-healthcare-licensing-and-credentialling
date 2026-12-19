"""Answer key for pages 1 to 3 of the Texas Standardized Credentialing Application (LHL234).

Status: DRAFT by the assistant that wrote the mapping code; this form is used for tuning.
Written from the printed labels on the form. Spec language: see gold_weehope_full.py, plus
  "@list:<root>:<n>:<leaf>"       nth entry of a record list
  "@license:state:<n>:<leaf>"     nth licence that is not a DEA registration
  "<spec>#street|city|state|zip"  one part of a one-line address
  "<entry spec>:#dates"           "start to end" of that entry
  {"tick_if": spec, "equals"|"contains": text}   checkbox ticked when the record value matches
Boxes not listed are not scored.
"""

GOLD: dict[str, object] = {}


def put(names, expectation):
    for name in names if isinstance(names, (list, tuple)) else [names]:
        GOLD[name] = expectation


HOME = "contact_information.address"

# ---- Page 1: individual information
put(["LAST NAME_1", "FIRST NAME_1"], "full_name")
put(["JR, SR, ETC_1", "MAIDEN NAME_1", "YEARS ASSOCIATED YYYY-YYYY_1", "OTHER NAME_1", "YEARS ASSOCIATED YYYY-YYYY_1a"], None)
put("HOME MAILING ADDRESS_1", f"{HOME}#street")
put("CITY_1", f"{HOME}#city")
put("STATE/COUNTRY_1", f"{HOME}#state")
put("POSTAL CODE_1", f"{HOME}#zip")
put("HOME PHONE NUMBER_1", "contact_information.phone")
put("SOCIAL SECURITY NUMBER_1", "ssn")
put("Female_1", {"tick_if": "gender", "equals": "female"})
put("Male_1", {"tick_if": "gender", "equals": "male"})
put(["CORRESPONDENCE ADDRESS_1", "CITY_2", "STATE/COUNTRY_2", "POSTAL CODE_2", "PHONE NUMBER_2"], "skip")  # may equal home
put("FAX NUMBER_2", None)
put("EMAIL__2", "contact_information.email")
put("DATE OF BIRTH MMDDYYYY_2", "date_of_birth")
put("PLACE OF BIRTH_2", "place_of_birth")
put("CITIZENSHIP_2", "citizenship")
put(["IF NOT AMERICAN CITIZEN VISA NUMBER  STATUS", "DATES OF SERVICE (MM/DDYYYY) TO (MMD YYYY)", "LAST LOCATION_2",
     "BRANCH OF SERVICE_2"], None)

# Professional degree: the medical (or dental) school entry
put("PROFESSIONAL DEGREE MEDICAL DENTAL CHIROPRACTIC ETC Issuing Institution:", "@edu:medical:institution")
put("ADDRESS__3", "@edu:medical:location#street")
put("CITY_3", "@edu:medical:location#city")
put("STATE/COUNTRY_3", "@edu:medical:location#state")
put("POSTAL CODE_3", "@edu:medical:location#zip")
put("DEGREE__3", "@edu:medical:degree")
put("ATTENDANCE DATES (MM/YYYY TO MMYYYY_3", "@edu:medical:#dates")

# Post-graduate education, first and second entry (form order = record order)
for n, (specialty, kinds, institution, address, dates, directors) in enumerate([
    ("POSTGRADUATE EDUCATION SPECIALTY Internship Residency Fellowship Teaching Appointment",
     ("Internship_5", "Residency_6", "Fellowship_7"), "INSTITUTION",
     ("ADDRESS_2", "CITY__3", "STATE/COUNTRY_4", "POSTAL CODE_4"), "ATTENDANCE DATES (MMYYYY TO MMYYYY)_4",
     ("PROGRAM DIRECTOR", "CURRENT PROGRAM DIRECTOR (IF KNOWN)")),
    ("POSTGRADUATE EDUCATION SPECIALTY Internship Residency Fellowship Teaching Appointment_2",
     ("Internship_10", "Residency_11", "Fellowship_12"), "INSTITUTION_2",
     ("ADDRESS_3", "CITY_4", "STATE/COUNTRY_5", "POSTAL CODE_5"), "ATTENDANCE DATES MMYYYY TO MMYYYY_2",
     ("PROGRAM DIRECTOR_2", "CURRENT PROGRAM DIRECTOR IF KNOWN_2")),
]):
    entry = f"@list:postgraduate_training:{n}"
    put(specialty, f"{entry}:specialty")
    for box, kind in zip(kinds, ("intern", "residen", "fellow")):
        put(box, {"tick_if": f"{entry}:type", "contains": kind})
    put(institution, f"{entry}:institution")
    for box, part in zip(address, ("street", "city", "state", "zip")):
        put(box, f"{entry}:location#{part}")
    put(dates, f"{entry}:#dates")
    put(directors, None)  # the sample records hold no program director
put(["Teaching Appointment_8", "Teaching Appointment_13"], "skip")

# ---- Page 2: other graduate education, licences, registrations
# Whether a bachelor's degree counts as "other graduate-level education" is a judgement call: not scored.
put(["OTHER GRADUATELEVEL EDUCATION Issuing Institution", "DEGREE_2", "ATTENDANCE DATES MMYYYY TO MMYYYY_3"], "skip")
put(["ADDRESS_4", "CITY_6", "STATE/COUNTRY_6", "POSTAL CODE_6"], "skip")

for n, (kind, number, state, issued, expires) in enumerate([
    ("LICENSE TYPE", "LICENSE NUMBER", "STATE OF REGISTRATION", "ORIGINAL DATE OF ISSUE (MM/DD/YYYY)", "Expiration Date_100"),
    ("LICENSE TYPE_2", "LICENSE NUMBER_2", "STATE OF REGISTRATION_2", "ORIGINAL DATE OF ISSUE MMDDYYYY_2", "Expiration Date_99"),
    ("LICENSE TYPE_3", "LICENSE NUMBER_3", "STATE OF REGISTRATION_3", "ORIGINAL DATE OF ISSUE MMDDYYYY_3", "Expiration Date_98"),
]):
    entry = f"@license:state:{n}"
    put(kind, f"{entry}:type")
    put(number, f"{entry}:license_number")
    put(state, f"{entry}:state")
    put(issued, f"{entry}:issue_date")
    put(expires, f"{entry}:expiration_date")
put("DEA Number:", "@license:dea:license_number")
put("ORIGINAL DATE OF ISSUE MMDDYYYY_4", "@license:dea:issue_date")
put("EXPIRATION DATE MMDDYYYY", "@license:dea:expiration_date")
put(["DPS Number:", "ORIGINAL DATE OF ISSUE (MM/DD/YYYY)_5", "EXPIRATION DATE (MM/DD/YYYY)_2", "OTHER CDS (PLEASE SPECIFY)",
     "NUMBER", "STATE OF REGISTRATION_4", "ORIGINAL DATE OF ISSUE MMDDYYYY_6", "Expiration Date_97", "UPIN_6",
     "ARE YOU A PARTICIPATING MEDICARE PROVIDER Yes No Medicare Provider Number:",
     "ARE YOU A PARTICIPATING MEDICAID PROVIDER Yes No Medicaid Provider Number:"], None)
put("NATIONAL PROVIDER IDENTIFIER WHEN AVAILABLE_6", "npi")
put("ECFMG Number_28", "ecfmg_certification_number")
put("ECFMG ISSUE DATE (MM/DD/YYYY)", "ecfmg_issue_date")

# Specialties and board certification: primary, secondary, additional = board entries 0, 1, 2
for n, (specialty, board, initial, recert, expires) in enumerate([
    ("PRIMARY SPECIALTY", "BOARD CERTIFIED Yes No Name of Certifying Board:", "INITIAL CERTIFICATION DATE (MM/YYYY)",
     "RECERTIFICATION DATE(S), IF APPLICABLE (MM/YYYY)", "EXPIRATION DATE, IF APPLICABLE (MM/YYYY)"),
    ("SECONDARY SPECIALTY", "BOARD CERTIFIED Yes No Name of Certifying Board:_2", "INITIAL CERTIFICATION DATE MMYYYY_2",
     "RECERTIFICATION DATES IF APPLICABLE MMYYYY_2", "EXPIRATION DATE IF APPLICABLE MMYYYY_2"),
    ("ADDITIONAL SPECIALTY", "BOARD CERTIFIED Yes No Name of Certifying Board_3", "INITIAL CERTIFICATION DATE MMYYYY_3",
     "RECERTIFICATION DATES IF APPLICABLE MMYYYY_3", "EXPIRATION DATE IF APPLICABLE MMYYYY_3"),
]):
    entry = f"@list:board_certifications:{n}"
    put(specialty, f"{entry}:specialty")
    put(board, f"{entry}:board")
    put(initial, f"{entry}:start_date")
    put(recert, None)
    put(expires, f"{entry}:end_date")
put(["Board_28", "Exam_28", "Board date", "I am not planning to take Boards"], None)

# ---- Page 3: work history, most recent first
for n, (employer, dates, address) in enumerate([
    ("CURRENT PRACTICE/EMPLOYER NAME", "START DATE/END DATE (MM/YYYY TO MM/YYYY)", ("ADDRESS_5", "CITY_7", "STATE/COUNTRY_7", "POSTAL CODE_7")),
    ("PREVIOUS PRACTICE/EMPLOYER NAME", "START DATE/END DATE MMYYYY TO MMYYYY_2", ("ADDRESS_6", "CITY_8", "STATE/COUNTRY_8", "POSTAL CODE_8")),
    ("PREVIOUS PRACTICE/EMPLOYER NAME_2", "START DATE/END DATE MMYYYY TO MMYYYY_3", ("ADDRESS_7", "CITY_9", "STATE/COUNTRY_9", "POSTAL CODE_9")),
    ("PREVIOUS PRACTICE/EMPLOYER NAME_3", "START DATE/END DATE MMYYYY TO MMYYYY_4", ("ADDRESS_8", "CITY_10", "STATE/COUNTRY_10", "POSTAL CODE_10")),
]):
    entry = f"@list:employment_history:{n}"
    put(employer, f"{entry}:employer")
    put(dates, f"{entry}:#dates")
    for box, part in zip(address, ("street", "city", "state", "zip")):
        put(box, f"{entry}:location#{part}")
put(["REASON FOR DISCONTINUANCE", "REASON FOR DISCONTINUANCE_2", "REASON FOR DISCONTINUANCE_3", "Gap start date_af_date",
     "Gap end date_af_date", "Gap explanation", "Gap start date_2_af_date", "Gap end date_2_af_date", "Gap explanation_2"], None)
