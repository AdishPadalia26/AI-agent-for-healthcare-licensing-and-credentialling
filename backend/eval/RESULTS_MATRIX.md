# Measured results, 2026-11-11

Seven made-up personas (samples/personas), none used while the code was written. Each has a CV PDF
and a file of its true facts.

## 1. Reading the CV into a record (live: text layer or vision model, then gpt-oss extraction)

| Persona | CV style | How it was read | Facts | Found | Missed | Invented | Read time |
|---|---|---|---|---|---|---|---|
| p1 internist | typed, one column | text layer | 85 | 98.8% | 1 | 0 | under 1 s |
| p2 neurologist (foreign graduate) | two-column academic, 4 pages | text layer | 135 | 99.3% | 1 | 0 | under 1 s |
| p3 new graduate | one-page resume, sections missing | text layer | 51 | 100% | 0 | 0 | under 1 s |
| p4 nurse practitioner | scanned image, grey paper | vision model | 102 | 85.3% | 12 | 8 | 55 s |
| p5 surgeon | handwriting font, rotated, noise | vision model | 141 | 99.3% | 1 | 0 | 104 s |
| d1 dentist | unusual layout, licence table | text layer | 93 | 100% | 0 | 0 | under 1 s |
| d2 psychiatrist | photographed page, 3 degree tilt | vision model | 113 | 99.1% | 1 | 0 | 162 s |

- "Found" means the value sits under the right section of the record. The match allows extra words
  ("MD" inside "MD, Doctor of Medicine"), so it is slightly generous.
- p4: the 8 invented values are misread dates on the grey scan. Because of this, any value with
  digits that came from an image is sent to review instead of being auto-filled.
- The handwritten CV is a handwriting font, not real pen on paper. Real handwriting will read worse.
- One run each. Vision reading uses a free OpenRouter model whose speed and availability vary.

Reproduce: `python eval/score_cv.py p1 p4`

## 2. Putting the record into forms (offline: rules and section mapper only, no AI calls)

Each cell: correct auto-fill % / coverage of answerable core boxes % / wrong auto-fills.
These runs start from the true-fact files, so they measure form mapping alone.

| Form | Role | p1 | p2 | p3 | p4 | p5 | d1 | d2 |
|---|---|---|---|---|---|---|---|---|
| Texas LHL234 | tuning | 100 / 100 / 0 | 100 / 100 / 0 | 100 / 100 / 0 | 100 / 100 / 0 | 100 / 100 / 0 | 100 / 100 / 0 | 100 / 100 / 0 |
| Colorado | held back at first | 100 / 100 / 0 | 100 / 98.1 / 0 | 100 / 100 / 0 | 100 / 100 / 0 | 100 / 100 / 0 | 100 / 100 / 0 | 100 / 100 / 0 |
| Washington | held back at first | 100 / 83.3 / 0 | 100 / 85.2 / 0 | 100 / 77.4 / 0 | 100 / 96.9 / 0 | 100 / 86.8 / 0 | 100 / 81.6 / 0 | 100 / 86.8 / 0 |
| Weehope | tuning | 100 / 19.3 / 0 | 100 / 15.3 / 0 | 90.9 / 17.2 / 1 | 100 / 19.5 / 0 | 100 / 15.5 / 0 | 100 / 17.3 / 0 | 100 / 15.5 / 0 |

## How to read section 2

- Colorado and Washington were scored once before any of their errors were looked at
  (eval/first_contact/): Colorado 85.2% correct / 67.2% coverage, Washington 96.0% / 40.3%.
  The generic fixes that followed came from reading those errors, so these two are no longer blind.
  A form nobody has looked at is still needed for a blind score.
- Answer keys cover the core pages of each form (about 120 to 250 boxes), were drafted by the same
  assistant that wrote the code, and have not been checked by a person. Wrong fills on pages
  outside the keys are not counted; one such case (Washington pages 4 and 5) was found and fixed.
- Weehope coverage is low because most of its boxes have generic names ("Text23") and its printed
  labels sit under the boxes. The one "wrong" fill puts the residency specialty in "Specialty" for a
  doctor with no board certification, which the key counts as wrong.
- Sections 1 and 2 were measured separately. A full run (CV PDF to filled form, with the AI layer
  on the boxes the rules leave open) has not been scored yet.

Reproduce: `python eval/score_full.py --form texas --records p1.json p2.json`
