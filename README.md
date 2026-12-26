# Auto certification registry

Drop in a certificate or a resume, and the details are read out for you to check. The team then sees who holds which certification, and who needs to renew soon.

**Status:** design stage. The clickable mockup exists, and the ways of reading files have been tested on made-up files. The server is not built yet.

| Folder | What it holds |
|---|---|
| [`mockup/`](mockup/) | Clickable mockup with made-up data (`index.html`) and the design styles compared (`styles.html`) |
| [`benchmark/`](benchmark/) | 66 made-up test files with answer keys, and the readers that were compared on them |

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

Three sets of made-up files were each read by five setups:

- **First set** (30 files): written together with the rules, so the rules score too well on it.
- **Blind set** (16 files): written by a separate AI agent that was told not to look at the rules. It was then used while building "Jev picks", so it is only blind for the rules.
- **Logo set** (20 files): written by another separate agent, with real provider logos. "Jev picks" was finished and saved before it was run on this set.

| Setup | First set | Blind set | Logo set | Wrong files let in | Real ones blocked | US$ per 1,000 files |
|---|---|---|---|---|---|---|
| Rules only | 30 of 30 | 3 of 16 | 4 of 20 | 0 | 4 | 0 |
| Jev decides the type, rules find the details | 21 of 30 | 4 of 16 | 6 of 20 | 0 | 0 | 0.03 |
| **Jev picks** (code lists candidates, Jev chooses) | 21 of 30 | 14 of 16 | 18 of 20 | 0 | 0 | 0.07 |
| LLM only, small (`gpt-6-luna`) | 30 of 30 | 16 of 16 | 19 of 20 | 1 | 0 | 0.41 |
| LLM only, larger (`gpt-6.1-terra`) | 30 of 30 | 16 of 16 | 20 of 20 | 0 | 0 | 3.80 |

The numbers are files with the right outcome in the first of several runs. Costs use measured tokens and list prices from December 2026. The OpenAI prices come from third-party lists.

**A correction made along the way:** the LLM first scored 13 of 20 on the logo set. It was blocking real certificates because of their SPECIMEN stamp, and it had not been given the certification list that the other setups use. Its instructions were fixed after seeing that result, so its logo score is slightly favoured.

What this taught us:

- **OCR is not the problem.** In the blind set, the correct name, certification, provider and ID were in the OCR text 53 times out of 55.
- **Fixed wording rules do not carry over to new layouts.** They expect phrases such as "This certifies that". A page saying "Candidate" or "Congratulations to" defeats them.
- **Letting Jev pick fixes most of that.** Every value still comes from the page. On the logo set it got every certification, provider, date and ID right, and 13 of 15 names.
- **When "Jev picks" is wrong about the outcome, it asks a person.** It never blocked a real certificate or let a wrong file in. Its weak spots are cut-offs that are too strict, and two names with small mistakes that nobody was warned about.
- **The LLM is more accurate and simpler, at about six times the price.** Even so, 1,000 files cost less than one US dollar with the small model. It needs the page image, so names and IDs leave the server.
- **Most logos do not need to be recognised.** The certification list already says who awards what, so all 16 providers were found, including those shown only as a logo.
- **Logos can be recognised for free when needed.** A local detector found the provider's symbol in all 12 logo-set files that show one, with no wrong matches. The test pages use the same published artwork it compares against, so real certificates may be harder. It has no Workato logo and is not connected to the readers yet.
- **A perfect score on your own test files means little.** The first set alone would have led to the wrong decision.
- **The certification list can repair names, but not IDs.** Look-alike letters in an ID (I, l, 1) are flagged for a person.
- **Text stored inside a PDF cannot be trusted blindly.** Some test PDFs that looked fine gave back broken hyphens in their IDs.
- **Single words are poor block rules.** Workato's certifications are titled "Certificate of Completion", so blocking "completion" would refuse them.

All files are made up. Real certificates may behave differently, and that test is still to come.

**Proposed because of this:** "Jev picks" reads every file, and only the files it is unsure about go to the small LLM. The person still confirms everything.

## Open questions

- Does a course completion count as a certification? For now it goes to a person.
- How long does Jev keep the text it is sent, and is that acceptable?
- How well does all this work on real certificates?
