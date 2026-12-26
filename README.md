# Auto certification registry

Drop in a certificate or a resume, and the details are read out for you to check. The team then sees who holds which certification, and who needs to renew soon.

**Status:** design stage. The clickable mockup and the reading test set exist. The reader and the server are not built yet.

| Folder | What it holds |
|---|---|
| [`mockup/`](mockup/) | Clickable mockup with made-up data (`index.html`) and the design styles compared (`styles.html`) |
| [`benchmark/`](benchmark/) | 30 made-up test files with an answer key, for comparing ways to read them |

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
    G1 -- clearly yes --> G2[Gate 2: our rules<br/>Find name, certification, provider, dates, ID]
    G1 -- unsure --> P
    G2 --> P[Gate 3: the person checks and corrects]
    P --> L[(Registry)]
    L -- SSE --> S[Every open page updates]
```

Each step does the work it is best at. Judging what a document *is* goes to a classifier. Copying exact values goes to rules. Anything uncertain goes to a person.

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

### 2. Use Jev for the "is it a certification?" gate (decided, not yet tested)

**Decision:** Jev, a classification model from TypeSafe AI, answers a few yes/no questions about the OCR text. Our code turns the answers into pass, block or ask a person.

**Why:** it picks from answers we define and cannot write text, so it has nothing to make up. It gives a probability for each answer, which we can set cut-offs on. Its [listed price](https://typesafe.ai/pricing) is very low.

| Option for this gate | Estimated cost per 1,000 files |
|---|---|
| Jev | about US$0.05 |
| Claude Haiku 5.5 | about US$0.30 |

These are estimates from list prices in December 2026, assuming about 1,100 input tokens per file. Both are small, so fixed answers and speed matter more than the saving.

**Trade-off:** it is an outside service, and it only sees the OCR text, so poor OCR leads to a poor answer. How long it keeps data must be checked before real certificates are sent.

### 3. Extract the details with OCR and rules (decided)

**Decision:** free OCR reads the page on our own server. Our rules then find each value, with help from a list of known certifications.

**Why:** there is no fee per page, and each value can keep its position on the page, the original text and the rule that found it.

**Trade-off:** new certifications are not recognised until they join the list, and rules need upkeep as providers change their layouts.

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

Free OCR was run once over the 30 test files. This only checks whether the right characters come out. It does not test picking out which text is the name or the date, and dates were not checked.

| Result | Files |
|---|---|
| Every name, certification, provider and ID read correctly | 23 |
| Look-alike letters mixed up (I, l and 1) | 4 |
| Read correctly, but the lines came out in reverse order | 1 |
| Only an exam code is printed, so a list of codes is needed | 2 |

What this taught us:

- **The certification list can repair names, but not IDs.** "Automation Pro Il" can be matched to "Automation Pro II". An ID has nothing to be matched against, so a person must check it.
- **Text stored inside a PDF cannot be trusted blindly.** While building the test set, some PDFs that looked fine gave back broken hyphens in their IDs. The page as seen has to be the reference.
- **Single words are poor block rules.** Workato's certifications are titled "Certificate of Completion", so blocking the word "completion" would refuse them.

The test files are made up, and real certificates will probably be harder.

## How the design will be tested (proposed)

The same files go through three setups: rules only, Jev then rules, and LLM only. They are compared on:

- real certificates wrongly blocked, and wrong files let through
- how often each detail is correct
- whether three runs give the same answer
- cost and time per file

Thirty files can show weak points, but they are too few to set final cut-offs. That needs real certificates.

## Open questions

- Does a course completion count as a certification?
- How long does Jev keep the text it is sent, and is that acceptable?
- How well does all this work on real certificates?
