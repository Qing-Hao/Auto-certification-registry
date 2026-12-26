# Auto certification registry

Drop in a certificate or a resume, and the details are read out for you to check. The team then sees who holds which certification, and who needs to renew soon.

**Status:** design stage. The clickable mockup and the reading test exist. The Jev and LLM parts of the test have not been run yet, and the server is not built.

| Folder | What it holds |
|---|---|
| [`mockup/`](mockup/) | Clickable mockup with made-up data (`index.html`) and the design styles compared (`styles.html`) |
| [`benchmark/`](benchmark/) | 46 made-up test files with answer keys, and three readers to compare: rules only, Jev then rules, and LLM only |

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

**Text only:** Jev can also take images, but that is [reported as experimental](https://madewithjev.com/jev-images), so it gets the OCR text. IDs, links, emails and phone numbers are removed first. Names are not.

**Trade-off:** it is an outside service, and poor OCR leads to a poor answer. How long it keeps data must be checked before real certificates are sent.

### 3. Extract the details with OCR and rules (decided, under review after the blind test)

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

Two sets of made-up files were read with free OCR and rules only. The first set was written together with the rules. The second, the blind set, was written by a separate AI agent that was told not to look at the rules. The rules were saved before it arrived and run on it once, unchanged.

| Rules only | First set (30 files) | Blind set (16 files) |
|---|---|---|
| Right outcome (read, needs help, block) | 30 | 3 |
| Names found | 23 of 23 | 3 of 12 |
| Certifications right | 27 of 27 | 14 of 18 |
| Issue dates right | 27 of 27 | 7 of 15 |
| Expiry dates right | 27 of 27 | 10 of 15 |
| IDs right | 25 of 27 | 10 of 15 |
| Certificates or resumes wrongly blocked | 0 | 1 |
| Non-certifications let in as read | 0 | 0 |

What this taught us:

- **OCR is not the problem.** In the blind set, the correct name, certification, provider and ID were in the OCR text 53 times out of 55. The other two were one page where text from two columns got mixed.
- **Fixed wording rules do not carry over to new layouts.** They expect phrases such as "This certifies that". A page saying "Candidate" or "Congratulations to" defeats them.
- **They mostly fail safely.** Unfamiliar pages went to a person instead of being accepted with wrong values. The exceptions were two resumes, where certifications still planned or only mentioned were counted as held, and one certificate whose date and ID were left empty without a warning.
- **A perfect score on your own test files means little.** The first set alone would have led to the wrong decision.
- **The certification list can repair names, but not IDs.** "Automation Pro Il" can be matched to "Automation Pro II". An ID has nothing to be matched against, so look-alike letters (I, l, 1) are flagged for a person.
- **Text stored inside a PDF cannot be trusted blindly.** Some test PDFs that looked fine gave back broken hyphens in their IDs. The page as seen has to be the reference.
- **Single words are poor block rules.** Workato's certifications are titled "Certificate of Completion", so blocking "completion" would refuse them.

Both sets are made up, and real certificates may behave differently.

**Under review because of this:** decision 3. OCR stays, but wording rules alone are too weak to find the details. The proposal is that code collects every possible name, date and ID on the page, and Jev only picks which one is which. The value would still be copied from the page, so it stays verifiable.

## How the design will be tested (proposed)

The same files go through three setups: rules only, Jev then rules, and LLM only. They are compared on:

- real certificates wrongly blocked, and wrong files let through
- how often each detail is correct
- whether three runs give the same answer
- cost and time per file

These files can show weak points, but they are too few to set final cut-offs. That needs real certificates.

## Open questions

- Does a course completion count as a certification? For now it goes to a person.
- How long does Jev keep the text it is sent, and is that acceptable?
- How well does all this work on real certificates?
