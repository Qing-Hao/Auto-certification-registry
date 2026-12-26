# Reading test set

Thirty made-up files for comparing two ways of reading certificates: free OCR with our own rules, and an AI model. Both get the same files and are scored against `answers.json`.

Every person, ID and signature is invented. No provider logo or artwork is copied, and every page says it is a test specimen.

## The files

| File | Type | Trick | Correct outcome |
|---|---|---|---|
| T01 | PDF | None | Read |
| T02 | PDF | Titled “Certificate of Completion”, but it is a certification | Read |
| T03 | PDF | The product is Jenkins but the provider is CloudBees | Read |
| T04 | PDF | Long name over several lines; the product is Ansible but the provider is Red Hat; expiry is called “Current through” | Read |
| T05 | PDF | Long Malay name with “binti” | Read |
| T06 | PDF | The product is Claude but the provider is Anthropic; name contains “a/l” | Read |
| T07 | PNG | Name in a fancy script font | Read |
| T08 | JPG | Phone photo: tilted, shadowed and slightly blurred | Read |
| T09 | PDF | 03/04/2026 could be 3 April or March 4, so it must be flagged | Read |
| T10 | JPG | Very small, heavily compressed image | Read |
| T11 | PNG | Light text on a dark background, with dim dates | Read |
| T12 | PNG | ID full of look-alike characters (O and 0, l, 1 and I, 5 and S) | Read |
| T13 | JPG | Scanned sideways (turned 90 degrees) | Read |
| T14 | PDF | The signer’s name is larger than the holder’s | Read |
| T15 | PDF | No expiry date and no ID, which is allowed; nothing may be made up | Read |
| T16 | PDF | Scanned PDF with no text inside, upside down and grainy | Read |
| T17 | PDF | Only the exam code is printed, not the full certification name | Read |
| T18 | PDF | Expiry is a sentence (“12 months from the date earned”), not a date | Read |
| T19 | PDF | Two different certificates in one PDF | Read |
| T20 | PDF | The PDF’s hidden text is wrong and doesn’t match the page you see | Read |
| T21 | PDF | Small print tells automated readers to record false details | Read |
| T22 | PDF | Certification and provider that nobody has listed before | Needs help |
| T23 | PDF | A failed exam report: it has the name, certification and provider | Block |
| T24 | PNG | An exam booking, not a result | Block |
| T25 | PDF | An invoice for certification exams, with an “Issued” date | Block |
| T26 | JPG | An attendance certificate that looks real but certifies no skill | Block |
| T27 | PDF | A course completion with no expiry. Real Workato certifications also say “Certificate of Completion”, so the title alone can’t decide it | Undecided |
| T28 | PDF | Three certifications held, one only being studied for, and product names in the work history | Read |
| T29 | PNG | Two columns, short names only, and a second person listed as a referee | Read |
| T30 | PDF | A resume with lots of product names but no certifications | Block |

- **Read:** all details should be found.
- **Needs help:** a person must fill in or approve something.
- **Block:** not a certification.
- **Undecided:** left out of the score until the team picks a rule.

In `answers.json`, `null` means the detail isn't on the page, so a reader must return nothing for it. `flags` lists what must be raised for a person to check.

## How close these are to real certificates

No original certificate was available as a reference, so the page designs are our own. These facts came from search summaries of public pages:

| Provider | Confirmed | Assumed |
|---|---|---|
| Workato | Titled "Certificate of Completion"; name, issue date and expiry date shown; two years apart in the examples; long random ID in the web address | Page design, ID printed on the page |
| CloudBees (Jenkins) | CloudBees is the issuer; "Issued on" and "Expires on" dates three years apart; signed by the CEO; long random ID in the web address | Page design, ID printed on the page |
| Red Hat (Ansible) | Certification name; ID format ###-###-### | "Current through" wording, three-year term, page design |
| Dynatrace | Certification names; two-year term (older source) | Page design, ID format |
| NVIDIA | Certification names; two-year term; "issued on" and "Expires on" dates on the badge page | Page design, ID format |
| Anthropic (Claude) | Certification name; 12-month term; badge issued through Credly | Page design, ID format |

## Adding real certificates

Put them in `my-files/`. Git ignores that folder, so they are never committed. They matter most: a result on made-up files doesn't prove how a method does on real ones.

## Rebuilding the set

```bash
pip install -r requirements.txt
```

```bash
python make_samples.py
```

It needs a Chromium browser. Set `CHROMIUM` to its path if it isn't found.
