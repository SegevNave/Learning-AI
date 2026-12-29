# Reference: output JSON and strength rules

Source of truth: `06-final-project/src/answer.py`, `verify.py`, `strength.py`, and `06-final-project/README.md`. If this file disagrees with the code, the code wins.

## Top level

| Field | Meaning |
|---|---|
| `model`, `effort` | Model and effort used for the run (from `src/config.py`) |
| `input` | The input questionnaire path |
| `created` | Run timestamp, `YYYYMMDD-HHMMSS` |
| `results` | One object per question, in input order |

## Per question (`results[]`)

| Field | Meaning |
|---|---|
| `id`, `question` | From the input file. Only the question text is sent to the model. |
| `understanding` | How the model read the question |
| `answer` | The drafted answer. Replaced by "No source found – needs human review" when strength is `none`, or by "Error – needs human review" on an error. |
| `claims` | The answer split into claims (see below). Empty when strength is `none`. |
| `claims_discarded` | Draft claims dropped because none of their quotes could be verified |
| `gaps` | Gaps the model listed, followed by gaps added by code checks ("Automated check …") |
| `warnings` | Consistency warnings between what the model said about the past questionnaire and what it cited. They never change the answer or the strength. |
| `strength` | `strong`, `medium`, `weak`, `none` or `error` |
| `model_no_source_found` | The model itself said the sources have no relevant material |
| `error` | API error, refusal, cut-off or schema failure; `null` otherwise |
| `usage` | Tokens: `input_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`, `output_tokens` |

## Per claim (`claims[]`)

| Field | Meaning |
|---|---|
| `text` | The claim |
| `strength`, `reason` | This claim's strength and the rule that produced it |
| `past_questionnaire_check` | The model's comparison with the past questionnaire: `related_question`, `relation`, `note` |
| `supporting`, `contradicting` | Citations (see below) |

## Per citation (`supporting[]`, `contradicting[]`)

| Field | Meaning |
|---|---|
| `document`, `location`, `quote` | What was cited: file name, section number/heading or question ID, and the exact quote |
| `found` | The quote appears word for word in the document. **Only citations with `found: true` count for strength.** |
| `in_location` | It also appears inside the cited section or question |
| `problem` | Why a check failed (not found, wrong location, unknown document, empty quote) |
| `punctuation_trimmed` | Found only after ignoring one final `.` `,` `;` or `:` |
| `citation_corrected` | The quote was not in the cited document but appears exactly once elsewhere, so the citation was moved there |
| `original_document`, `original_location` | The citation as the model gave it, before correction |

Matching ignores only whitespace, Markdown `**` and backticks, table pipes, and curly-quote/dash styles. Capital letters and other punctuation must match.

## Strength rules

A source is a distinct document: two quotes from one policy are one source, and the whole past questionnaire is one source.

Per claim:

- **none:** no verified supporting source.
- **strong:** at least 2 sources, no verified contradiction.
- **medium:** exactly one source (a policy or the past questionnaire), no contradiction; or supported by policies and contradicted only by a questionnaire older than all of those policies.
- **weak:** contradicted by a policy, or any other contradiction.

Per answer:

- The answer gets its weakest claim's strength.
- A claim with no verified source inside an answer that has other sourced claims counts as **weak** (the answer is kept, but flagged).
- If no claim has a verified source, or the model said no source was found, the answer is **none** and the draft is discarded.

To explain a specific rating, find the weakest claim in `claims` and quote its `reason`, plus any citation where `found` is false or `citation_corrected` is true.
