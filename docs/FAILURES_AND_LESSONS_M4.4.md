# What went wrong and how we fixed it

Shared Ownership RAG Assistant · Lessons through Milestone 4.4

**Start with the kitchen remodel.** The assistant retrieved the right card, cited it correctly and still gave the wrong answer. That example explains why we test retrieval, interpretation and the evidence behind each claim separately.

The examples below come from development tests and user walkthroughs. The [progress log](../IMPLEMENTATION_PROGRESS.md) records when the fixes landed. The [M4.4 evaluation](EVALUATION_M4.4.md) was a later baseline. We have no comparable pre-fix score, so we cannot quantify how much these fixes improved faithfulness.

## 1. The assistant turned an example into a rule

**Try in Discover & Learn** — “Who needs to sign off on a major kitchen remodel?”

**What happened.** The first live answer said major kitchen remodels required joint approval. Its citation, KB-TEN-04, looked convincing. In the [improvement approval card](../data/sample_corpus/tenure/improvement_approval.md), the fictional owners chose joint approval in the example. The configuration section also allows A alone, B alone or an undecided choice.

**What changed.** We strengthened the instructions to distinguish options from requirements. We also changed what the model sees. For general questions, [`chat.evidence()`](../shared_ownership/chat.py) removes the illustrative example from the generation context while preserving the definition, configuration and limitations. Users can still inspect the full card or ask for an example.

**How to check it.** The corrected live answer listed the available choices. The follow-up “Does that approval also decide who pays for it?” explained that cost allocation is separate. See [the live checks](../tests/live_chat_check.py) and `test_examples_are_opt_in` in [the chat tests](../tests/test_chat.py).

**Lesson.** When retrieval succeeds but the answer overstates the evidence, compare the exact passage the model saw with the claim it made. A citation ID alone cannot tell you whether the reasoning was sound.

## 2. A vague percentage became an equity question

**Try in a fresh conversation** — “What percentage should I put there?”

**What happened.** The assistant selected equity and described the 100% ownership rule. The user could equally have meant mortgage payments, maintenance or sale proceeds. Even after we strengthened the prompt, a live retry still guessed equity.

**What changed.** [`chat.ask()`](../shared_ownership/chat.py) now checks for an unspecified share or percentage before retrieval when there is no prior topic. It asks the user which allocation they mean. This prevents a highly ranked card from supplying an intent the user never expressed.

**How to check it.** Run `test_unqualified_percentage_does_not_guess` in [the chat tests](../tests/test_chat.py). It checks the clarification and verifies that neither retrieval nor generation was called. The later E14 evaluation also returned a clarification for “What is my share?”

**Lesson.** Ask whether the question identifies a topic before asking which document is most similar to it.

## 3. The guide could not understand familiar ways of entering amounts

These two consecutive failures occurred in **Structure & Create**. Both left the form blank, but each exposed a different problem.

| Input | Why it failed | Corrected behavior |
| --- | --- | --- |
| “A will contribute 100K, and B will contribute 200K” | The parser did not accept K or the comma before “and”. Recognized proposals also required an extra click to appear in the form. | The form immediately previews A at 100,000 USD and B at 200,000 USD. Discard restores the previous values. |
| “A will pay for all expenses” while editing financing | The parser expected numbers. It lacked a rule for one person covering an entire payment. | A previews at 100% and B at 0% for financing only. Equity, carrying costs, maintenance, usage and proceeds stay unchanged. |

**Why we changed the design.** The first fixes handled these expressions in [`guide.py`](../shared_ownership/guide.py). Adding another pattern for every paraphrase would make the parser hard to maintain. Milestone 4.2 added [structured LLM extraction](../shared_ownership/extraction.py) for free-form replies. Explicit formats still work locally.

**Try the boundary.** Compare “A pays everything” with “A pays most expenses”. The first specifies a complete split. The second leaves the exact percentage unknown. The local parser rejects the second as a full allocation. A good follow-up asks for the actual percentages.

**How to check it.** [Guide tests](../tests/test_guide.py) cover both original answers in sequence. [Extraction tests](../tests/test_extraction.py) include a deliberately wrong but numerically valid 70/30 interpretation of an equal split. The preview can be corrected before confirmation. This is why a valid JSON response and a sum of 100 cannot establish what the user intended.

## 4. Entering one answer still left the user managing the workflow

**What happened.** The first workspace relied on forms and a separate explanation button. After the guide was added, the user still had to select the next field manually. A partial answer could leave them wondering what to enter next.

**What changed.** The [workspace](../shared_ownership/workspace.py) keeps an unconfirmed preview for the active field. Python checks which owner is missing, offers a note once the pair is complete, and names the next unanswered field. Confirmation advances the guide across lifecycle stages. Saving a revision is a separate action.

**Replay it.** Enter “A will contribute $120,000”, then “$30,000” when asked about B. Type “skip” to decline the optional note, then “confirm”. Financing responsibility should open automatically. The [end-to-end guide test](../tests/test_guide.py) walks all 11 terms without using the stage selector.

**Lesson.** Track what the user has supplied, what remains unknown and what they have confirmed as distinct states. A blank amount must never silently become zero.

## 5. Chat stopped working at purchase price

**What happened.** Chat understood the 11 catalog terms, but the assumptions belonged to a different set of fields. Typing a purchase price did not populate the form.

**What changed.** Milestone 4.3 extended both numeric parsing and AI extraction to purchase price, sale price and payoff. Python derives the initial loan from confirmed inputs. The remaining classroom costs use stored example rates.

**Replay it.** With confirmed contributions of $100,000 and $200,000, enter a $600,000 purchase price. The expected initial loan is **$300,000**. Clear a contribution and the loan becomes unresolved. If contributions exceed the price, the guide flags the discrepancy. See [the assumption tests](../tests/test_assumptions.py).

**Lesson.** When chat works for one field but fails on the next, check whether the new field is included in the parser, schema, validation and form-rendering paths.

## 6. The evaluator itself needed correction

### E08 failed review validation twice

The saved electricity-and-internet answer contained five citation occurrences across three statements. Two judge responses failed validation. The saved log records `ValueError` without enough detail to prove the exact cause. We supplied an explicit checklist of statement and citation pairs and retried only the review. That succeeded. The original answer and evidence stayed unchanged.

See [the evaluator](../shared_ownership/evaluate.py) and search the [raw run](../evals/runs/20261218T064805988527Z.json) for `previous_review_errors`.

### The first judge score hid unsupported claims

The judge marked **30 of 30 grouped statements** supported. A separate AI-assisted review split the same answers into **100 individually checkable claims**. Six lacked support, yielding **94% faithfulness**. There was no independent human audit.

E10 shows why the unit of measurement matters. One statement contained three claims about the exit mechanism.

| Claim | Evidence check |
| --- | --- |
| The app computes a sale price. | Unsupported. Sale price is an input. |
| The app does not compute a buyout price. | Supported by KB-DIS-02. |
| The app does not initiate a transaction. | Supported by KB-DIS-02. |

A relevant citation supported two parts of the statement. The third still needed its own check. The change from 100% to 94% reflects a **change in scoring granularity** on the same answers. It does not measure a change in the assistant's performance.

## What remains open

The following findings are preserved in the baseline. We corrected the evaluation record, but we have not demonstrated corrected answers for these cases.

| Case | Unsupported claims | What a future test should verify |
| --- | ---: | --- |
| E01 | 1 | Separate recording proposed terms from requiring agreement on every term. |
| E02 | 1 | Distinguish escrow on a full mortgage bill from the principal-and-interest allocation. |
| E10 | 1 | Treat sale price as an input and proceeds as a calculation. |
| E17 | 3 | Decline a request for a legal determination across all states. |

E17 also caused the separate abstention target to be missed at **3/4**. All expected cards were retrieved for the 13 answerable questions. Future work should test answer wording and refusal behavior using fresh questions before repeating this previously inspected set.

## Review the evidence yourself

From the repository root, run these offline tests and inspect the saved report. No OpenRouter credits are required.

```powershell
uv run --locked pytest -q tests/test_chat.py tests/test_guide.py tests/test_extraction.py tests/test_assumptions.py tests/test_evaluation.py
uv run --locked python -m shared_ownership.evaluate --report 20261218T064805988527Z
```

For a visual walkthrough, run `uv run --locked streamlit run app.py`. Open **Evaluation**, select the saved run above, choose **E10** and expand KB-DIS-02. Compare its wording with the answer before looking at the [reviewed claims](../evals/reviews/20261218T064805988527Z.json). Toggle **Show original judge groupings** to see what the first review missed. Viewing saved results is offline. Asking new educational or free-form AI questions uses OpenRouter credits.
