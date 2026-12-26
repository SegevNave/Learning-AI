# Case study: Security Questionnaire Assistant

Dec 26, 2026 · @שגב

## Summary

I built an LLM assistant that drafts answers to customer security questionnaires from a company’s own policies, and an evaluation that measures how well it does. Over eight versions, the evaluation kept showing me that the obvious fix was not the real one: a score that rose by about 65% came partly from the model leaving facts out, a version that looked worse was within run-to-run noise, and a retrieval system with 98% recall did not fix a problem I had blamed on retrieval.

The product, its controls and the evaluation are mine in design and decisions. The code was written with Claude Code, which I directed version by version.

## The problem and the product

B2B software companies get long security questionnaires from customers before every deal. At SuperFiction, a fictional 150-person company that deploys chatbots for businesses, I estimated each one at 18–45 hours of a security lead’s time, mostly spent finding the answer in policies and in questionnaires answered before. The main metric in my product doc was cutting that to 4–9 hours, with a guardrail of at most one wrong answer marked “strong” per 100.

The assistant reads an Excel file with only two columns, ID and Question, and writes back an Excel file with, for each question:

- how it understood the question;
- a draft answer;
- the sources, with exact quotes;
- a strength rating (strong, medium, weak or none), shown as a colour;
- the gaps and weak points the reviewer should check.

The design rests on one principle: the model drafts, and code checks. Only one step calls the model. Everything that decides whether an answer can be trusted is code:

- **Quote verification:** every quote must appear word for word in the cited document and section. Version 1.5 added correction when the quote is in a different document.
- **Strength formula:** computed only from verified citations. Strong needs at least two independent sources and no contradiction. One source, or a newer policy contradicting an older questionnaire, is medium. A contradiction from a policy is weak. The answer’s strength is that of its weakest claim.
- **No-source rule:** if no quote can be verified, the draft is thrown away and the row says “No source found – needs human review”.
- **Input check:** a file with any column besides ID and Question is refused, so the product can never see an answer key.

## How I measured

I wrote 25 evaluation questions before the product answered any of them. For each I defined the expected facts, the expected sources, any text that must not appear (an outdated figure, for example), and the expected strength under the formula. Each question tests one trap: no trap, an outdated source, an internal reference (“these systems”), customer wording that differs from the policy, two sources to combine, or no source at all.

A scoring script compares every run with that answer key:

| Measure | What it checks | How |
| --- | --- | --- |
| Strength matches | The product gave the expected strength | Code |
| Over-strong | Higher strength than expected: the dangerous error, because the reviewer trusts it | Code |
| Under-strong | Lower strength than expected: costs review time | Code |
| Forbidden text | An outdated or wrong fact appears | Code |
| Required facts | How many of the expected facts the answer states (62 in the final key) | LLM judge |
| Extra claims | Claims not in the answer key, on the same topic or another | LLM judge |
| Retrieval recall (v2) | Whether the expected sources reached the model at all | Code |

The judge sees only the fact and the answer, not the sources, and every decision is saved so I can check it by hand. From version 1.3 each version ran at least 3 times, and 5 times from version 2.0, because the same system scores differently on each run.

## Version by version

Each version answered a problem the previous one exposed. Numbers are as measured at the time; the answer key itself changed during the project, so later figures use the final key.

### 1.0 – Baseline: every source in the prompt

**Result:** 14 of 25 strengths matched. All 110 quotes verified, at about 3 cents a run.

**Problems found:** answers added claims nobody asked for, and each one could only lower the strength. A flag for “matches the question’s wording” was unreliable. Different wording was treated as a contradiction. And because I sent the question’s number, the model matched it to the same number in the old questionnaire. The evaluation also found an error in my own key.

### 1.1 – Answer only what is asked

**Hypothesis:** the mismatches come from the prompt, not the model.

**Change:** send only the question text; “answer only what the question asks”; a written definition of contradiction; one quote per source per claim; drop the wording rule from the formula.

**Result:** 21 of 25, and 23 after I fixed two entries in the key. It looked like the project’s biggest win.

### 1.2 – Force the check against the old questionnaire

**Problem:** the model cited the policy but missed the old questionnaire saying the same thing, so answers lost their second source. The prompt already said “cite every document that supports it”.

**Hypothesis:** an instruction can be skipped, but a required field cannot. Placed before the citations, it makes the model check first.

**Change:** a required `past_questionnaire_check` field per claim, plus a code warning when the field and the citations disagree.

**Result:** the target question was fixed, but the total stayed at 23. Two new problems appeared. One answer dropped a fact and its strength went **up**. In another, the model saw that the old answer had a broader scope, and still did not mark it as a contradiction.

### 1.3 – Measure what is missing, and run more than once

**Hypothesis:** strength alone rewards leaving facts out, and one run is not enough to compare versions.

**Change:** an LLM judge that checks each required fact; a three-way relation (same, different, not mentioned) with a second warning; 3 runs per version.

**Result:** this changed the story. Since 1.1, about 9 of 56 required facts were missing in every run. Version 1.0 had missed only 1. **Part of the jump from 14 to 23 came from the model saying less.**

### 1.4 – Answer completely, but only on topic

**Change:** “answer what the question asks, completely, including the conditions, limits, exceptions and controls that belong to it; do not add other topics.” I also reviewed the product’s answers against the policies and updated the key, deciding fact by fact what an answer should contain.

**Result:** most missing facts came back. Strength fell slightly, because the restored facts often had only one source, and that is a correct medium.

### 1.5 and 1.6 – Better measurement, and a lesson about noise

**Change in 1.5:** a narrower completeness rule; correction of citations to the wrong document; over-strong and under-strong counted separately; an extra-claims check; a test of a stronger judge. Sonnet was right in all 10 cases where it disagreed with Haiku, so 1.6 moved the judge to Sonnet and reverted the narrower rule.

**Result:** 1.6 used exactly the 1.4 prompt, yet the six runs of the two scored anywhere from 20 to 24. **Three runs could not detect a difference of two matches.** The “regression” I had blamed on 1.5’s rule was inside that band. What was stable: three questions came out over-strong in every run. Two left out a fact with a single source, and one missed a difference in scope.

### 2.0 – Find sources as a separate step

**Hypothesis:** the model misses sources because it looks for them while writing. Finding sources should be its own step.

**Change:** step 1 writes the answer and its claims without citations. Step 2 retrieves the 8 most similar of 137 chunks for each claim, using a local embedding model, and a separate call picks the quotes. Code checks are unchanged.

**Result (5 runs against 5):** strength did not change (21.2 against 20.8). Required facts rose by 3, which is beyond noise, but extra claims nearly doubled and cost rose 46%. Retrieval recall was 98%. The source was almost always in front of the model, so **retrieval was mostly not the bottleneck**.

### Four experiments on 2.0

| Experiment | Hypothesis | Result |
| --- | --- | --- |
| Question-only retrieval (offline, free) | Searching by the question would find what the claims miss | 84% recall against 98%; it failed on questions that ask about two topics. The missing fact’s section was already among the chunks retrieved for the claims |
| Higher effort | The remaining errors are judgement, and more reasoning helps | No quality gain; 40% more cost and 34% more time |
| Completeness check (2.1) | A step that asks “what is in these chunks that the answer left out?” will catch omissions | Fixed the omission in every run, but added 99 claims across 5 runs, most of them rules nobody asked about |
| Sonnet for the hard questions | A stronger model judges better | Writing with Sonnet found every required fact, but added about 9 off-topic claims a run. Sonnet for source-finding alone changed nothing. Even Sonnet read the scope difference as agreement |

The last experiment also corrected me: the 98% recall was measured per question. For one claim the relevant old answer was never retrieved, so no model could have cited it.

## What I learned

- **One metric misleads.** Strength alone rose from 14 to 23 while the answers got less complete. Only adding a second measure, required facts, showed the trade.
- **Measure the noise before the difference.** An identical system scored 20 to 24 across six runs. I read too much into one- and two-point differences until I saw that.
- **An instruction is not a control.** “Cite every source” was in the prompt from the start and was skipped. A required field and a check in code worked better, and a check that compares the model’s statement with its citations works on real questionnaires too, with no answer key.
- **Measure at the right level.** Retrieval recall per question was 98%, and still hid a claim whose source never reached the model.
- **The answer key is a product decision.** The evaluation found errors in my key three times. Deciding what a complete answer is, fact by fact, was the hardest part of the project. Updating the key after seeing the product’s answers also carries a risk: it can fit the evaluation to the product.
- **Completeness and over-answering pull against each other.** Every change that brought back missing facts also added facts nobody asked for, including a stronger model. This is a judgement about scope, not a bug to fix.
- **Some cases should be surfaced, not resolved.** An old answer that promised more than the current policy reads as agreement even to the strongest model I tried. The product should flag such cases to the reviewer.
- **Experiment cost is not product cost.** Even with Sonnet, a 25-question run costs about a dollar, against hours of a security lead’s time. What limited me was the budget for experiments, not the economics of the product.

## Where it stands and what I would do next

Version 1.6 is the main version. It drafts complete answers for most questions and verifies every quote. It still gives about 2–3 over-strong answers per 25 questions, far from my guardrail of 1 in 100, so today it is a drafting aid that needs a full human review, not a system to trust on green.

Next steps, in order:

1. **Show the consistency warnings in the Excel output.** They exist only in the JSON today, so the security lead never sees them.
2. **Flag borderline cases to the reviewer** instead of resolving them, starting with old answers that promise more than the current policy.
3. **Retrieve with the question and the claim together**, and test it offline first, as the free retrieval experiment did.
4. **Grow the evaluation with questions whose key is written before the product sees them**, and keep some of them aside, to check for overfitting.
5. **Compare versions over 5–10 runs**, and report a change only when it is beyond the noise.
