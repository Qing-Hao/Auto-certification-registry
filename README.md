# Auto certification registry

Drop in a certificate or a resume, and the details are read out for you to check. The team then sees who holds which certification, and who needs to renew soon.

**Status:** design stage. The clickable mockup exists, and the ways of reading files have been tested on made-up files. The server is not built yet.

| Folder | What it holds |
|---|---|
| [`mockup/`](mockup/) | Clickable mockup with made-up data (`index.html`) and the design styles compared (`styles.html`) |
| [`benchmark/`](benchmark/) | 96 made-up test files with answer keys, and the readers that were compared on them |

## The problem

Every provider lays out its certificates differently, and people send them as PDFs, screenshots and phone photos. The reader has to be:

- **Correct**, because a wrong expiry date means a missed renewal.
- **Consistent**, so the same file always gives the same result.
- **Verifiable**, so anyone can see where each value came from.
- **Cheap and fast**, because every upload goes through it.

## How a file is read

```mermaid
flowchart TD
    A[File dropped in] --> G0{Gate 0: code<br/>Right type, readable, not a duplicate?}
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

### 2. Use Jev for the "is it a certification?" gate (decided, tested on made-up files)

**Decision:** Jev, a classification model from TypeSafe AI, answers a few yes/no questions about the OCR text. Our code turns the answers into pass, block or ask a person.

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

**Detail (proposed):** OCR reads the original image, because converting first can blur small text.

### 7. Server-Sent Events for live updates (decided)

**Decision:** use SSE, not WebSocket.

**Why:** updates only travel from the server to the page, and uploads are normal requests. SSE is plain HTTP and browsers reconnect by themselves. The expected load is about 100 connections at most.

**What it needs (proposed):** HTTP/2, a regular keep-alive signal, no proxy buffering, and a list refresh after reconnecting.

### 8. No login, organised by person (decided)

**Decision:** there is no sign-in. Records are grouped under each person.

**Trade-off:** anyone who can reach the page can see everything, including personal details. Keeping it on an internal network or VPN is proposed for that reason.

### 9. One server and one database (proposed)

**Plan:** a Python server, PostgreSQL and a private file folder. Uploads wait in a queue in the database, so a restart does not lose them.

**Why:** the load is small, so more services would add work without a benefit.

## What the evidence says so far

Each setup was changed only between rounds. The fairest number is always the first run on files that nobody had tuned for.

### The final test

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

### What this taught us

- **Fixed wording rules do not carry over to new layouts.** They expect phrases such as "This certifies that".
- **A model that only picks is easy to check.** Every value comes from the page, and the LLM's values are accepted only if they are printed on the page too.
- **But a sure answer can still be wrong.** The washed-out name shows why the person has to confirm, and why a high probability is not proof.
- **Few files need the LLM.** Over all 96 test files, about one in ten was sent to it.
- **The larger LLM is the most accurate, and simpler.** The gates cost about 30 times less, and most pages and IDs stay on our server. Names are still sent to Jev.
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
