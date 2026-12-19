# Friday demo plan: any form, any CV

Budget: 95 minutes of build time (the earlier 0–10 stability step and 105–120 report step are removed, as asked).
Rule for every change: no logic tied to one form. A fix is allowed only if it is written from page geometry, printed labels, or the provider record.

## Target and how it is measured

"85% field-level accuracy" is measured two ways, per form and per CV:

| Number | Meaning | Target | Today (Weehope) |
|---|---|---|---|
| Accuracy of filled values | Of all values the app writes or suggests, how many are right | 85% or more | Auto-fill 100%, AI suggestions 12% |
| Coverage of core fields | Of core boxes the CV can answer, how many get a right value | 85% or more | 23% |

Core fields = identity, contact, licenses, DEA, NPI, education, training, board certification, work history, hospital affiliations, insurance, references. Signatures, attestations, and office-use boxes are excluded.

Both numbers are far from target today, so the plan attacks them in order of gain. Each block ends with a gate. If a gate fails, the listed fallback applies and the real number is reported.

## Test cases

All people are made up, so no real personal data is shown. Each CV ships with a JSON file of its true facts, used for scoring.

### 5 personas and CVs

| # | Persona | CV style | What it tests |
|---|---|---|---|
| P1 | US-trained internist, 10 years in practice, one state license | Clean typed one-column PDF | Baseline: everything present and easy to read |
| P2 | Foreign medical graduate (ECFMG), neurologist, licenses in 3 states, fellowship | Two-column academic CV, 6+ pages, publications | Long CV, many list entries, multi-state licenses, column reading order |
| P3 | New graduate, residency just finished, no board certification, no DEA yet | Short one-page resume with missing sections | Boxes must stay blank when the CV has no answer; no invented values |
| P4 | Nurse practitioner, name change (maiden name), gap in work history | Scanned image PDF, no text layer | Vision reading, non-physician provider, previous names, date gaps |
| P5 | Surgeon, 25 years, many hospital affiliations, past insurance carriers | Handwritten-style CV (handwriting font, rotation, noise) | Hardest reading case, long work and affiliation lists |

Held back for the random-CV check (never used while fixing): D1 dentist with a typed CV in an unusual layout (dates before titles), D2 psychiatrist with a photographed CV.

### 5 fillable forms

| # | Form | Role | What it tests |
|---|---|---|---|
| F1 | Weehope packet | Tuning | Misnamed boxes, pages with no text, long tables |
| F2 | Texas LHL234 (1,215 boxes) | Tuning | Standard state form, yes/no radio questions, entry tables |
| F3 | Colorado application (746 boxes) | Held back | Different naming style (`pg8_...`), radio groups |
| F4 | Washington packet (779 boxes) | Held back | Numbered sections (`9 - Institution1`), repeating rows |
| F5 | One new public fillable form, downloaded and never inspected | Blind | True unseen form |

### Cases checked on every form x CV pair

| Case | Pass when |
|---|---|
| C1 Identity and contact | Name parts, birth date, email, phone, address land in the right boxes |
| C2 IDs | NPI, DEA, license numbers and states, ECFMG go only to their own boxes; nothing lands in a wrong ID box |
| C3 Lists and tables | Education, training, work history, affiliations fill row by row, in order, with no row mixing |
| C4 Yes/no questions | Factual ones the CV answers are ticked; disclosure questions stay blank for a human |
| C5 Missing data | A box with no answer in the CV stays blank (checked hardest on P3) |
| C6 Dates | Month/year kept as written, right format for the box, no birth date in expiry boxes |
| C7 Sensitive values | SSN and birth date masked in the review screen, never auto-filled from a guess |
| C8 Reading | Scanned and handwritten CVs (P4, P5) produce at least 80% of their true facts |
| C9 Stability | Job finishes, PDF opens, saved values match the review screen, same input gives same result offline |

Matrix: 5 forms x 5 CVs = 25 pairs offline, one live AI run per form (F1+P1, F2+P2, F3+P3, F4+P4, F5+P5), plus D1 and D2 live on two forms.

Tuning happens on F1 and F2 only. F3, F4, F5, D1, and D2 are scored only at the end.

## Timeline (95 min)

### 0–15  Test data and answer keys
- Generate CVs P1 to P5 and held-back CVs D1, D2 with a script (`backend/eval/make_cvs.py`), each with a JSON file of the true facts.
- Find and download the 5th form (ask before download).
- Write keys for ~30 core fields per form from printed labels, before any run. Key holds the fact name (for example `licenses[0].number`), not a value, so one key scores every CV.
- Extend `backend/eval/score_full.py`: `--form`, `--gold`, `--cv`, and a matrix mode that prints one table.
- Gate: baseline matrix runs offline for all 4 known forms.

### 15–40  Coverage: lists and tables (biggest gap, ~110 of 120 misses on Weehope)
- Generic entry mapping in `mapping.py`: group boxes into rows by numbered block, shared row band, or name suffix (`_2`, `Row1`, `1`); read the column label from the header above or the label beside; map row N to entry N of the matching record list (education, training, licenses, work history, affiliations, references).
- Section is chosen by matching block and header words to record lists, not by form name.
- Checkbox and radio questions: use `question` + `option` already captured in `fields.py` to answer yes/no facts the record holds (board certified, ECFMG, gender, program completed). Disclosure questions stay blank for a human.
- Gate: Weehope and Texas core coverage 70% or more offline. Fallback: keep row mapping for sections that pass, leave the rest to AI suggestions.

### 40–55  Accuracy of AI suggestions (12% today)
- Drop a suggestion when its value type does not fit the box (date into a name box, phone into a number box).
- Drop repeated-value suggestions that land in entry rows with no matching record entry (43 of 60 noise items).
- Require the answer to appear in the record or the quoted excerpt.
- Stricter form memory: reuse an earlier answer only when box label and value type both match; clear the current `form_memory` folder, which holds wrong entries (seen: ECFMG number replayed into "Visa #" at 80%).
- Replace `form_profiles.py` with a generic check: when the box name and the printed label disagree, trust the printed label.
- License rule for any state, not only Texas.
- Gate: suggestion accuracy 85% or more on Weehope and Texas. Fallback: show only suggestions above a higher confidence cut and report the lower coverage.

### 55–75  Any CV: reading and extraction
- Vision reading for pages with no text (scanned and handwritten CVs, Weehope pages 14–16). Test the lanes in this order and keep the first that works: Gemini vision, Groq vision model, OpenRouter vision model. No new package needed.
- Extraction check: compare the extracted record to each CV's fact file; fix prompt or schema gaps that show up in more than one CV (not one-off patches).
- Long CVs: split extraction by page group so a 10-page CV does not hit the token limit.
- Gate: extraction 90% or more of facts on CVs 1–3, 80% or more on CVs 4–5. Fallback if no vision lane works: scanned and handwritten CVs are declared unsupported in the demo.

### 75–95  Final scoring, no more tuning
- Offline matrix: 5 forms x 5 CVs.
- Live AI runs: one per form, a different CV each, run back to back.
- Random-CV drill: 2 unseen CVs x 2 forms, live.
- Full test suite (`pytest`, currently 122 tests) must stay green.
- Output: one table per form with accuracy, coverage, wrong auto-fills, time.

## Cut order if time runs short
1. Two-column CV
2. Offline runs beyond 3 CVs per form
3. Checkbox questions
4. Long-CV page splitting

## Optional, only after the plan above passes: browser extension (demo slice, about 60 to 75 min)

Do not start this until the final scoring block is done and its numbers are acceptable.

- Chrome extension (unpacked, runs against the app on localhost) with one popup button: "Fill with FormAI".
- Web form: the extension reads the page's inputs and labels, sends them to a new backend endpoint, the backend maps them from the provider record of the last uploaded CV using the same mapping code, and the extension types the values in and colours the boxes (sure / check).
- PDF link: the extension sends the PDF URL to the app, which starts a normal job; it appears in History and the review screen.
- Each extension fill is saved as a History entry so it shows in the app.
- Limits to state in the demo: localhost only, not in the Chrome store; Chrome's PDF viewer cannot be typed into, so PDFs go through the app; login-gated sites, multi-page wizards, and custom dropdowns may fill only partly. Rehearse on 2 or 3 public forms chosen beforehand.
- Not an end-to-end product: no store listing, no sign-in flow of its own, no tests beyond a manual run.

## What will not be claimed
- Scanned paper forms with no fillable boxes: the app fills fillable PDFs only.
- 85% on every box of every form: the target covers core fields the CV can answer.
- A guarantee for any random CV: the drill result is the evidence, shown as measured.

## Known risks
- The removed stability step: `gpt-oss-120b` hit rate limits today and Nemotron fails every reply. Live runs take 6+ minutes instead of about 3 unless `gpt-oss-20b` goes first. This is a one-line config change, still open.
- Two app copies were running on port 5000; only one may run during the demo.
- Groq daily quota: do live runs early.
- 95 minutes is tight for the table mapping; the gates decide what ships.
- README files stay untouched. Nothing is pushed.
