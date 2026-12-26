# Experiments

Each experiment changes one thing and keeps everything else the same, so a difference can only come from that one thing.

**Always the same:** the same 96 made-up files with the same answers, the same version of our code, three runs per setup, and Jev fixed to version 1.14.0. The files are read four at a time.

**Times** are OCR plus the rest. OCR was timed separately, one file at a time, on four processor cores. The other steps were timed during the accuracy runs, with four files at once, so the logo check for unsure files looks slower than it would for a single upload.

**Costs** use measured tokens and list prices from December 2026. The OpenAI prices come from third-party lists.

**Keep in mind:** Jev's questions and our code were improved using these same files. The LLM's instructions were adjusted once. So experiments that compare Jev with an LLM slightly favour Jev. The files are made up, and a difference of one or two files is small.

## Who should judge what a document is?

**Changed:** What decides whether a file is a certification

**Kept the same:** Files; OCR text; Fixed rules find the details; No LLM

| | Right outcome in each run | Values right | Wrong files let in | Read, but needed a person | Wrongly blocked | Needlessly asked a person | Same in every run | Files sent to the LLM | US$ per 1,000 files | Typical time | Typical time when the LLM is used | Slowest |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Fixed rules | 49, 49, 49 of 96 | 346 of 474 | 0 | 0 | 5 | 42 | 96 of 96 | 0 | 0.00 | 1.7 s | – | 3.8 s |
| Jev | 59, 60, 59 of 96 | 346 of 474 | 0 | 0 | 0 | 37 | 95 of 96 | 0 | 0.04 | 1.8 s | – | 4.0 s |

## How should the name, dates and ID be found?

**Changed:** The method that finds the details

**Kept the same:** Files; OCR text; Jev (jev-1.14.0) judges the document; No LLM

| | Right outcome in each run | Values right | Wrong files let in | Read, but needed a person | Wrongly blocked | Needlessly asked a person | Same in every run | Files sent to the LLM | US$ per 1,000 files | Typical time | Typical time when the LLM is used | Slowest |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Fixed rules | 59, 60, 59 of 96 | 346 of 474 | 0 | 0 | 0 | 37 | 95 of 96 | 0 | 0.04 | 1.8 s | – | 4.0 s |
| Jev picks from a list | 93, 93, 93 of 96 | 466 of 468 | 0 | 1 | 0 | 2 | 94 of 96 | 0 | 0.08 | 1.8 s | – | 4.0 s |

## Is it worth sending unsure files to an LLM?

**Changed:** What happens with files that Jev is unsure about

**Kept the same:** Files; OCR text; Jev version (jev-1.14.0) and its questions

| | Right outcome in each run | Values right | Wrong files let in | Read, but needed a person | Wrongly blocked | Needlessly asked a person | Same in every run | Files sent to the LLM | US$ per 1,000 files | Typical time | Typical time when the LLM is used | Slowest |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Straight to a person | 93, 93, 93 of 96 | 466 of 468 | 0 | 1 | 0 | 2 | 94 of 96 | 0 | 0.08 | 1.8 s | – | 4.0 s |
| First to gpt-6-luna | 94, 94, 94 of 96 | 466 of 468 | 0 | 1 | 0 | 1 | 95 of 96 | 10 | 0.12 | 1.9 s | 5.5 s | 8.0 s |

## Which LLM should read the unsure files?

**Changed:** The LLM behind Jev

**Kept the same:** Files; OCR text; Jev version (jev-1.14.0) and its questions; What the LLM is told; The checks on its answers

| | Right outcome in each run | Values right | Wrong files let in | Read, but needed a person | Wrongly blocked | Needlessly asked a person | Same in every run | Files sent to the LLM | US$ per 1,000 files | Typical time | Typical time when the LLM is used | Slowest |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6-luna | 94, 94, 94 of 96 | 466 of 468 | 0 | 1 | 0 | 1 | 95 of 96 | 10 | 0.12 | 1.9 s | 5.5 s | 8.0 s |
| gpt-6.1-terra | 94, 94, 94 of 96 | 466 of 468 | 0 | 1 | 0 | 1 | 92 of 96 | 10 | 0.47 | 1.9 s | 6.7 s | 7.9 s |
| gpt-6.2-sol | 94, 94, 94 of 96 | 466 of 468 | 0 | 1 | 0 | 1 | 94 of 96 | 10 | 0.86 | 1.9 s | 5.6 s | 7.5 s |

## How good is each LLM on its own?

**Changed:** The LLM

**Kept the same:** Files; Page pictures; What the LLM is told; No Jev and no OCR

| | Right outcome in each run | Values right | Wrong files let in | Read, but needed a person | Wrongly blocked | Needlessly asked a person | Same in every run | Files sent to the LLM | US$ per 1,000 files | Typical time | Typical time when the LLM is used | Slowest |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6-luna | 94, 93, 94 of 96 | 463 of 468 | 2 | 0 | 1 | 1 | 84 of 96 | all | 0.42 | 1.7 s | 1.7 s | 5.9 s |
| gpt-6.1-terra | 95, 95, 95 of 96 | 466 of 468 | 0 | 0 | 0 | 1 | 90 of 96 | all | 3.86 | 2.5 s | 2.5 s | 7.1 s |
| gpt-6.2-sol | 96, 96, 96 of 96 | 467 of 468 | 0 | 0 | 0 | 0 | 96 of 96 | all | 7.85 | 2.1 s | 2.1 s | 4.6 s |

## Is Jev in front of an LLM better than that LLM alone?

**Changed:** Whether Jev reads the file first

**Kept the same:** Files; The LLM (gpt-6.2-sol) and what it is told

| | Right outcome in each run | Values right | Wrong files let in | Read, but needed a person | Wrongly blocked | Needlessly asked a person | Same in every run | Files sent to the LLM | US$ per 1,000 files | Typical time | Typical time when the LLM is used | Slowest |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Jev, then gpt-6.2-sol if unsure | 94, 94, 94 of 96 | 466 of 468 | 0 | 1 | 0 | 1 | 94 of 96 | 10 | 0.86 | 1.9 s | 5.6 s | 7.5 s |
| gpt-6.2-sol only | 96, 96, 96 of 96 | 467 of 468 | 0 | 0 | 0 | 0 | 96 of 96 | all | 7.85 | 2.1 s | 2.1 s | 4.6 s |

