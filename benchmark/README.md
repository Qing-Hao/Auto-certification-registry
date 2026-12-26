# Reading test

Compares ways of reading certificates on the same files. The results are in the [main README](../README.md#what-the-evidence-says-so-far).

| Setup | How it works | Sends data out? |
|---|---|---|
| `rules` | Free OCR, then fixed rules | No |
| `jev` | Free OCR, Jev decides what the document is, then fixed rules | OCR text to TypeSafe, without IDs, emails and phone numbers. Names are included |
| `pick` | Free OCR, code lists every possible value, Jev picks the right ones | Same as `jev` |
| `gated` | The whole pipeline: `pick` first, then `llm` only for unsure files, with its values checked against the page | As `pick`, plus page images of unsure files to OpenAI |
| `llm` | One OpenAI model looks at the page and does everything | Page images to OpenAI |

There are four sets of made-up files. Every person, ID and signature is invented, no provider artwork is copied, and every page says it is a test specimen.

- **`samples/`** (30 files, answers in `answers.json`): written together with the rules, so the rules score too well on it.
- **`samples-blind/`** (16 files, answers in `answers-blind.json`): written by a separate AI agent that was told not to look at the rules. It was used while building `pick`, so it is only blind for `rules` and `jev`.
- **`samples-logo/`** (20 files, answers in `answers-logo.json`): written by another separate agent, with real provider logos on pages stamped SPECIMEN. This repo is public, so the files themselves are not in it. Create them with `python make_logos.py`, after installing `../requirements-dev.txt`.
- **`samples-fresh/`** (30 files, answers in `answers-fresh.json`): written by a separate agent for the final test. Also not in the repo. Create them with `python make_fresh.py`.

All four have now been used to improve something. Once rules or questions are changed because of a set, that set is no longer blind and a new one is needed.

## Running it

Install the requirements and fill in `.env` as described in the [main README](../README.md#how-to-use-it). The rules need no key. Then run these commands from this folder.

See exactly what Jev would get, without sending anything:

```bash
python run.py jev --preview
```

Run a setup on the blind set, three times to see whether the answers stay the same:

```bash
python run.py rules --folder samples-blind --answers answers-blind.json --runs 3
```

```bash
python run.py jev --folder samples-blind --answers answers-blind.json --runs 3
```

```bash
python run.py pick --folder samples-blind --answers answers-blind.json --runs 3
```

```bash
python run.py llm --folder samples-blind --answers answers-blind.json --runs 3
```

Leave out `--folder` and `--answers` to use the first set. Each run prints the comparison and saves it in `results/`. Add `--only B01,B02` to try a few files first.

Use `gated` in the same way for the whole pipeline.

To compare another model, set `OPENAI_MODEL` in `.env` and add `--label some-name`, so its results are kept apart.

Prices are set in `reader/prices.json` and models in `.env`. Check both before quoting a cost.

## Experiments

To learn what causes a difference, change one thing at a time. `experiments.py` does that. The results are in [EXPERIMENTS.md](EXPERIMENTS.md).

List the experiments:

```bash
python experiments.py
```

Run one, on all 96 files:

```bash
python experiments.py unsure-model
```

Before the first one, measure OCR alone, with nothing else running:

```bash
python experiments.py --time-ocr
```

To add an experiment, copy an entry in `EXPERIMENTS`, name the one thing that changes, and list what stays the same.

## Logo detection

`reader/logo.py` finds provider logos on a page without any outside service. The `gated` setup uses it as a hint for the person when a certification is not on our list. Download the reference logos once before using `gated`:

```bash
python -m reader.logo
```

Run that one from the main folder.

The logos are kept in `.cache/`, not in this public repo. Workato is not covered, and the current Red Hat logo is probably missed.

## What to review

The Jev questions and cut-offs are in [`reader/jev_questions.json`](../reader/jev_questions.json) and [`reader/pick_questions.json`](../reader/pick_questions.json). They are a draft, and the cut-offs are starting guesses.

## The first set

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
| T27 | PDF | A course completion with no expiry. Real Workato certifications also say “Certificate of Completion”, so the title alone can’t decide it | Needs help |
| T28 | PDF | Three certifications held, one only being studied for, and product names in the work history | Read |
| T29 | PNG | Two columns, short names only, and a second person listed as a referee | Read |
| T30 | PDF | A resume with lots of product names but no certifications | Block |

- **Read:** all details should be found.
- **Needs help:** a person must fill in or approve something.
- **Block:** not a certification.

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

Write their answers in `my-files/answers.json`, in the same format as `answers.json`, then add `--folder my-files --answers my-files/answers.json` to a command above. The `jev` and `llm` setups send them to outside services.

## Rebuilding the set

```bash
pip install -r ../requirements-dev.txt
```

```bash
python make_samples.py
```

It needs a Chromium browser. Set `CHROMIUM` to its path if it isn't found.

The blind set has its own script, `make_blind.py`. Run the tests with `pytest -q`; they contact no outside service. The app has its own tests: run `python -m pytest -q app` from the main folder.
