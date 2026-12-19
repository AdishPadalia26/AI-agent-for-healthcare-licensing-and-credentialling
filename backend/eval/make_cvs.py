"""Build synthetic credentialing personas: answer-key JSON plus CV PDFs.

Writes into samples/personas/ at the repo root. Every person, institution,
phone number, address and identifier is invented. SSNs are in the 900-xx-xxxx
range, phones use 555 exchanges, emails use example.org, and NPIs pass the
CMS Luhn check with the 80840 prefix.

Run with:  backend/.venv/Scripts/python.exe backend/eval/make_cvs.py
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

import fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "samples" / "personas"
BACKEND = ROOT / "backend"
FONT_DIR = Path("C:/Windows/Fonts")
PAGE_W, PAGE_H = fitz.paper_size("letter")
BLACK = (0.0, 0.0, 0.0)
GREY = (0.35, 0.35, 0.35)
NAVY = (0.10, 0.22, 0.42)
PAPER_GREY = (0.93, 0.93, 0.92)
DPI_SCAN = 150
RNG_SEED = 20261111


# --------------------------------------------------------------------------
# Identifiers and record shape
# --------------------------------------------------------------------------

def _npi_ok(number: str) -> bool:
    """Same check as credentialing.validators.is_npi (Luhn over 80840 + number)."""
    total = 0
    for index, char in enumerate(reversed("80840" + number)):
        value = int(char)
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def make_npi(base9: str) -> str:
    assert len(base9) == 9 and base9.isdigit(), base9
    for check in "0123456789":
        if _npi_ok(base9 + check):
            return base9 + check
    raise ValueError(base9)


def base_record() -> dict:
    """Every top-level key the pipeline expects, in sample order, plus persona extras."""
    return {
        "full_name": None,
        "date_of_birth": None,
        "place_of_birth": None,
        "citizenship": None,
        "gender": None,
        "race": None,
        "ethnicity": None,
        "ssn": None,
        "marital_status": None,
        "npi": None,
        "ecfmg_certification_number": None,
        "ecfmg_issue_date": None,
        "contact_information": {"address": None, "phone": None, "email": None},
        "other_names": [],
        "address_history": [],
        "education": [],
        "postgraduate_training": [],
        "licensure": [],
        "board_certifications": [],
        "employment_history": [],
        "hospital_privileges": [],
        "languages_spoken": [],
        "clinical_interests": [],
        "peer_review_notes": [],
        "peer_references": [],
        "publications": [],
        "professional_liability_insurance": None,
        "previous_insurance": [],
        "professional_concerns": None,
        "has_malpractice_history": False,
        "has_license_disciplinary_action": False,
        "has_criminal_history": False,
        "has_military_service": False,
    }


def rec(**overrides) -> dict:
    record = base_record()
    record.update(overrides)
    return record


# --------------------------------------------------------------------------
# Persona facts (the answer keys)
# --------------------------------------------------------------------------

def persona_p1() -> dict:
    return rec(
        full_name="Caroline M. Brantley, MD",
        date_of_birth="06/14/1981",
        place_of_birth="Tulsa, OK",
        citizenship="United States",
        gender="Female",
        race="White",
        ethnicity="Not Hispanic or Latino",
        ssn="900-41-2207",
        marital_status="Married",
        npi=make_npi("105483726"),
        contact_information={
            "address": "418 Juniper Lane, Austin, TX 78704",
            "phone": "(512) 555-0148",
            "email": "caroline.brantley@example.org",
        },
        address_history=[
            {"address": "418 Juniper Lane, Austin, TX 78704", "start_date": "11/2016", "end_date": "Present"},
            {"address": "2207 Cedar Ridge Road, Tulsa, OK 74103", "start_date": "07/2009", "end_date": "10/2016"},
        ],
        education=[
            {"degree": "BS Chemistry", "institution": "Westbrook College", "location": "Tulsa, OK",
             "start_date": "08/2003", "end_date": "05/2007", "graduation_year": "2007"},
            {"degree": "MD", "institution": "Lakeshore University School of Medicine", "location": "Houston, TX",
             "start_date": "08/2007", "end_date": "05/2011", "graduation_year": "2011"},
        ],
        postgraduate_training=[
            {"type": "Residency", "specialty": "Internal Medicine",
             "institution": "Saint Alder Regional Medical Center", "start_date": "07/2011", "end_date": "06/2014"},
        ],
        licensure=[
            {"type": "State License", "state": "Texas", "license_number": "TX4418907",
             "status": "Active", "expiration_date": "08/31/2027"},
            {"type": "DEA", "state": "Texas", "license_number": "BB5247813",
             "status": "Active", "expiration_date": "03/31/2028"},
        ],
        board_certifications=[
            {"board": "American Board of Internal Medicine", "specialty": "Internal Medicine",
             "status": "Certified", "start_date": "06/2015", "end_date": "12/2035"},
        ],
        employment_history=[
            {"position": "Staff Internist", "employer": "Pine Hollow Medical Group",
             "location": "Austin, TX", "start_date": "11/2016", "end_date": "Present"},
            {"position": "Hospitalist", "employer": "Cedar Ridge Hospital",
             "location": "Tulsa, OK", "start_date": "07/2014", "end_date": "10/2016"},
        ],
        hospital_privileges=[
            {"hospital": "Saint Alder Regional Medical Center", "status": "Active",
             "start_date": "11/2016", "end_date": None},
            {"hospital": "Cedar Ridge Hospital", "status": "Expired",
             "start_date": "07/2014", "end_date": "10/2016"},
        ],
        languages_spoken=["English", "Spanish"],
        clinical_interests=[
            "Chronic disease management", "Preventive adult medicine", "Care coordination",
            "Diabetes and hypertension",
        ],
        peer_review_notes=[
            "Thorough documentation and timely discharge summaries",
            "Consistently strong patient communication",
        ],
        peer_references=[
            {"name": "Dr. Sarah Lindgren", "position": "Medical Director",
             "institution": "Pine Hollow Medical Group", "phone": "(512) 555-0190",
             "email": "slindgren@example.org"},
            {"name": "Dr. Robert Quan", "position": "Chief of Hospital Medicine",
             "institution": "Cedar Ridge Hospital", "phone": "(918) 555-0163",
             "email": "rquan@example.org"},
        ],
        professional_liability_insurance={
            "carrier": "Harbor Medical Mutual Insurance Company",
            "policy_number": "PL4418-07",
            "coverage_amount": "$1M/$3M",
            "effective_start_date": "01/01/2026",
            "effective_end_date": "12/31/2026",
        },
        professional_concerns=None,
    )


def persona_p2() -> dict:
    return rec(
        full_name="Vikram Anand Deshpande, MD",
        date_of_birth="03/22/1976",
        place_of_birth="Pune, India",
        citizenship="United States",
        gender="Male",
        race="Asian",
        ethnicity="Asian Indian",
        ssn=None,  # deliberately not printed on the CV: must stay blank
        marital_status="Married",
        npi=make_npi("208871934"),
        ecfmg_certification_number="4120387",
        ecfmg_issue_date="07/14/2002",
        contact_information={
            "address": "62 Willow Creek Drive, Columbus, OH 43215",
            "phone": "(614) 555-0173",
            "email": "vikram.deshpande@example.org",
        },
        address_history=[
            {"address": "62 Willow Creek Drive, Columbus, OH 43215", "start_date": "09/2012", "end_date": "Present"},
            {"address": "1408 Hilltop Court, Chicago, IL 60614", "start_date": "07/2003", "end_date": "08/2012"},
        ],
        education=[
            {"degree": "BSc Zoology", "institution": "St. Aloysius Hill College", "location": "Pune, India",
             "start_date": "06/1990", "end_date": "05/1993", "graduation_year": "1993"},
            {"degree": "MBBS", "institution": "Coastal Institute of Medical Sciences", "location": "Mangaluru, India",
             "start_date": "06/1993", "end_date": "05/1999", "graduation_year": "1999"},
        ],
        postgraduate_training=[
            {"type": "Internship", "specialty": "Rotating Internship",
             "institution": "Coastal Institute Teaching Hospital", "start_date": "06/1999", "end_date": "05/2000"},
            {"type": "Residency", "specialty": "Neurology",
             "institution": "Lakeshore Medical Center", "start_date": "07/2003", "end_date": "06/2007"},
            {"type": "Fellowship", "specialty": "Epilepsy and Clinical Neurophysiology",
             "institution": "Northern Plains Epilepsy Center", "start_date": "07/2007", "end_date": "06/2008"},
        ],
        licensure=[
            {"type": "State License", "state": "Ohio", "license_number": "3701288",
             "status": "Active", "expiration_date": "10/31/2027"},
            {"type": "State License", "state": "Illinois", "license_number": "036118432",
             "status": "Inactive", "expiration_date": "06/30/2025"},
            {"type": "State License", "state": "Minnesota", "license_number": "MD-45671",
             "status": "Active", "expiration_date": "12/31/2027"},
            {"type": "DEA", "state": "Ohio", "license_number": "BD2748193",
             "status": "Active", "expiration_date": "09/30/2027"},
        ],
        board_certifications=[
            {"board": "American Board of Psychiatry and Neurology", "specialty": "Neurology",
             "status": "Certified", "start_date": "10/2009", "end_date": "12/2029"},
            {"board": "American Board of Psychiatry and Neurology", "specialty": "Clinical Neurophysiology",
             "status": "Certified", "start_date": "10/2010", "end_date": "12/2030"},
        ],
        employment_history=[
            {"position": "Medical Officer, Neurology Unit", "employer": "Coastal Institute Teaching Hospital",
             "location": "Mangaluru, India", "start_date": "06/2000", "end_date": "06/2002"},
            {"position": "Research Associate, Neuroscience Research Laboratory", "employer": "Lakeshore Medical Center",
             "location": "Chicago, IL", "start_date": "07/2002", "end_date": "06/2003"},
            {"position": "Assistant Professor of Neurology", "employer": "Great Lakes Health Sciences University",
             "location": "Chicago, IL", "start_date": "07/2008", "end_date": "06/2012"},
            {"position": "Associate Neurologist", "employer": "Riverbend Neurology Associates",
             "location": "Columbus, OH", "start_date": "07/2012", "end_date": "06/2019"},
            {"position": "Attending Neurologist and Epilepsy Program Director",
             "employer": "Summit Neurosciences Institute", "location": "Columbus, OH",
             "start_date": "07/2019", "end_date": "Present"},
        ],
        hospital_privileges=[
            {"hospital": "Summit Neurosciences Hospital", "status": "Active",
             "start_date": "07/2019", "end_date": None},
            {"hospital": "Riverbend Community Hospital", "status": "Active",
             "start_date": "07/2012", "end_date": None},
            {"hospital": "Great Lakes Health Sciences Hospital", "status": "Expired",
             "start_date": "07/2008", "end_date": "06/2012"},
            {"hospital": "Lakeshore Medical Center", "status": "Expired",
             "start_date": "07/2003", "end_date": "06/2008"},
        ],
        languages_spoken=["English", "Hindi", "Marathi", "Kannada"],
        clinical_interests=[
            "Epilepsy and seizure disorders", "EEG interpretation", "Migraine and headache",
            "Neuropathy", "Stroke prevention",
        ],
        peer_review_notes=[
            "Exceptional EEG interpretation and clear teaching at the bedside",
            "Reliable on-call coverage and careful inpatient consultations",
        ],
        peer_references=[
            {"name": "Dr. Ruth Feldman", "position": "Chief of Neurology",
             "institution": "Summit Neurosciences Institute", "phone": "(614) 555-0199",
             "email": "rfeldman@example.org"},
            {"name": "Dr. Samuel Achebe", "position": "Program Director, Neurology Residency",
             "institution": "Lakeshore Medical Center", "phone": "(312) 555-0144",
             "email": "sachebe@example.org"},
        ],
        publications=[
            "Deshpande VA, Whitaker JL, Ng KM. Predictors of seizure freedom after temporal lobectomy in a community cohort. Midwest Journal of Clinical Neurology. 2012;19(4):311-318.",
            "Deshpande VA, Feld RT. Interictal EEG reactivity as a marker of treatment response in focal epilepsy. Midwest Journal of Clinical Neurology. 2014;21(2):97-105.",
            "Deshpande VA, Okafor P, Lindqvist M. Status epilepticus outcomes in a regional referral hospital: a retrospective review. Neurocritical Care Letters. 2016;8(1):22-30.",
            "Deshpande VA. Recognition of nonconvulsive seizures in the acute stroke population. Journal of Example Neurology. 2018;12(3):145-151.",
            "Deshpande VA, Brandt CE, Ruiz-Alvarez S. Cognitive outcomes in relapsing multiple sclerosis: a clinic-based cohort. Midwest Journal of Clinical Neurology. 2019;26(4):401-409.",
            "Whitaker JL, Deshpande VA. Gabapentinoid prescribing patterns for painful peripheral neuropathy. Neurology Practice Review. 2020;5(2):88-94.",
            "Deshpande VA, Ng KM. Telehealth epilepsy follow-up during a regional outage: feasibility and patient satisfaction. Telemedicine Quarterly. 2021;9(1):14-20.",
            "Lindqvist M, Deshpande VA. Migraine preventive therapy adherence in a community neurology clinic. Journal of Example Neurology. 2022;16(3):210-217.",
            "Deshpande VA, Feld RT, Brandt CE. Ambulatory EEG yield in first-time seizure evaluations. Midwest Journal of Clinical Neurology. 2023;30(2):133-140.",
            "Deshpande VA. Editorial: Teaching EEG interpretation to neurology residents. Neurology Education Forum. 2024;3(1):5-7.",
        ],
        professional_liability_insurance={
            "carrier": "Midwest Physicians Reciprocal Exchange",
            "policy_number": "MPRE-662184",
            "coverage_amount": "$1M/$3M",
            "effective_start_date": "01/01/2026",
            "effective_end_date": "12/31/2026",
        },
        professional_concerns="One malpractice claim (2019) closed in favor of the physician with no payment made.",
        has_malpractice_history=True,
    )


def persona_p3() -> dict:
    return rec(
        full_name="Nadia K. Brennan, MD",
        date_of_birth="04/02/1995",
        place_of_birth="Phoenix, AZ",
        citizenship="United States",
        gender="Female",
        race="Asian",
        ethnicity="Not Hispanic or Latino",
        ssn="900-27-6613",
        marital_status="Single",
        npi=make_npi("316204859"),
        contact_information={
            "address": "902 Harlow Street, Denver, CO 80205",
            "phone": "(303) 555-0129",
            "email": "nadia.brennan@example.org",
        },
        address_history=[
            {"address": "902 Harlow Street, Denver, CO 80205", "start_date": "07/2023", "end_date": "Present"},
            {"address": "3320 Quebec Court, Aurora, CO 80045", "start_date": "08/2019", "end_date": "06/2023"},
            {"address": "1148 Canyon Crest Drive, Phoenix, AZ 85016", "start_date": "08/2011", "end_date": "07/2019"},
        ],
        education=[
            {"degree": "BS Neuroscience", "institution": "Ashgrove State University", "location": "Boulder, CO",
             "start_date": "08/2015", "end_date": "05/2019", "graduation_year": "2019"},
            {"degree": "MD", "institution": "Front Range University School of Medicine", "location": "Aurora, CO",
             "start_date": "08/2019", "end_date": "05/2023", "graduation_year": "2023"},
        ],
        postgraduate_training=[
            {"type": "Residency", "specialty": "Internal Medicine",
             "institution": "Pinecrest Regional Medical Center", "start_date": "07/2023", "end_date": "06/2026"},
        ],
        licensure=[
            {"type": "State License", "state": "Colorado", "license_number": "CO1094837",
             "status": "Active", "expiration_date": "06/30/2028"},
        ],
        employment_history=[
            {"position": "Staff Physician, Hospital Medicine", "employer": "Sunridge Medical Associates",
             "location": "Denver, CO", "start_date": "07/2026", "end_date": "Present"},
        ],
        languages_spoken=["English", "Tagalog"],
        clinical_interests=["Hospital medicine", "Care transitions", "Medical education"],
    )


def persona_p4() -> dict:
    return rec(
        full_name="Julia Marisol Reyes-Whitmore, DNP, APRN",
        other_names=["Julia Marisol Lang"],
        date_of_birth="11/19/1984",
        place_of_birth="Albuquerque, NM",
        citizenship="United States",
        gender="Female",
        race="White",
        ethnicity="Hispanic or Latina",
        ssn="900-63-1184",
        marital_status="Married",
        npi=make_npi("419736052"),
        contact_information={
            "address": "77 Sycamore Court, Boise, ID 83702",
            "phone": "(208) 555-0166",
            "email": "julia.reyes@example.org",
        },
        address_history=[
            {"address": "77 Sycamore Court, Boise, ID 83702", "start_date": "01/2021", "end_date": "Present"},
            {"address": "1510 Mesa Vista Drive, Albuquerque, NM 87108", "start_date": "06/2009", "end_date": "12/2019"},
        ],
        education=[
            {"degree": "BSN", "institution": "Crestline State University", "location": "Albuquerque, NM",
             "start_date": "08/2002", "end_date": "05/2006", "graduation_year": "2006"},
            {"degree": "MSN, Family Nurse Practitioner", "institution": "Desert Ridge University",
             "location": "Las Cruces, NM", "start_date": "08/2008", "end_date": "05/2010", "graduation_year": "2010"},
            {"degree": "DNP", "institution": "Northwest Health Sciences University", "location": "Boise, ID",
             "start_date": "08/2014", "end_date": "05/2017", "graduation_year": "2017"},
        ],
        postgraduate_training=[],
        licensure=[
            {"type": "State License", "state": "Idaho", "license_number": "RN-204883",
             "status": "Active", "expiration_date": "06/30/2027"},
            {"type": "State License", "state": "Idaho", "license_number": "APRN-03316",
             "status": "Active", "expiration_date": "06/30/2027"},
            {"type": "State License", "state": "New Mexico", "license_number": "NM-RN-557190",
             "status": "Inactive", "expiration_date": "03/31/2021"},
            {"type": "DEA", "state": "Idaho", "license_number": "BM1974620",
             "status": "Active", "expiration_date": "02/28/2028"},
        ],
        board_certifications=[
            {"board": "American Nurses Credentialing Center", "specialty": "Family Nurse Practitioner (FNP-BC)",
             "status": "Certified", "start_date": "11/2010", "end_date": "10/2028"},
        ],
        employment_history=[
            {"position": "Registered Nurse, Medical-Surgical Unit", "employer": "Cibola General Hospital",
             "location": "Grants, NM", "start_date": "06/2006", "end_date": "12/2010"},
            {"position": "Family Nurse Practitioner", "employer": "Sandia Family Care Clinic",
             "location": "Albuquerque, NM", "start_date": "01/2011", "end_date": "12/2018"},
            {"position": "Family Nurse Practitioner", "employer": "Treasure Valley Primary Care",
             "location": "Boise, ID", "start_date": "01/2021", "end_date": "Present"},
        ],
        hospital_privileges=[
            {"hospital": "Treasure Valley Medical Center", "status": "Active",
             "start_date": "04/2021", "end_date": None},
            {"hospital": "Sandia Mountain Regional Hospital", "status": "Expired",
             "start_date": "01/2011", "end_date": "12/2018"},
        ],
        languages_spoken=["English", "Spanish"],
        clinical_interests=[
            "Women's health", "Chronic disease management", "Preventive care", "Adolescent medicine",
        ],
        peer_review_notes=[
            "Careful, patient-centered visits with clear follow-up plans",
            "Reliable collaboration with physicians on complex cases",
        ],
        peer_references=[
            {"name": "Dr. Helen Ostrowski", "position": "Medical Director",
             "institution": "Treasure Valley Primary Care", "phone": "(208) 555-0177",
             "email": "hostrowski@example.org"},
            {"name": "Dr. Frank Delgado", "position": "Supervising Physician",
             "institution": "Sandia Family Care Clinic", "phone": "(505) 555-0121",
             "email": "fdelgado@example.org"},
        ],
        professional_liability_insurance={
            "carrier": "NursePro Liability Trust",
            "policy_number": "NPL-774210",
            "coverage_amount": "$1M/$3M",
            "effective_start_date": "01/01/2026",
            "effective_end_date": "12/31/2026",
        },
    )


def persona_p5() -> dict:
    return rec(
        full_name="Thomas Edward Galloway, MD, FACS",
        date_of_birth="02/17/1966",
        place_of_birth="Akron, OH",
        citizenship="United States",
        gender="Male",
        race="White",
        ethnicity="Not Hispanic or Latino",
        ssn="900-88-3042",
        marital_status="Married",
        npi=make_npi("522918647"),
        contact_information={
            "address": "5520 Harbor Point Road, Mobile, AL 36608",
            "phone": "(251) 555-0192",
            "email": "tgalloway@example.org",
        },
        address_history=[
            {"address": "5520 Harbor Point Road, Mobile, AL 36608", "start_date": "01/2008", "end_date": "Present"},
            {"address": "903 Brookhaven Court, Pittsburgh, PA 15213", "start_date": "07/2004", "end_date": "12/2007"},
            {"address": "2215 Elm Hollow Way, Akron, OH 44313", "start_date": "08/1995", "end_date": "06/2004"},
        ],
        education=[
            {"degree": "BS Biology", "institution": "Ridgefield University", "location": "Akron, OH",
             "start_date": "08/1984", "end_date": "05/1988", "graduation_year": "1988"},
            {"degree": "MD", "institution": "Northern Ohio School of Medicine", "location": "Cleveland, OH",
             "start_date": "08/1988", "end_date": "05/1992", "graduation_year": "1992"},
        ],
        postgraduate_training=[
            {"type": "Internship", "specialty": "General Surgery",
             "institution": "Summit General Hospital", "start_date": "07/1992", "end_date": "06/1993"},
            {"type": "Residency", "specialty": "General Surgery",
             "institution": "Cleveland Metropolitan Medical Center", "start_date": "07/1993", "end_date": "06/1998"},
            {"type": "Fellowship", "specialty": "Vascular Surgery",
             "institution": "Allegheny Riverside Hospital", "start_date": "07/1998", "end_date": "06/2000"},
        ],
        licensure=[
            {"type": "State License", "state": "Alabama", "license_number": "AL-MD-04821",
             "status": "Active", "expiration_date": "12/31/2027"},
            {"type": "State License", "state": "Pennsylvania", "license_number": "PA-MD-072195",
             "status": "Inactive", "expiration_date": "09/30/2018"},
            {"type": "DEA", "state": "Alabama", "license_number": "BG4402917",
             "status": "Active", "expiration_date": "11/30/2027"},
        ],
        board_certifications=[
            {"board": "American Board of Surgery", "specialty": "General Surgery",
             "status": "Certified", "start_date": "10/1998", "end_date": "12/2028"},
            {"board": "American Board of Surgery", "specialty": "Vascular Surgery",
             "status": "Certified", "start_date": "06/2001", "end_date": "12/2031"},
        ],
        employment_history=[
            {"position": "Captain, Medical Corps", "employer": "U.S. Army Reserve",
             "location": "Pittsburgh, PA", "start_date": "07/2000", "end_date": "06/2004"},
            {"position": "Attending Vascular Surgeon", "employer": "Allegheny Riverside Hospital",
             "location": "Pittsburgh, PA", "start_date": "07/2000", "end_date": "12/2007"},
            {"position": "Attending Vascular Surgeon", "employer": "Eastbay Surgical Associates",
             "location": "Mobile, AL", "start_date": "01/2008", "end_date": "Present"},
        ],
        hospital_privileges=[
            {"hospital": "Gulf Coast Regional Medical Center", "status": "Active",
             "start_date": "01/2008", "end_date": None},
            {"hospital": "Eastbay Surgical Hospital", "status": "Active",
             "start_date": "01/2008", "end_date": None},
            {"hospital": "Summit Trauma Hospital", "status": "Active",
             "start_date": "03/2012", "end_date": None},
            {"hospital": "Mobile Bay Ambulatory Surgery Center", "status": "Active",
             "start_date": "05/2013", "end_date": None},
            {"hospital": "Allegheny Riverside Hospital", "status": "Expired",
             "start_date": "07/2000", "end_date": "12/2007"},
            {"hospital": "Summit General Hospital", "status": "Expired",
             "start_date": "07/1992", "end_date": "06/1993"},
        ],
        languages_spoken=["English", "Spanish"],
        clinical_interests=[
            "Endovascular aortic repair", "Carotid disease", "Peripheral arterial disease",
            "Trauma and emergency surgery",
        ],
        peer_review_notes=[
            "Excellent operative judgment and outcomes in complex vascular cases",
            "Calm leadership in the operating room and mentorship of residents",
        ],
        peer_references=[
            {"name": "Dr. Lydia Armstead", "position": "Chief of Surgery",
             "institution": "Gulf Coast Regional Medical Center", "phone": "(251) 555-0135",
             "email": "larmstead@example.org"},
            {"name": "Dr. Oscar Feng", "position": "Chief of Vascular Surgery",
             "institution": "Allegheny Riverside Hospital", "phone": "(412) 555-0148",
             "email": "ofeng@example.org"},
        ],
        professional_liability_insurance={
            "carrier": "Gulf Shore Physicians Mutual Insurance Company",
            "policy_number": "GS-PL-550218",
            "coverage_amount": "$3M/$5M",
            "effective_start_date": "01/01/2026",
            "effective_end_date": "12/31/2026",
        },
        previous_insurance=[
            {"carrier": "Keystone Medical Protective Company", "policy_number": "KMP-100274",
             "coverage_amount": "$1M/$3M", "effective_start_date": "07/2000", "effective_end_date": "12/2007"},
            {"carrier": "Atlantic Surgical Underwriters", "policy_number": "ASU-220815",
             "coverage_amount": "$2M/$4M", "effective_start_date": "01/2008", "effective_end_date": "12/2014"},
            {"carrier": "Mid-South Physicians Indemnity", "policy_number": "MSP-338641",
             "coverage_amount": "$2M/$4M", "effective_start_date": "01/2015", "effective_end_date": "12/2025"},
        ],
        professional_concerns="Two malpractice claims (2009 and 2016) closed without payment.",
        has_malpractice_history=True,
        has_military_service=True,
    )


def persona_d1() -> dict:
    return rec(
        full_name="Lena Marie Haugen, DDS",
        date_of_birth="08/30/1979",
        place_of_birth="Duluth, MN",
        citizenship="United States",
        gender="Female",
        race="White",
        ethnicity="Not Hispanic or Latino",
        ssn=None,  # deliberately not printed on the CV: must stay blank
        marital_status="Single",
        npi=make_npi("634051278"),
        contact_information={
            "address": "1190 Linden Crest Way, Madison, WI 53703",
            "phone": "(608) 555-0154",
            "email": "lena.haugen@example.org",
        },
        address_history=[
            {"address": "1190 Linden Crest Way, Madison, WI 53703", "start_date": "01/2015", "end_date": "Present"},
            {"address": "418 Pine Ridge Road, Madison, WI 53711", "start_date": "08/2007", "end_date": "12/2014"},
            {"address": "2640 Lakeshore Avenue, Duluth, MN 55802", "start_date": "08/1998", "end_date": "07/2007"},
        ],
        education=[
            {"degree": "BS Biology", "institution": "Arrowhead State University", "location": "Duluth, MN",
             "start_date": "08/1998", "end_date": "05/2002", "graduation_year": "2002"},
            {"degree": "DDS", "institution": "Great Plains School of Dentistry", "location": "Lincoln, NE",
             "start_date": "08/2003", "end_date": "05/2007", "graduation_year": "2007"},
        ],
        postgraduate_training=[
            {"type": "Residency", "specialty": "General Practice",
             "institution": "Veterans Dental Center", "start_date": "07/2007", "end_date": "06/2008"},
        ],
        licensure=[
            {"type": "State License", "state": "Wisconsin", "license_number": "DT-20114",
             "status": "Active", "expiration_date": "12/31/2027"},
            {"type": "State License", "state": "Minnesota", "license_number": "DT-40781",
             "status": "Inactive", "expiration_date": "06/30/2023"},
            {"type": "DEA", "state": "Wisconsin", "license_number": "BD3341772",
             "status": "Active", "expiration_date": "04/30/2027"},
        ],
        board_certifications=[
            {"board": "American Board of General Dentistry", "specialty": "General Dentistry",
             "status": "Certified", "start_date": "06/2014", "end_date": "12/2029"},
        ],
        employment_history=[
            {"position": "Associate Dentist", "employer": "Westmorland Family Dental",
             "location": "Madison, WI", "start_date": "09/2008", "end_date": "12/2014"},
            {"position": "Owner and Clinical Director", "employer": "Linden Crest Dental Studio",
             "location": "Madison, WI", "start_date": "01/2015", "end_date": "Present"},
            {"position": "Volunteer Dentist", "employer": "Community Smile Clinic",
             "location": "Madison, WI", "start_date": "03/2010", "end_date": "06/2013"},
        ],
        hospital_privileges=[
            {"hospital": "St. Brenner Medical Center Dental Department", "status": "Active",
             "start_date": "04/2015", "end_date": None},
        ],
        languages_spoken=["English", "French"],
        clinical_interests=["Preventive dentistry", "Restorative and implant dentistry", "Pediatric dental care"],
        peer_review_notes=["Precise restorative work and clear patient explanations"],
        peer_references=[
            {"name": "Dr. Marcus Dahl", "position": "Dental Director",
             "institution": "Community Smile Clinic", "phone": "(608) 555-0182",
             "email": "mdahl@example.org"},
            {"name": "Dr. Ingrid Solberg", "position": "Program Director, General Practice Residency",
             "institution": "Veterans Dental Center", "phone": "(608) 555-0111",
             "email": "isolberg@example.org"},
        ],
        professional_liability_insurance={
            "carrier": "Prairie Dental Professional Liability Co.",
            "policy_number": "DPL-88213",
            "coverage_amount": "$1M/$3M",
            "effective_start_date": "01/01/2026",
            "effective_end_date": "12/31/2026",
        },
    )


def persona_d2() -> dict:
    return rec(
        full_name="Naomi Keziah Abrams, MD",
        date_of_birth="04/09/1973",
        place_of_birth="Baltimore, MD",
        citizenship="United States",
        gender="Female",
        race="White",
        ethnicity="Not Hispanic or Latino",
        ssn="900-55-7741",
        marital_status="Married",
        npi=make_npi("741862093"),
        contact_information={
            "address": "3016 Ashgrove Terrace, Richmond, VA 23221",
            "phone": "(804) 555-0139",
            "email": "naomi.abrams@example.org",
        },
        address_history=[
            {"address": "3016 Ashgrove Terrace, Richmond, VA 23221", "start_date": "01/2011", "end_date": "Present"},
            {"address": "2104 Pinecrest Drive, Richmond, VA 23225", "start_date": "07/2000", "end_date": "12/2010"},
        ],
        education=[
            {"degree": "BA Psychology", "institution": "Harbor Crest College", "location": "Baltimore, MD",
             "start_date": "08/1991", "end_date": "05/1995", "graduation_year": "1995"},
            {"degree": "MD", "institution": "Piedmont University School of Medicine", "location": "Richmond, VA",
             "start_date": "08/1995", "end_date": "05/1999", "graduation_year": "1999"},
        ],
        postgraduate_training=[
            {"type": "Internship", "specialty": "Internal Medicine",
             "institution": "Riverside Community Hospital", "start_date": "07/1999", "end_date": "06/2000"},
            {"type": "Residency", "specialty": "Psychiatry",
             "institution": "Old Dominion Behavioral Health Center", "start_date": "07/2000", "end_date": "06/2004"},
            {"type": "Fellowship", "specialty": "Child and Adolescent Psychiatry",
             "institution": "Northlake Child Study Institute", "start_date": "07/2004", "end_date": "06/2006"},
        ],
        licensure=[
            {"type": "State License", "state": "Virginia", "license_number": "0101237841",
             "status": "Active", "expiration_date": "06/30/2027"},
            {"type": "State License", "state": "Maryland", "license_number": "D-44812",
             "status": "Inactive", "expiration_date": "06/30/2024"},
            {"type": "DEA", "state": "Virginia", "license_number": "BA4418293",
             "status": "Active", "expiration_date": "08/31/2027"},
        ],
        board_certifications=[
            {"board": "American Board of Psychiatry and Neurology", "specialty": "Psychiatry",
             "status": "Certified", "start_date": "10/2004", "end_date": "12/2034"},
            {"board": "American Board of Psychiatry and Neurology", "specialty": "Child and Adolescent Psychiatry",
             "status": "Certified", "start_date": "10/2006", "end_date": "12/2036"},
        ],
        employment_history=[
            {"position": "Staff Psychiatrist", "employer": "Cedar Pines Behavioral Health",
             "location": "Richmond, VA", "start_date": "07/2006", "end_date": "06/2010"},
            {"position": "Medical Director, Outpatient Psychiatry", "employer": "Riverbend Mental Health Clinic",
             "location": "Richmond, VA", "start_date": "07/2010", "end_date": "12/2016"},
            {"position": "Assistant Professor of Psychiatry", "employer": "Piedmont University School of Medicine",
             "location": "Richmond, VA", "start_date": "01/2011", "end_date": "Present"},
            {"position": "Attending Psychiatrist", "employer": "Old Dominion Behavioral Health Center",
             "location": "Richmond, VA", "start_date": "01/2017", "end_date": "Present"},
        ],
        hospital_privileges=[
            {"hospital": "Old Dominion Behavioral Health Center", "status": "Active",
             "start_date": "07/2006", "end_date": None},
            {"hospital": "Riverside Community Hospital", "status": "Active",
             "start_date": "03/2008", "end_date": None},
            {"hospital": "Northlake Medical Center", "status": "Expired",
             "start_date": "05/2010", "end_date": "12/2016"},
        ],
        languages_spoken=["English", "German"],
        clinical_interests=["Adolescent depression", "Mood disorders", "Consultation-liaison psychiatry"],
        peer_review_notes=["Thoughtful family meetings and careful medication management"],
        peer_references=[
            {"name": "Dr. Paul Gerstein", "position": "Chief Medical Officer",
             "institution": "Old Dominion Behavioral Health Center", "phone": "(804) 555-0161",
             "email": "pgerstein@example.org"},
        ],
        professional_liability_insurance={
            "carrier": "Commonwealth Physicians Mutual Insurance Co.",
            "policy_number": "CPM-662190",
            "coverage_amount": "$1M/$3M",
            "effective_start_date": "01/01/2026",
            "effective_end_date": "12/31/2026",
        },
    )


# --------------------------------------------------------------------------
# Typed-layout engine
# --------------------------------------------------------------------------

class Flow:
    """Writes wrapped text top-to-bottom across one or more columns, adding pages as needed."""

    def __init__(self, doc, columns, *, size=9.5, regular="helv", bold="hebo", head="hebo",
                 head_size=10.5, bg=None, custom_fonts=(), top=50.0, leading=1.3):
        self.doc = doc
        self.columns = columns
        self.size = size
        self.leading = leading
        self.regular, self.bold, self.head = regular, bold, head
        self.head_size = head_size
        self.bg = bg
        self.custom = list(custom_fonts)
        self.top = top
        self.bottom = PAGE_H - 50.0
        self.fonts = {alias: fitz.Font(fontfile=str(path)) for alias, path in self.custom}
        self.col = 0
        self.y = self.top
        self.page = None
        self._new_page()

    def _font(self, alias):
        if alias not in self.fonts:
            self.fonts[alias] = fitz.Font(alias)
        return self.fonts[alias]

    def _new_page(self):
        self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        if self.bg:
            self.page.draw_rect(self.page.rect, color=None, fill=self.bg, overlay=False)
        for alias, path in self.custom:
            self.page.insert_font(fontname=alias, fontfile=str(path))

    def _advance(self, height):
        if self.y + height > self.bottom:
            self.col += 1
            if self.col >= len(self.columns):
                self._new_page()
                self.col = 0
            self.y = self.top

    def _x(self):
        return self.columns[self.col][0]

    def _width(self):
        return self.columns[self.col][1]

    def wrap(self, text, alias, size, width):
        font = self._font(alias)
        lines, current = [], ""
        for word in text.split():
            trial = f"{current} {word}".strip()
            if not current or font.text_length(trial, fontsize=size) <= width:
                current = trial
            else:
                lines.append(current)
                current = word
        lines.append(current)
        return lines

    def line(self, text, alias, size, color=BLACK, indent=0.0, right=None):
        height = size * self.leading
        self._advance(height)
        x = self._x() + indent
        baseline = self.y + size
        self.page.insert_text((x, baseline), text, fontname=alias, fontsize=size, color=color)
        if right:
            rw = self._font(self.regular).text_length(right, fontsize=size)
            self.page.insert_text((self._x() + self._width() - rw, baseline), right,
                                  fontname=self.regular, fontsize=size, color=color)
        self.y += height

    def para(self, text, alias=None, size=None, color=BLACK, indent=0.0, gap=2.0):
        alias = alias or self.regular
        size = size or self.size
        for piece in self.wrap(text, alias, size, self._width() - indent):
            self.line(piece, alias, size, color, indent)
        self.y += gap

    def entry(self, left, right=None, sub=None):
        size = self.size
        reserve = (self._font(self.regular).text_length(right, fontsize=size) + 8) if right else 0
        for index, piece in enumerate(self.wrap(left, self.bold, size, self._width() - reserve)):
            self.line(piece, self.bold, size, BLACK, right=(right if index == 0 else None))
        if sub:
            self.para(sub, self.regular, size - 0.8, GREY, gap=3)
        else:
            self.y += 3

    def name(self, text, size):
        self.line(text, self.bold, size, NAVY)
        self.y += 2

    def heading(self, text):
        self.y += 6
        size = self.head_size
        self._advance(size * 1.3 + 4)
        x, width = self._x(), self._width()
        baseline = self.y + size
        self.page.insert_text((x, baseline), text.upper(), fontname=self.head, fontsize=size, color=NAVY)
        self.page.draw_line((x, baseline + 2.5), (x + width, baseline + 2.5), color=NAVY, width=0.6)
        self.y = baseline + 6

    def table(self, header, rows, widths):
        size = self.size - 0.5
        x0 = self._x()
        total = sum(widths)
        for row_index, row in enumerate([header] + rows):
            font = self.bold if row_index == 0 else self.regular
            cells = [self.wrap(str(cell), font, size, w - 6) for cell, w in zip(row, widths)]
            height = max(len(cell) for cell in cells) * size * 1.3 + 4
            self._advance(height)
            top, bottom = self.y, self.y + height
            cx = x0
            for lines, w in zip(cells, widths):
                for k, text in enumerate(lines):
                    self.page.insert_text((cx + 3, top + size + k * size * 1.3), text,
                                          fontname=font, fontsize=size, color=BLACK)
                cx += w
            self.page.draw_line((x0, top), (x0 + total, top), color=GREY, width=0.4)
            self.page.draw_line((x0, bottom), (x0 + total, bottom), color=GREY, width=0.4)
            bx = x0
            for w in [0] + list(widths):
                bx += w
                self.page.draw_line((bx, top), (bx, bottom), color=GREY, width=0.4)
            self.y = bottom
        self.y += 4


def render_cv(record, sections, *, columns, size, name_size=18, bg=None, regular="helv", bold="hebo",
              head="hebo", head_size=10.5, custom_fonts=(), leading=1.3):
    doc = fitz.open()
    flow = Flow(doc, columns, size=size, regular=regular, bold=bold, head=head,
                head_size=head_size, bg=bg, custom_fonts=custom_fonts, leading=leading)
    flow.name(record["full_name"], name_size)
    if record["other_names"]:
        flow.para("Formerly " + ", ".join(record["other_names"]), size=size - 0.5, color=GREY, gap=4)
    for section in sections:
        section(flow, record)
    return doc


# --------------------------------------------------------------------------
# Section writers (all text comes from the persona record)
# --------------------------------------------------------------------------

def sec_summary(text):
    def write(f, r):
        f.heading("Professional Summary")
        f.para(text, gap=2)
    return write


def list_section(title, items, numbered=False):
    def write(f, r):
        if not items:
            return
        f.heading(title)
        for index, item in enumerate(items, 1):
            f.para((f"{index}. " if numbered else "- ") + item, gap=1.5)
    return write


def sec_personal(f, r):
    f.heading("Personal Information")
    fields = [("Date of birth", "date_of_birth"), ("Place of birth", "place_of_birth"),
              ("Citizenship", "citizenship"), ("Gender", "gender"), ("Race", "race"),
              ("Ethnicity", "ethnicity"), ("Marital status", "marital_status"),
              ("Social Security number", "ssn"), ("National Provider Identifier (NPI)", "npi")]
    for label, key in fields:
        if r[key]:
            f.para(f"{label}: {r[key]}", gap=0.5)
    contact = r["contact_information"]
    f.para(f"Address: {contact['address']}", gap=0.5)
    f.para(f"Phone: {contact['phone']}    Email: {contact['email']}", gap=3)
    if r["address_history"]:
        f.para("Address history", f.bold, gap=1)
        for item in r["address_history"]:
            f.entry(item["address"], f"{item['start_date']} - {item['end_date']}")


def sec_ecfmg(f, r):
    if not r["ecfmg_certification_number"]:
        return
    f.heading("ECFMG Certification")
    f.para(f"ECFMG Certificate number {r['ecfmg_certification_number']}, issued {r['ecfmg_issue_date']}.")


def sec_education(f, r):
    if not r["education"]:
        return
    f.heading("Education")
    for e in r["education"]:
        f.entry(f"{e['degree']}, {e['institution']}", f"{e['start_date']} - {e['end_date']}",
                sub=f"{e['location']}. Graduated {e['graduation_year']}.")


def sec_training(f, r):
    if not r["postgraduate_training"]:
        return
    f.heading("Postgraduate Training")
    for t in r["postgraduate_training"]:
        f.entry(f"{t['type']}, {t['specialty']}", f"{t['start_date']} - {t['end_date']}",
                sub=t["institution"])


def sec_licensure(f, r):
    if not r["licensure"]:
        return
    f.heading("Licensure and Registration")
    for lic in r["licensure"]:
        label = "DEA registration" if lic["type"] == "DEA" else lic["type"]
        f.entry(f"{label}, {lic['state']}", f"Expires {lic['expiration_date']}",
                sub=f"License number {lic['license_number']}. Status: {lic['status']}.")


def sec_board(f, r):
    if not r["board_certifications"]:
        return
    f.heading("Board Certification")
    for b in r["board_certifications"]:
        f.entry(b["board"], f"{b['start_date']} - {b['end_date']}",
                sub=f"{b['specialty']}. Status: {b['status']}.")


def sec_employment(f, r):
    if not r["employment_history"]:
        return
    f.heading("Professional Experience")
    for j in r["employment_history"]:
        f.entry(f"{j['position']}, {j['employer']}", f"{j['start_date']} - {j['end_date']}",
                sub=j["location"])


def sec_privileges(f, r):
    if not r["hospital_privileges"]:
        return
    f.heading("Hospital Privileges")
    for h in r["hospital_privileges"]:
        f.entry(h["hospital"], f"{h['start_date']} - {h['end_date'] or 'Present'}",
                sub=f"Status: {h['status']}.")


def sec_insurance(f, r):
    current = r["professional_liability_insurance"]
    if not current and not r["previous_insurance"]:
        return
    f.heading("Professional Liability Insurance")
    if current:
        f.para(f"Current carrier: {current['carrier']}. Policy number {current['policy_number']}. "
               f"Coverage {current['coverage_amount']}. Effective {current['effective_start_date']} "
               f"to {current['effective_end_date']}.", gap=3)
    for prior in r["previous_insurance"]:
        f.entry(f"Prior carrier: {prior['carrier']}", f"{prior['effective_start_date']} - {prior['effective_end_date']}",
                sub=f"Policy {prior['policy_number']}. Coverage {prior['coverage_amount']}.")


def sec_publications(f, r):
    list_section("Publications", r["publications"], numbered=True)(f, r)


def sec_languages(f, r):
    if r["languages_spoken"]:
        f.heading("Languages")
        f.para("Languages: " + ", ".join(r["languages_spoken"]))


def sec_interests(f, r):
    if r["clinical_interests"]:
        f.heading("Clinical Interests")
        f.para("; ".join(r["clinical_interests"]))


def sec_peer_notes(f, r):
    list_section("Peer Review Comments", r["peer_review_notes"])(f, r)


def sec_references(f, r):
    if not r["peer_references"]:
        return
    f.heading("Professional References")
    for ref in r["peer_references"]:
        f.entry(f"{ref['name']}, {ref['position']}",
                sub=f"{ref['institution']}. Phone {ref['phone']}. Email {ref['email']}.")


def sec_disclosures(f, r):
    def yes_no(flag):
        return "Yes" if flag else "No"
    f.heading("Disclosures")
    concern = f" {r['professional_concerns']}" if r["professional_concerns"] else ""
    f.para(f"Malpractice history: {yes_no(r['has_malpractice_history'])}.{concern}", gap=1)
    f.para(f"Disciplinary action on any license: {yes_no(r['has_license_disciplinary_action'])}.", gap=1)
    f.para(f"Criminal history: {yes_no(r['has_criminal_history'])}.", gap=1)
    f.para(f"Military service: {yes_no(r['has_military_service'])}.", gap=1)


def d1_licenses(f, r):
    f.heading("Licensure and Registrations")
    rows = [[lic["type"], lic["state"], lic["license_number"], lic["status"], lic["expiration_date"]]
            for lic in r["licensure"]]
    f.table(["Type", "State", "Number", "Status", "Expires"], rows, [120, 96, 100, 84, 104])


def d1_practice(f, r):
    f.heading("Clinical Practice")
    for j in r["employment_history"]:
        f.entry(f"{j['start_date']} - {j['end_date']}   {j['position']}, {j['employer']}", sub=j["location"])


def d1_training(f, r):
    f.heading("Postgraduate Education")
    for t in r["postgraduate_training"]:
        f.entry(f"{t['start_date']} - {t['end_date']}   {t['type']}, {t['specialty']}", sub=t["institution"])


def d1_education(f, r):
    f.heading("Academic Background")
    for e in r["education"]:
        f.entry(f"{e['start_date']} - {e['end_date']}   {e['degree']}, {e['institution']}",
                sub=f"{e['location']}. Graduated {e['graduation_year']}.")


def d1_certifications(f, r):
    f.heading("Certifications")
    for b in r["board_certifications"]:
        f.entry(f"{b['start_date']} - {b['end_date']}   {b['board']}", sub=f"{b['specialty']}. {b['status']}.")


def d1_affiliations(f, r):
    f.heading("Affiliations")
    for h in r["hospital_privileges"]:
        f.entry(f"{h['start_date']} - {h['end_date'] or 'Present'}   {h['hospital']}", sub=f"Status: {h['status']}.")


# --------------------------------------------------------------------------
# Persona renderers
# --------------------------------------------------------------------------

def cv_p1(r):
    return render_cv(r, [
        sec_summary("Board-certified internist with more than ten years of clinical practice in hospital "
                    "and outpatient settings in Oklahoma and Texas. Focus on chronic disease management, "
                    "preventive care and care coordination for adult patients."),
        sec_personal, sec_education, sec_training, sec_licensure, sec_board, sec_employment,
        sec_privileges, sec_insurance, sec_languages, sec_interests, sec_peer_notes, sec_references,
        sec_disclosures,
    ], columns=[(54, 504)], size=9.5, name_size=20)


def cv_p2(r):
    extras = [
        list_section("Invited Presentations", [
            "Ictal patterns in frontal lobe epilepsy. Great Lakes Neurology Symposium, Chicago, IL, 2015.",
            "Epilepsy care in rural Ohio: a telehealth model. Ohio State Neurology Conference, Columbus, OH, 2021.",
            "Interpreting routine EEG for the general neurologist. Lakeshore Medical Center Grand Rounds, Chicago, IL, 2010.",
            "Management of status epilepticus in the community hospital. Midwest Emergency Neurology Meeting, Indianapolis, IN, 2017.",
            "Migraine and mood disorders: clinical overlap. Central Ohio Headache Society, Columbus, OH, 2019.",
            "Teaching clinical neurophysiology to residents. Association of Neurology Educators Annual Meeting, Minneapolis, MN, 2023.",
        ]),
        list_section("Research Grants", [
            "Principal investigator, Community Epilepsy Outcomes Registry, Midwest Neurology Foundation, 2014-2017, $145,000.",
            "Co-investigator, Telehealth Seizure Follow-up Pilot, Summit Neurosciences Institute, 2020-2022, $88,000.",
            "Site investigator, multicenter migraine preventive therapy registry, 2016-2019.",
        ]),
        list_section("Teaching and Mentorship", [
            "Course director, Neurology Clinical Skills, Great Lakes Health Sciences University, 2009-2012.",
            "Supervisor of neurology residents and EEG fellows, Riverbend Community Hospital, 2012-present.",
            "Mentor, medical students in the Neurology Clinical Elective, Summit Neurosciences Institute.",
        ]),
        list_section("Committee and Editorial Service", [
            "Member, Quality Improvement Committee, Summit Neurosciences Institute, 2020-present.",
            "Reviewer, Midwest Journal of Clinical Neurology, 2015-present.",
            "Member, Ohio Epilepsy Care Advisory Group, 2018-2022.",
            "Member, American Academy of Neurology, Epilepsy Section.",
        ]),
        list_section("Honors and Awards", [
            "Outstanding Teaching Award, Lakeshore Medical Center Neurology Residency, 2006.",
            "Fellow, American Epilepsy Society, 2011.",
        ]),
        list_section("Research Experience", [
            "Research Associate, Neuroscience Research Laboratory, Lakeshore Medical Center, 2002-2003: "
            "patch-clamp studies of cortical excitability and anticonvulsant mechanisms.",
            "Clinical investigator, prospective epilepsy surgery cohort, Great Lakes Health Sciences University, 2008-2012.",
            "Protocol reviewer, multicenter trial of levetiracetam formulations in focal onset seizures, 2013-2015.",
        ]),
        list_section("Clinical Skills and Procedures", [
            "Routine, ambulatory and video-EEG interpretation; intraoperative EEG monitoring consultation.",
            "Electromyography and nerve conduction studies for neuropathy and radiculopathy evaluation.",
            "Acute stroke evaluation, thrombolysis decision support and neurocritical care consultation.",
            "Epilepsy surgery evaluation with multidisciplinary case conference.",
        ]),
        list_section("Abstracts and Posters", [
            "Deshpande VA, Feld RT. Video-EEG yield in a community epilepsy monitoring unit. Poster, American Epilepsy Society, 2013.",
            "Deshpande VA, Brandt CE. Early cognitive screening in relapsing multiple sclerosis. Poster, Midwest Neurology Congress, 2016.",
            "Deshpande VA, Ng KM. Patient-reported outcomes after telehealth epilepsy visits. Oral abstract, Ohio Neurology Forum, 2021.",
            "Lindqvist M, Deshpande VA. Adherence to migraine preventives across three clinic sites. Poster, American Academy of Neurology, 2022.",
            "Deshpande VA, Okafor P. Status epilepticus order sets and time to treatment. Poster, Neurocritical Care Society, 2017.",
        ]),
        list_section("Book Chapters", [
            "Deshpande VA. Epilepsy in older adults. In: Clinical Neurology Handbook for Primary Care, 2nd ed. Lakeshore Press; 2017.",
            "Deshpande VA, Feld RT. Electroencephalography in the emergency department. In: Emergency Neurology Essentials. Prairie Medical Publishing; 2020.",
        ]),
        list_section("Case Reports", [
            "Deshpande VA, Whitaker JL. Reversible posterior leukoencephalopathy after high-dose immunosuppression. Case report, Midwest Journal of Clinical Neurology. 2015;22(1):40-44.",
            "Deshpande VA. Epilepsia partialis continua in autoimmune encephalitis: a case series of three patients. Journal of Example Neurology. 2019;13(2):77-83.",
        ]),
        list_section("Professional Memberships", [
            "American Academy of Neurology (Fellow).",
            "American Epilepsy Society.",
            "American Clinical Neurophysiology Society.",
            "Ohio State Medical Association.",
        ]),
        list_section("Continuing Medical Education", [
            "Epilepsy Update: Seizure Management in Women of Reproductive Age, 2024, 12 credit hours.",
            "EEG Boot Camp for Practicing Neurologists, 2023, 16 credit hours.",
            "Neurocritical Care Symposium, 2022, 10 credit hours.",
        ]),
    ]
    return render_cv(r, [
        sec_summary("Board-certified neurologist and epileptologist with more than two decades of experience "
                    "in academic and community practice. Trained in epilepsy, EEG and clinical neurophysiology, "
                    "with a record of clinical research, resident teaching and quality improvement."),
        sec_personal, sec_ecfmg, sec_education, sec_training, sec_licensure, sec_board, sec_employment,
        sec_privileges, sec_insurance, sec_publications, *extras, sec_languages, sec_interests,
        sec_peer_notes, sec_references, sec_disclosures,
    ], columns=[(40, 256), (316, 256)], size=10.5, name_size=18, regular="tiro", bold="tibo",
        head="tibo", head_size=11.5, leading=1.5)


def cv_p3(r):
    return render_cv(r, [
        sec_summary("Newly licensed internal medicine physician who completed residency in June 2026. "
                    "Now practicing as a staff hospitalist in Denver, Colorado."),
        sec_personal, sec_education, sec_training, sec_licensure, sec_employment, sec_languages,
        sec_interests, sec_disclosures,
    ], columns=[(54, 504)], size=9.0, name_size=16, head_size=9.5)


def cv_p4(r):
    return render_cv(r, [
        sec_summary("Family nurse practitioner with more than a decade of primary care experience in New Mexico "
                    "and Idaho, including family care, chronic disease management and preventive services."),
        sec_personal, sec_education, sec_licensure, sec_board, sec_employment, sec_privileges,
        sec_insurance, sec_languages, sec_interests, sec_peer_notes, sec_references, sec_disclosures,
    ], columns=[(54, 504)], size=9.5, name_size=18, bg=PAPER_GREY, regular="tiro", bold="tibo", head="tibo")


def cv_p5(r, hand_font):
    alias = "hand"
    return render_cv(r, [
        sec_summary("Vascular surgeon with more than twenty-five years of clinical practice and operative "
                    "experience, including endovascular and open aortic procedures. Former Army Reserve "
                    "medical officer."),
        sec_personal, sec_education, sec_training, sec_licensure, sec_board, sec_employment,
        sec_privileges, sec_insurance, sec_languages, sec_interests, sec_peer_notes, sec_references,
        sec_disclosures,
    ], columns=[(54, 504)], size=11.5, name_size=24, regular=alias, bold=alias, head=alias,
        head_size=13, custom_fonts=[(alias, hand_font)])


def cv_d1(r):
    return render_cv(r, [
        sec_summary("General dentist and practice owner with more than fifteen years in restorative, "
                    "preventive and family dentistry."),
        d1_licenses, d1_practice, d1_training, d1_education, d1_certifications, d1_affiliations,
        sec_insurance, sec_languages, sec_interests, sec_peer_notes, sec_references, sec_disclosures,
        sec_personal,
    ], columns=[(54, 504)], size=9.5, name_size=20)


def cv_d2(r):
    return render_cv(r, [
        sec_summary("Board-certified psychiatrist and child and adolescent psychiatrist with more than fifteen "
                    "years of clinical and academic experience in outpatient and inpatient care."),
        sec_personal, sec_education, sec_training, sec_licensure, sec_board, sec_employment,
        sec_privileges, sec_insurance, sec_languages, sec_interests, sec_peer_notes, sec_references,
        sec_disclosures,
    ], columns=[(54, 504)], size=9.5, name_size=18, regular="tiro", bold="tibo", head="tibo")


# --------------------------------------------------------------------------
# Image helpers (scanned, handwritten, photographed)
# --------------------------------------------------------------------------

def rasterize(doc, rotate=0.0):
    """Render each typed page to PNG at DPI_SCAN; optionally rotated about its corner.

    Returns a list of (png_bytes, width_pt, height_pt). Rotated renders keep the
    whole page content (the output canvas grows slightly to fit the tilt).
    """
    pages = []
    zoom = DPI_SCAN / 72.0
    for page in doc:
        matrix = fitz.Matrix(zoom, zoom)
        if rotate:
            matrix = matrix * fitz.Matrix(rotate)
        pix = page.get_pixmap(matrix=matrix, alpha=False)
        pages.append((pix.tobytes("png"), pix.width * 72.0 / DPI_SCAN, pix.height * 72.0 / DPI_SCAN))
    return pages


def add_speckle(png, amount, rng):
    pix = fitz.Pixmap(png)
    buf = bytearray(pix.samples)
    for _ in range(int(len(buf) * amount)):
        i = rng.randrange(len(buf))
        buf[i] = max(0, min(255, buf[i] + rng.randint(-70, 70)))
    return fitz.Pixmap(fitz.csRGB, pix.width, pix.height, bytes(buf), 0).tobytes("png")


def uneven_light(page):
    """Darker and lighter bands across the page, like a photo under uneven lighting."""
    width, height = page.rect.width, page.rect.height
    bands = 36
    for i in range(bands):
        shade = min(0.22, 0.16 * abs((i / bands - 0.35) * 2.0))
        left, right = width * i / bands, width * (i + 1) / bands
        page.draw_rect(fitz.Rect(left, 0, right, height), color=None, fill=(0.12, 0.10, 0.08),
                       fill_opacity=shade, overlay=True)
    page.draw_rect(fitz.Rect(width * 0.55, height * 0.62, width, height), color=None,
                   fill=(0.1, 0.1, 0.1), fill_opacity=0.12, overlay=True)


def image_pdf(pages, out_path, speckle=0.0, rng=None):
    """Build an image-only PDF: one embedded PNG per page, no text layer."""
    out = fitz.open()
    for png, width, height in pages:
        if speckle:
            png = add_speckle(png, speckle, rng)
        page = out.new_page(width=width, height=height)
        page.insert_image(page.rect, stream=png)
    out.save(out_path, garbage=3, deflate=True)
    out.close()


def pick_hand_font() -> Path:
    for name in ("segoesc.ttf", "Inkfree.ttf", "comic.ttf"):
        path = FONT_DIR / name
        if path.exists():
            return path
    raise SystemExit("no handwriting-style TrueType font found in C:/Windows/Fonts")


# --------------------------------------------------------------------------
# Verification helpers
# --------------------------------------------------------------------------

def squash(text: str) -> str:
    return re.sub(r"\s+", "", text)


def pdf_text(path: Path) -> str:
    with fitz.open(path) as doc:
        return "\n".join(page.get_text() for page in doc)


def leaf_strings(value):
    if isinstance(value, dict):
        for child in value.values():
            yield from leaf_strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from leaf_strings(child)
    elif isinstance(value, str):
        yield value


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    hand_font = pick_hand_font()
    print(f"handwriting font for p5: {hand_font}")
    rng = random.Random(RNG_SEED)

    jobs = [
        ("p1", persona_p1(), "text", cv_p1),
        ("p2", persona_p2(), "text", cv_p2),
        ("p3", persona_p3(), "text", cv_p3),
        ("p4", persona_p4(), "scan", cv_p4),
        ("p5", persona_p5(), "hand", lambda r: cv_p5(r, hand_font)),
        ("d1", persona_d1(), "text", cv_d1),
        ("d2", persona_d2(), "photo", cv_d2),
    ]

    for pid, record, kind, build in jobs:
        doc = build(record)
        pdf_path = OUT / f"{pid}.pdf"
        if kind == "text":
            doc.save(pdf_path, garbage=3, deflate=True)
        elif kind == "scan":
            pngs = rasterize(doc)
            doc.close()
            image_pdf(pngs, pdf_path)
        elif kind == "hand":
            pngs = rasterize(doc, rotate=1.5)
            doc.close()
            image_pdf(pngs, pdf_path, speckle=0.004, rng=rng)
        elif kind == "photo":
            for page in doc:
                uneven_light(page)
            pngs = rasterize(doc, rotate=3.0)
            doc.close()
            image_pdf(pngs, pdf_path)
        (OUT / f"{pid}.json").write_text(
            json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {pid}.json and {pid}.pdf ({kind})")

    # ----- Verification -----
    sys.path.insert(0, str(BACKEND))
    try:
        from credentialing.schema import coerce_record
        from credentialing.validators import is_npi
    except Exception as exc:  # report, do not hide
        coerce_record = None
        is_npi = None
        print(f"WARNING: could not import credentialing package: {exc}")

    text_layer = {"p1", "p2", "p3", "d1"}
    summary = []
    for pid, record, _kind, _build in jobs:
        pdf_path = OUT / f"{pid}.pdf"
        with fitz.open(pdf_path) as doc:
            pages = len(doc)
        text = pdf_text(pdf_path)
        has_text = bool(text.strip())
        ok_layer = has_text == (pid in text_layer)
        problems = []
        if pid in text_layer:
            flat = squash(text)
            if squash(record["full_name"]) not in flat:
                problems.append("name missing from text")
            if squash(record["npi"]) not in flat:
                problems.append("NPI missing from text")
            misses = [v for v in leaf_strings(record) if squash(v) and squash(v) not in flat]
            if misses:
                problems.append(f"{len(misses)} JSON values not found in text, e.g. {misses[:4]}")
        if coerce_record is not None:
            coerce_record(json.loads((OUT / f"{pid}.json").read_text(encoding="utf-8")))
        if is_npi is not None and not is_npi(record["npi"]):
            problems.append("NPI failed validator")
        summary.append((pid, pages, len(text), has_text, ok_layer, problems))
        print(f"{pid}: pages={pages} text_chars={len(text)} text_layer={has_text} "
              f"expected_layer={'yes' if pid in text_layer else 'no'} "
              f"{'OK' if ok_layer else 'LAYER MISMATCH'} problems={problems or 'none'}")

    pages_by_id = {row[0]: row[1] for row in summary}
    index_rows = [
        ("p1", "US-trained internist, Texas license + DEA, board certified", "Typed one-column CV, Helvetica, section headings"),
        ("p2", "Foreign medical graduate (MBBS, ECFMG), neurologist, 3 states + DEA, 5 employers, 4 hospitals, publications", "Two-column academic CV, Times, 4+ pages; SSN not printed (JSON ssn null)"),
        ("p3", "New graduate MD, residency just finished, one license, one employer; no board, DEA, insurance or ECFMG", "Short one-page resume; missing sections omitted"),
        ("p4", "Nurse practitioner (BSN, MSN, DNP, no MD), former name, 2-year work gap", "Scanned look: typed CV on grey paper, 150 dpi PNG pages, image-only PDF"),
        ("p5", "Vascular surgeon, 25+ years, 6 hospitals, 3 prior insurance carriers, intern/residency/fellowship", "Handwritten look: Segoe Script (segoesc.ttf), 1.5 degree rotation, speckle noise, image-only PDF"),
        ("d1", "Dentist (DDS), held back", "Unusual layout: dates before titles, non-standard section order, licenses in a table; SSN not printed (JSON ssn null)"),
        ("d2", "Psychiatrist, held back", "Photographed page: image-only PDF, 3 degree rotation, uneven brightness"),
    ]
    lines = [
        "# Synthetic personas",
        "",
        "All people, institutions, phone numbers, addresses and identifiers are invented. SSNs use the",
        "900-xx-xxxx range, phones use 555 exchanges, emails use example.org, and NPIs pass the Luhn",
        "check with the 80840 prefix. Each `<id>.json` is the answer key for `<id>.pdf`.",
        "",
        "| File(s) | Persona | Style | Pages | Text layer |",
        "| --- | --- | --- | --- | --- |",
    ]
    for pid, persona, style in index_rows:
        layer = "yes" if pid in text_layer else "no (image only)"
        lines.append(f"| `{pid}.json`, `{pid}.pdf` | {persona} | {style} | {pages_by_id[pid]} | {layer} |")
    lines.append("")
    (OUT / "INDEX.md").write_text("\n".join(lines), encoding="utf-8")
    print("wrote INDEX.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
