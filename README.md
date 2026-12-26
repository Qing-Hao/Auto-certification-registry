# Auto certification registry

Drop in a certificate or a resume, and the details are read out for you to check. The team then sees who holds which certification, and who needs to renew soon.

**Status:** working app, tested on made-up files only. Testing with real certificates is the next step.

| Folder | What it holds |
|---|---|
| [`app/`](app/) | The web app: upload page, certification list, server |
| [`reader/`](reader/) | Reads a file and finds the details. Used by both the app and the tests |
| [`benchmark/`](benchmark/) | 96 made-up test files with answer keys, and the comparison of ways to read them |
| [`mockup/`](mockup/) | The first clickable mockup, and the design styles compared |

## The problem

Every provider lays out its certificates differently, and people send them as PDFs, screenshots and phone photos. The reader has to be:

- **Correct**, because a wrong expiry date means a missed renewal.
- **Consistent**, so the same file always gives the same result.
- **Verifiable**, so anyone can see where each value came from.
- **Cheap and fast**, because every upload goes through it.

## How to use it

You need Python 3.14, and keys for [TypeSafe](https://typesafe.ai) (Jev) and OpenAI.

1. Install what it needs:

   ```bash
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and put your keys in it. Git ignores `.env`.

3. Start it from this folder:

   ```bash
   python -m app.server
   ```

   The first start downloads the reference logos (about 68 MB), which can take a minute.

4. Open http://localhost:8000

**Adding a certificate**

1. Drop in one or more PDF, PNG or JPEG files. The page shows each step, and how long it took. Several files are read at the same time, and you can check the first one while the rest are still being read.
2. Check the details against the page, correct them, and add them to the list.
3. If a real certificate is blocked, press "This is a certificate" and fill in the details yourself.

**How files are read** is set by `READ_MODE` in `.env`. Restart the app after a change.

| `READ_MODE` | What happens |
|---|---|
| `jev+llm` (default) | The gates described below. The LLM only sees files Jev is unsure about |
| `llm` | One LLM looks at the page and does everything |
| `compare` | Reads the file both ways, and shows the differences and times side by side |

**The certification list** starts with two answers: which certificates need renewing (expired, or expiring in the next 90 days), and which are still missing because they were only read from a resume. Below that is everything the team has, by certification, by person or by provider. Press an entry to see its details.

The page stays short when the list grows. The top shows 3 or 4 rows of each kind, and **See all** opens the rest in a panel, so the page behind it stays as it was. In the panel, renewals are grouped by month, and one press shows only that month. The list shows 15 lines at a time. A certification with many holders shows 5 names and "and 12 more", with the ones that need attention first. **See all** always has the complete lists.

**Editing saved entries:** open a certification in the list.

- **Edit** or **Remove** changes one person's entry.
- **Edit name, provider or category** changes it for everyone who has it.

**Same or different?** Two certificates count as the same certification when both the name and the provider match. Capitals, spaces and punctuation are ignored. So "Neo4j" and "Neo4j GraphAcademy" are two different ones, until someone joins them by giving both the same provider name. Before saving, the page warns when a certification is already listed under another provider. If one person has the same certification twice, only the certificate that expires last is kept.

**Cost and performance** are at http://localhost:8000/cost. The page is not linked from anywhere, but it is only hidden, not protected: anyone who can open the app and knows the address can see it. It starts with the total cost, how many files needed no correction, the usual time, and how often the LLM was needed. Below that are the details that were corrected most, and the cost per person. Open a person, or **Every file**, to see each file: the time of each step, the tokens, the estimated cost, and which details had to be corrected before saving. The records are in `data/usage.db`. File names are kept for every upload, but a person's name only after the details are saved.

**Adjusting it to your certificates**

| To change | Edit |
|---|---|
| Known certifications, their short codes, categories and descriptions | `reader/catalog.json` |
| The questions Jev answers about the kind of document, and the cut-offs | `reader/jev_questions.json` |
| How Jev picks the name, dates and ID | `reader/pick_questions.json` |
| What the LLM is told | `PROMPT` in `reader/llm.py` |
| Prices for the cost page | `reader/prices.json` |
| Which models are used | `JEV_MODEL` and `OPENAI_MODEL` in `.env` |

Restart the server after a change. To check that nothing else got worse, run the tests in [`benchmark/`](benchmark/).

**Good to know**

- Records and certificates are kept in `data/` on this computer. Git ignores it. Resumes are not kept, only what they list.
- Only this computer can open the page. To let others in, set `HOST=0.0.0.0` in `.env`, and keep it on an internal network, because there is no login.
- To try the files in `benchmark/samples/`, set `TESTING=1` in `.env`. Without it, the LLM rightly refuses them, because they say they are not real certificates.

## How a file is read

```mermaid
flowchart TD
    A[File dropped in] --> G0{Gate 0: code<br/>Right type and size, and can it be opened?}
    G0 -- no --> R[Refused, with the reason]
    G0 -- yes --> O[Free OCR turns the page into text]
    O --> G1{Gate 1: Jev and our cut-offs<br/>Is it a certification?}
    G1 -- clearly not --> B[Blocked, with the reason]
    G1 -- clearly yes --> G2[Gate 2: our code lists the candidates<br/>Jev picks name, certification, dates, ID]
    G1 -- unsure --> G3
    G2 -- sure --> P[Gate 4: the person checks and corrects]
    G2 -- unsure --> G3{Gate 3: small LLM<br/>Its values must be printed on the page}
    G3 -- Jev and the LLM both doubt it --> B
    G3 --> P
    P --> L[(Registry)]
    L -- SSE --> S[Every open page updates]
```

Each step does the work it is best at. Judging what a document *is*, and which value is which, goes to a classifier. Finding and copying exact values goes to code. Whatever is left uncertain goes to a small LLM and then to a person.

### What happens, step by step

1. **Upload.** The page sends the file as a normal request. The server checks its size and its first bytes, not only its name, and gives it to a background worker. With several files, up to four pages are read side by side.
2. **Pages.** PDF pages are turned into pictures. Phone photos are turned the way they were held.
3. **OCR.** RapidOCR runs the open PP-OCRv6 (small) models on our own processor, without a graphics card. One model finds the lines of text and another reads them. If the text comes out badly or sideways, the page is turned and read again.
4. **Candidates.** Our code puts the lines in reading order and lists every possible name, date and ID, and every known certification.
5. **Hiding.** Each ID is replaced by a placeholder such as `[ID1]`. Emails, phone numbers and links are removed.
6. **Jev.** One request asks what kind of document it is, and which candidate is the holder, the issue date, the expiry date, the ID and the certification. Jev answers with a choice and a probability, never with text of its own.
7. **Decision.** Our cut-offs turn the probabilities into read, blocked or unsure. Dates and periods such as "valid for 12 months" are worked out by code.
8. **LLM, only when unsure.** The LLM gets the page picture. Its values count only if they are printed on the page, and it cannot let in a file that Jev doubts.
9. **Person.** The page points at each value it found, and the person confirms or corrects it.
10. **Saving.** The record goes into the database and the file is stored as PDF. If the person already has that certification, the entry is updated instead of added twice. A message over SSE tells every open page to refresh.

With `READ_MODE=llm`, steps 3 to 8 are replaced by one request with the page picture.

## Architecture decisions

**Decided** means agreed. **Proposed** means it is the current plan, but has not been confirmed or tested.

### 1. Split reading into gates (decided)

**Decision:** use several small gates instead of one model that does everything.

**Why:** "Is this a certification?" and "What is the expiry date?" are different problems. A failed exam report has the same name, certification and provider as a real certificate, so rules handle that judgement badly. A date or an ID needs exact copying, where rules are consistent and easy to check.

**How the thinking changed:**

| Option | Why it was not chosen alone |
|---|---|
| LLM reads everything | Easiest to build, but results can vary and are harder to verify |
| OCR and rules only | Cheap and verifiable, but needs too many small rules to tell a certificate from a look-alike |
| **Gates** | Chosen: a model for judgement, rules for exact values |

**Trade-off:** more parts to build and test than a single model call.

### 2. Use Jev for judging and picking (decided, tested on made-up files)

**Decision:** Jev, a classification model from TypeSafe AI, answers questions about the OCR text. It says what kind of document it is, and picks which name, date and ID are the right ones. Our code turns the answers into a decision.

**Why:** it picks from answers we define and cannot write text, so it has nothing to make up. It gives a probability for each answer, which we can set cut-offs on. Its [listed price](https://typesafe.ai/pricing) is very low.

| Option for this gate | Cost per 1,000 files, estimated before testing |
|---|---|
| Jev | about US$0.05 |
| Claude Haiku 5.5 | about US$0.30 |

These are estimates from list prices in December 2026, assuming about 1,100 input tokens per file. Both are small, so fixed answers and speed matter more than the saving.

**Text only:** Jev can also take images, but that is [reported as experimental](https://madewithjev.com/jev-images), so it gets the OCR text. IDs, links, emails and phone numbers are removed first. Names are not.

**Trade-off:** it is an outside service, and poor OCR leads to a poor answer. How long it keeps data must be checked before real certificates are sent.

### 3. Extract the details with OCR and rules (changed after testing)

**Decision:** free OCR reads the page on our own server. Our rules then find each value, with help from a list of known certifications.

**Why:** there is no fee per page, and each value can keep its position on the page, the original text and the rule that found it.

**What testing changed:** rules that look for fixed wording failed on new layouts. Now our code only lists every possible name, date and ID on the page, and Jev picks which one is which. The value is still copied from the page.

**Trade-off:** new certifications are not recognised until they join the list, so a person has to fill them in.

### 4. A person confirms, and "unsure" is never "blocked" (decided)

**Decision:** nothing joins the registry until the person has checked it. A file is blocked only when it is clearly not a certification.

- **Must have:** name, certification name and provider.
- **Nice to have:** credential ID, issue date and expiry date.
- If no expiry date is found, the person enters one or confirms "No expiry".

**Why:** refusing a real certificate is worse than asking one extra question. A missing expiry date could also hide a renewal.

**Changed along the way:** the first plan blocked any file with a must-have missing. That would refuse real certificates that were only hard to read, so those now go to the person.

### 5. A resume is a claim, a certificate is proof (decided)

**Decision:** certifications from a resume are listed but marked "No certificate yet". Dropping in the certificate later updates the same entry.

### 6. Store every file as PDF (decided)

**Decision:** PNG and JPEG files are converted, so storage has one format.

**Detail:** OCR reads the original image, because converting first can blur small text.

### 7. Server-Sent Events for live updates (decided)

**Decision:** use SSE, not WebSocket.

**Why:** updates only travel from the server to the page, and uploads are normal requests. SSE is plain HTTP and browsers reconnect by themselves. The expected load is about 100 connections at most.

**What it needs:** a regular keep-alive signal, no proxy buffering, and a list refresh after reconnecting. These are built in. Behind a proxy it also needs HTTP/2, because older connections allow only about six per browser.

### 8. No login, organised by person (decided)

**Decision:** there is no sign-in. The list can be grouped by certification, person or provider.

**Trade-off:** anyone who can reach the page can see, edit and remove everything, including personal details. Keeping it on an internal network or VPN is proposed for that reason.

### 9. One server and one database (built with SQLite, PostgreSQL proposed)

**Now:** one Python server, one SQLite file and one private folder. Nothing else has to be installed, which makes it easy to test. A restart loses files that were not confirmed yet.

**Proposed for the whole team:** PostgreSQL, with the upload queue in the database.

**Why:** the load is small, so more services would add work without a benefit.

### 10. `gpt-6-luna` as the LLM (decided for now)

**Decision:** Luna reads the files Jev is unsure about. The model is set in `.env`, so it can be changed without touching the code.

**Why:** with only the model changed, Luna, `gpt-6.1-terra` and `gpt-6.2-sol` gave the same accuracy behind Jev, and Luna costs the least.

**Trade-off:** on its own, Luna is less accurate and less steady than Sol. `READ_MODE=llm` uses the same model.

## What the evidence says so far

Each setup was changed only between rounds. The fairest number is always the first run on files that nobody had tuned for.

### One change at a time

These experiments each change a single thing and keep everything else the same: the same 96 made-up files, the same code, the same Jev version and three runs each. The full tables are in [`benchmark/EXPERIMENTS.md`](benchmark/EXPERIMENTS.md).

| What was changed | Options | Right outcome, of 96 | US$ per 1,000 files | Conclusion |
|---|---|---|---|---|
| Who judges the document | Fixed rules | 49 | 0 | Rules blocked 5 files wrongly, Jev none |
| | Jev | 59 to 60 | 0.04 | |
| How the details are found | Fixed rules | 59 to 60 | 0.04 | The biggest improvement of all |
| | **Jev picks from a list** | **93** | 0.08 | |
| Unsure files | Straight to a person | 93 | 0.08 | The LLM solves one more file |
| | **First to an LLM** | **94** | 0.12 | |
| The LLM behind Jev | **`gpt-6-luna`** | **94** | 0.12 | A stronger LLM changes nothing here, because only 10 files reach it |
| | `gpt-6.1-terra` | 94 | 0.47 | |
| | `gpt-6.2-sol` | 94 | 0.86 | |
| The LLM on its own | `gpt-6-luna` | 93 to 94 | 0.42 | Here a stronger LLM does help |
| | `gpt-6.1-terra` | 95 | 3.86 | |
| | `gpt-6.2-sol` | 96 | 7.85 | |
| Jev in front of Sol, or Sol alone | Jev, then Sol | 94 | 0.86 | Sol alone is more accurate, and costs about nine times more |
| | Sol alone | 96 | 7.85 | |

- Sol alone also gave the same result for all 96 files in all three runs. Luna alone did so for 84, and Jev with Luna for 95.
- Luna alone let two wrong files in. No other option in the last four experiments did.
- The two files that Jev with any LLM gets wrong are the washed-out name and the staff spreadsheet described below. In the first case Jev is sure, so the LLM is never asked.
- Jev's questions were improved using these files, so comparisons with an LLM slightly favour Jev.

### The blind test before that

Thirty new made-up files were written by a separate AI agent that was told not to look at the readers. The readers were saved first and then run three times, unchanged. The table shows the first run.

| Setup | Right outcome | Names | Dates and IDs | Real certificates wrongly blocked | Same result in all 3 runs | US$ per 1,000 files |
|---|---|---|---|---|---|---|
| OCR and rules only | 12 of 30 | 6 of 18 | 35 of 66 | 0 | 30 of 30 | 0 |
| **The gates** (Jev picks, small LLM if unsure) | **27 of 30** | 17 of 18 | 66 of 66 | 0 | 27 of 30 | 0.12 |
| LLM only, small (`gpt-6-luna`) | 29 of 30 | 18 of 18 | 66 of 66 | 0 | 21 of 30 | 0.42 |
| LLM only, larger (`gpt-6.1-terra`) | 30 of 30 | 18 of 18 | 66 of 66 | 0 | 29 of 30 | 3.88 |

"Same result" also counts small differences, such as a warning that appears in only one run. Costs use measured tokens and list prices from December 2026. The OpenAI prices come from third-party lists.

**What the gates got wrong:**

1. **The signer was taken for the holder.** Water had washed out the holder's name, and Jev was 98% sure about the only other name on the page. This is the most serious one, and it is not fixed yet.
2. **A finished course was blocked** instead of going to a person. Fixed afterwards.
3. **A staff spreadsheet of certifications** went to a person instead of being blocked. Harmless.
4. **One name was read as "a/I" instead of "a/l".** Fixed afterwards.

The one mistake of the small LLM was accepting a post about somebody else's certification.

### How it got there

| Round | What was learned | What changed |
|---|---|---|
| 1. Rules on their own test files: 30 of 30 | The files and the rules were written together, so the score meant little | A separate agent wrote blind files |
| 2. Rules on 16 blind files: 3 of 16 | OCR had read 53 of 55 values correctly. The wording rules were the weak part | Code lists the candidates, and Jev picks |
| 3. Jev picks on 20 new files with real logos: 18 of 20 | It never let a wrong file in, but it asked a person too often | Cut-offs, a question about news, and an LLM for unsure files |
| 4. The gates on 30 new files: 27 of 30 | See above | Two small fixes, and one open problem |

### Speed

Speed was not a reason to choose the gates, but they are not slower than an LLM.

| Route | Typical time | When the LLM is used |
|---|---|---|
| Jev, then `gpt-6-luna` if unsure | 1.9 seconds | 5.5 seconds, for about one file in ten |
| `gpt-6-luna` only | 1.7 seconds | |
| `gpt-6.1-terra` only | 2.5 seconds | |
| `gpt-6.2-sol` only | 2.1 seconds | |

Almost all of the gates' time is OCR, about 1.7 seconds on four processor cores. Jev itself takes about 0.1 seconds.

**Several files at once.** A page on its own gets every processor core. With several files, up to four pages are read side by side and share the cores, and a page gets them all again when it is the last one. Measured on four cores with the same made-up files:

| Files | One by one | Side by side |
|---|---|---|
| 4, one of them a sideways photo | 8.0 seconds | 8.1 to 8.6 seconds |
| 8, one of them for the LLM | 17.2 seconds | 10.5 to 10.9 seconds |

- **What gets slower:** each file takes longer, because it shares the processor. The first result came after about 3.5 seconds instead of 1.6.
- **What it needs:** up to 2.7 GB of memory while reading four pages, because each one has its own OCR engine.

### What this taught us

- **Fixed wording rules do not carry over to new layouts.** They expect phrases such as "This certifies that".
- **A model that only picks is easy to check.** Every value comes from the page, and the LLM's values are accepted only if they are printed on the page too.
- **But a sure answer can still be wrong.** The washed-out name shows why the person has to confirm, and why a high probability is not proof.
- **Few files need the LLM.** Over all 96 test files, about one in ten was sent to it.
- **The strongest LLM on its own is the most accurate, and simpler.** The gates cost far less, and most pages and IDs stay on our server. Names are still sent to Jev.
- **Change one thing at a time.** The first comparisons mixed the method and the model. Only separate experiments showed that a stronger LLM helps on its own, but not behind Jev.
- **Most logos do not need to be recognised.** The certification list already says who awards what. A free local detector finds the logo when the certification is not on the list, and shows it to the person as a hint.
- **The certification list can repair names, but not IDs.** Look-alike letters in an ID (I, l, 1) are flagged for a person.
- **Text stored inside a PDF cannot be trusted blindly.** Some test PDFs that looked fine gave back broken hyphens in their IDs.
- **Single words are poor block rules.** Workato's certifications are titled "Certificate of Completion", so blocking "completion" would refuse them.
- **Test mistakes happen too.** The LLM first looked worse than it was, because the SPECIMEN stamp on the test files made it block real ones.

All files are made up. Real certificates may behave differently, and that test is still to come.

**Proposed next:** check every name against the staff list. A signer is normally not on it, so the washed-out name would have been caught. It would also repair small spelling mistakes.

## Open questions

- Does a course completion count as a certification? For now it goes to a person.
- How long does Jev keep the text it is sent, and is that acceptable?
- How well does all this work on real certificates?
