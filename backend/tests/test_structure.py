"""The section mapper: which record entry and which detail each box of a repeating section takes."""
from credentialing.mapping import Mapper, fits_box
from credentialing.llm import LocalProvider
from credentialing.structure import derived_candidates, map_sections, parse_address


def box(name, kind="text", **extra):
    return {"id": name, "page": 0, "field_name": name, "field_type": kind, "bbox": [0, 0, 1, 1], "label": None, **extra}


RECORD = {
    "full_name": "Dr. Ada Example, MD",
    "gender": "Female",
    "contact_information": {"address": "12 Oak St, Dallas, TX 75201", "phone": "(214) 555-0100", "email": "ada@example.org"},
    "education": [
        {"degree": "BS Biology", "institution": "Lakeview College", "location": "Austin, TX", "start_date": "08/2000", "end_date": "05/2004"},
        {"degree": "MD", "institution": "Ridgeline School of Medicine", "location": "Accra, Ghana", "start_date": "08/2004", "end_date": "05/2008"},
    ],
    "postgraduate_training": [
        {"type": "Residency", "specialty": "Internal Medicine", "institution": "North Hospital", "start_date": "2008", "end_date": "2011"},
        {"type": "Fellowship", "specialty": "Cardiology", "institution": "South Hospital", "start_date": "2011", "end_date": "2014"},
    ],
    "licensure": [
        {"type": "State License", "state": "Texas", "license_number": "TX111", "expiration_date": "12/31/2027"},
        {"type": "DEA", "state": "Texas", "license_number": "BA1234567", "expiration_date": "04/30/2026"},
        {"type": "State License", "state": "Oregon", "license_number": "OR222", "expiration_date": "2019"},
    ],
    "employment_history": [
        {"employer": "Clinic One", "location": "Dallas, TX", "start_date": "2018", "end_date": "Present"},
        {"employer": "Clinic Two", "location": "Portland, OR", "start_date": "2014", "end_date": "2018"},
    ],
}


def keys(names, settings, record=RECORD):
    fields = [box(n) if isinstance(n, str) else n for n in names]
    mapped = Mapper(LocalProvider(), settings).map(fields, record)
    return {m["field_name"]: (m["chosen_key"], m["value"], m["band"]) for m in mapped}


def test_address_is_split_into_its_boxes(settings):
    got = keys(["Home Mailing Address", "City", "State", "Zip Code"], settings)
    assert [got[n][1] for n in ("Home Mailing Address", "City", "State", "Zip Code")] == ["12 Oak St", "Dallas", "TX", "75201"]


def test_repeated_label_moves_to_the_next_entry(settings):
    got = keys(["LICENSE NUMBER", "STATE OF REGISTRATION", "LICENSE NUMBER_2", "STATE OF REGISTRATION_2", "LICENSE NUMBER_3"], settings)
    assert got["LICENSE NUMBER"][1] == "TX111" and got["LICENSE NUMBER_2"][1] == "OR222"  # the DEA entry is not a state licence
    assert got["STATE OF REGISTRATION_2"][1] == "Oregon"
    assert got["LICENSE NUMBER_3"][2] == "blank"  # no third licence: nothing is invented


def test_dea_and_named_state_pick_their_own_entries(settings):
    got = keys(["DEA Number", "Expiration Date", "Oregon Medical License No"], settings)
    assert got["DEA Number"][1] == "BA1234567" and got["Expiration Date"][1] == "04/30/2026"
    assert got["Oregon Medical License No"][1] == "OR222"


def test_medical_school_heading_picks_the_medical_degree(settings):
    got = keys(["PROFESSIONAL DEGREE MEDICAL DENTAL ETC Issuing Institution", "DEGREE", "ATTENDANCE DATES (MM/YYYY TO MM/YYYY)", "CITY", "STATE/COUNTRY"], settings)
    assert got["PROFESSIONAL DEGREE MEDICAL DENTAL ETC Issuing Institution"][1] == "Ridgeline School of Medicine"
    assert got["DEGREE"][1] == "MD" and got["ATTENDANCE DATES (MM/YYYY TO MM/YYYY)"][1] == "08/2004 to 05/2008"
    assert (got["CITY"][1], got["STATE/COUNTRY"][1]) == ("Accra", "Ghana")


def test_numbered_title_decides_the_kind_of_training(settings):
    title = {"block": "11. FELLOWSHIPS (Attach Additional Sheet if Necessary)"}
    got = keys([box("11 - Institution1", **title), box("11 - From mmyyyy1", **title), box("11 - To mmyyyy1", **title)], settings)
    assert [got[n][1] for n in ("11 - Institution1", "11 - From mmyyyy1", "11 - To mmyyyy1")] == ["South Hospital", "2011", "2014"]


def test_previous_employer_is_the_next_entry_and_unknown_details_stay_blank(settings):
    got = keys(["CURRENT PRACTICE/EMPLOYER NAME", "PREVIOUS PRACTICE/EMPLOYER NAME", "REASON FOR DISCONTINUANCE"], settings)
    assert got["CURRENT PRACTICE/EMPLOYER NAME"][1] == "Clinic One" and got["PREVIOUS PRACTICE/EMPLOYER NAME"][1] == "Clinic Two"
    assert got["REASON FOR DISCONTINUANCE"][2] == "blank"


def test_boxes_about_someone_else_are_left_alone(settings):
    got = keys(["Covering Colleague Name", "STATE & LICENSE NO"], settings)
    assert got["STATE & LICENSE NO"][0] is None


def test_training_kind_and_gender_boxes_are_ticked_from_the_record(settings):
    got = keys([box("Internship", "checkbox"), box("Residency", "checkbox"), box("Fellowship", "checkbox"), "Institution Name",
                box("Male", "checkbox"), box("Female", "checkbox")], settings)
    assert got["Residency"][1] == "Yes" and got["Internship"][1] is None and got["Fellowship"][1] is None
    assert got["Female"][1] == "Yes" and got["Male"][1] is None


def test_address_parsing_refuses_unclear_shapes():
    assert parse_address("12 Oak St, Dallas, TX 75201") == {"street": "12 Oak St", "city": "Dallas", "state": "TX", "zip": "75201"}
    assert parse_address("Department of Surgery, Mayo Clinic") == {}
    assert parse_address("Accra, Ghana", place_only=True) == {"city": "Accra", "state": "Ghana"}
    assert "contact_information.address#zip" in derived_candidates({"contact_information.address": "12 Oak St, Dallas, TX 75201"})


def test_value_must_fit_the_kind_of_box():
    assert not fits_box("Expiration Date", "Dr. Ada Example") and fits_box("Expiration Date", "04/30/2026")
    assert not fits_box("Email", "(214) 555-0100") and not fits_box("Visa Number", "Single")
    assert fits_box("Home Mailing Address", "12 Oak St")  # "Home Mailing" must not read as "e-mail"


def test_digits_read_from_an_image_wait_for_a_person(settings):
    got = keys(["Social Security Number", "Citizenship"], settings, {**RECORD, "ssn": "900-12-3456", "citizenship": "United States", "_from_image": True})
    assert got["Social Security Number"][2] == "needs_review" and got["Citizenship"][2] == "auto_fill"


def test_sections_report_no_decision_outside_repeating_sections():
    decisions, zones = map_sections([box("Favourite Colour")], {}, lambda d: False)
    assert decisions == {} and zones == {}
