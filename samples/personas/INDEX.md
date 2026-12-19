# Synthetic personas

All people, institutions, phone numbers, addresses and identifiers are invented. SSNs use the
900-xx-xxxx range, phones use 555 exchanges, emails use example.org, and NPIs pass the Luhn
check with the 80840 prefix. Each `<id>.json` is the answer key for `<id>.pdf`.

| File(s) | Persona | Style | Pages | Text layer |
| --- | --- | --- | --- | --- |
| `p1.json`, `p1.pdf` | US-trained internist, Texas license + DEA, board certified | Typed one-column CV, Helvetica, section headings | 2 | yes |
| `p2.json`, `p2.pdf` | Foreign medical graduate (MBBS, ECFMG), neurologist, 3 states + DEA, 5 employers, 4 hospitals, publications | Two-column academic CV, Times, 4+ pages; SSN not printed (JSON ssn null) | 4 | yes |
| `p3.json`, `p3.pdf` | New graduate MD, residency just finished, one license, one employer; no board, DEA, insurance or ECFMG | Short one-page resume; missing sections omitted | 1 | yes |
| `p4.json`, `p4.pdf` | Nurse practitioner (BSN, MSN, DNP, no MD), former name, 2-year work gap | Scanned look: typed CV on grey paper, 150 dpi PNG pages, image-only PDF | 2 | no (image only) |
| `p5.json`, `p5.pdf` | Vascular surgeon, 25+ years, 6 hospitals, 3 prior insurance carriers, intern/residency/fellowship | Handwritten look: Segoe Script (segoesc.ttf), 1.5 degree rotation, speckle noise, image-only PDF | 3 | no (image only) |
| `d1.json`, `d1.pdf` | Dentist (DDS), held back | Unusual layout: dates before titles, non-standard section order, licenses in a table; SSN not printed (JSON ssn null) | 2 | yes |
| `d2.json`, `d2.pdf` | Psychiatrist, held back | Photographed page: image-only PDF, 3 degree rotation, uneven brightness | 2 | no (image only) |
