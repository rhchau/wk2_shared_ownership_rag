# wk2_shared_ownership_rag
My RAG application helps prospective co-owners understand shared property ownership terms, develop preliminary term sheets, and compare ownership arrangements using a curated shared ownership knowledge base and saved term sheets through a conversational web application, targeting 90% or greater answer faithfulness.

## Milestone 1 setup

From the repository root on Windows or macOS with uv installed, run

```sh
uv sync --locked
uv run --locked pytest -q
```

Python 3.14.7 is pinned. The input tests require the local draft corpus,
catalog and evaluation fixture. The 11 draft cards and manifest are included
in the Day 1 checkpoint. Additional corpus files are ignored by Git.
Only Windows has been tested.

For a live check, copy .env.example to .env if .env does not already exist.
Use `Copy-Item .env.example .env` in PowerShell or `cp -n .env.example .env`
on macOS. Set OPENROUTER_API_KEY privately in .env or your environment.
Run `uv run --locked python smoke.py`. This sends two synthetic strings in
one embedding request and one short chat prompt. Expect matching nonzero
dimensions and a reply of OK. A missing key exits with code 1 before any call.

OpenRouter credits are required. Listed USD prices per million tokens at setup
were $0.02 for [openai/text-embedding-3-small](https://openrouter.ai/openai/text-embedding-3-small)
and $0.40 input / $1.60 output for [openai/gpt-4.1-mini](https://openrouter.ai/openai/gpt-4.1-mini).
Blank LLM_MODEL uses that chat default. Set LLM_MODEL to override it.
Prices and availability can change. See [progress](IMPLEMENTATION_PROGRESS.md).

## Milestone 2 · Build and search the local index

Run from the repository root after setup. The first build sends the 11 educational
cards to OpenRouter for embedding. Each search sends only the query for embedding.
Use fictional examples and keep private information out of queries.

```sh
uv run --locked python -m shared_ownership.index build
uv run --locked python -m shared_ownership.index search "Who needs to sign off on a major kitchen remodel?"
```

The first live build produced 11 chunks of 1,536 dimensions each. Each short
card stays intact with zero overlap. The command prints up to five cards in
descending cosine similarity order. The kitchen example ranked KB-TEN-04
(Improvement approval rights) first. Scores do not measure answer confidence.

The ignored file `runtime/index/cards.npz` stores normalized vectors, ordered
chunk IDs and the index configuration. Search reloads the local cards for text
and source metadata. Keep the original corpus and catalog available. Unexpected
files inside `data/sample_corpus/` cause validation to fail.

Repeat the build command to reuse a matching index without an API request.
After a change to the manifest, cards, embedding model or chunk configuration,
search rejects the stale index. Run build again to replace it. To explicitly
re-embed every card and incur a new embedding charge, run

```sh
uv run --locked python -m shared_ownership.index build --force
```

## Milestone 3 · Discover & Learn

After setup and indexing, run this command and open the local URL Streamlit prints.

```sh
uv run --locked streamlit run app.py
```

Ask “Who needs to sign off on a major kitchen remodel?” Expand KB-TEN-04
to inspect the full teaching text and follow its external references. Ask
“Does that approval also decide who pays for it?” The answer should explain
that approval and cost allocation are separate. Clear the conversation before
switching topics. Try “What is the current average rent in Seattle?” to check
that the assistant declines to guess.

Chat history stays in the Streamlit session. For follow-ups, the app includes
up to 500 characters of the previous question and cited titles with the current
question. OpenRouter receives that context for retrieval, then the question,
context and up to five educational cards for generation. Ask explicitly for
an example to include illustrative scenarios in generation. Each generated
statement must cite a retrieved card. The app checks IDs and builds external
links from the manifest. A valid ID alone cannot establish factual support.

Run `uv run --locked pytest -q` for offline tests. The optional command
`uv run --locked python -m tests.live_chat_check` uses OpenRouter credits.
It exercises the Streamlit page with development questions and checks a
simulated malicious card in memory. It leaves the corpus and index unchanged.

## Milestone 4 · Drafts and comparison

Run `uv run --locked streamlit run app.py` and use the sidebar. Draft editing,
lookup and comparison work offline. Free-form interpretation uses OpenRouter
when enabled. Discover & Learn, **Explain this term**
and **Ask reference cards** require the index and OpenRouter. The explanation
button uses the catalog term name and reference evidence. Reference mode also
sends your typed question. Use fictional data only. Local files may sync if the project is in
a synced folder.

1. In **Structure & Create**, enter a draft name such as Cedar and two
   aliases. Click **Apply draft details**. Choose Acquisition and ACQ-03.
   Try 65 and 40. Confirmation should fail. Change the second share to 35.
2. Choose **Keep proposal** to stage an unconfirmed pair, then **Confirm
   term** to make it a confirmed draft value. Use the same controls for
   changes. Unsubmitted form edits are discarded when switching fields.
   Skip a term by leaving it unanswered. Clear a previous answer or mark
   it not applicable if needed.
3. Under **Assumptions**, enter purchase price, assumed sale price and payoff
   in chat or the form. Confirm each amount. See the Milestone 4.3 example below.
4. Check the draft review, then click **Save revision**. This writes a
   snapshot even if some terms are unfinished. Proposals remain unconfirmed.
   In **Review & Analyze**, ask “What is our equity split?” or select a
   field. Confirm the answer shows Cedar, revision 1, ACQ-03 and 65/35.
   **Explain this term** applies to the selected field.
5. Use **Open for editing**, confirm a different split, and save revision 2.
   Select revision 1 again to check the original values. Edit the latest
   revision to continue the same draft or use **Clone as new draft** to
   branch from any revision. Save the clone under a different name.
6. Restart Streamlit and select **Compare**. Choose one revision from each
   draft. The table aligns A/B by role and shows units, notes and statuses.
   A difference in a confirmed note counts as a difference. Unconfirmed
   values remain unresolved. No alternatives are ranked.

Snapshots are plain JSON in the Git-ignored `runtime/sheets/` directory,
named with opaque IDs and revision numbers. The snapshot writer uses hard
links for atomic creation without overwrites, so the local filesystem must
support hard links. Save before closing the session or replacing a working
copy. No migration, account access control or encryption is included.

## Milestone 4.1 · Walk through a draft with the guide

In **Structure & Create**, the left panel asks about the field selected on
the right. You can use either chat or the form for all 11 terms and the
three scenario inputs. The guide sees applied
values only. Submit form changes before navigating away.

| Active term | Example chat message |
|---|---|
| Capital contribution | A will contribute 100K, and B will contribute 200K. |
| Financing responsibility | A will pay for all expenses |
| Financing responsibility or another percentage split | 60/40 |
| Occupancy | A: full, B: partial |
| Improvement approval | joint approval |
| Transfer rights | A: unrestricted, B: conditional |
| Exit mechanism | explore buyout |

For financing, carrying costs, maintenance or usage, “A will pay for all
expenses” previews A at 100% and B at 0% for the selected category only.
“B pays everything” reverses the split. Confirm each category separately.

1. With **Ask reference cards** off, type a full example or enter “A $120,000”.
   The guide asks for B’s missing contribution. Reply “$30,000”. It also accepts
   split percentages and per-owner choices one owner at a time. It never fills
   in the other owner's share. Confirmed percentages must add up to 100.
2. Chat proposals fill the form immediately. Capital contributions accept K
   or k for thousands, so 100K appears as 100,000. To accept manual edits to
   the preview, use **Confirm term** in the form. To continue in chat, add
   “Note: Excludes closing costs” or “Condition: Discuss
   with B first” when relevant, or type “skip” to skip the optional note.
   Type **confirm** or click **Confirm and continue** to accept the preview
   and automatically open the next unanswered field, including across lifecycle
   stages. Confirming directly also skips a blank note. Alternatively, choose
   **Keep chat proposal unconfirmed** to keep a proposal, or discard it.
   With no preview, “next” can skip an unanswered field. The guide skips
   proposals and completed fields when looking for the next unanswered one.
3. Ask “What's missing?” to find unanswered fields and pending proposals.
   Select **Save revision** to persist the working copy. Chat history and
   unapplied previews are session-only.
4. In **Review & Analyze**, select the saved revision and ask “What is our
   equity split?” In **Compare**, select two drafts and ask “What's different?”
   or “Compare equity”. Local answers come from the selected records. The
   assistant keeps separate conversations for each working copy, revision and
   comparison pair. **Clear chat** clears the current conversation.

**Explain this term** requests a cited explanation using the selected catalog
topic. For a custom educational question, check **Ask reference cards**. This
mode sends the typed question and active field label to OpenRouter with
reference evidence. Turn it off before entering proposed values or requesting
local facts. No entire sheet is automatically sent to the model.

## Milestone 4.2 · Free-form interpretation

**Interpret free-form replies with AI** is enabled by default in Structure &
Create for the 11 terms and three scenario inputs. The guide handles familiar formats and commands
locally. For other wording it sends the typed reply, active catalog definition
and that term's current or previewed value to OpenRouter. This can use credits.
Keep names and sensitive information out of replies. The extraction request
does not attach aliases, stored notes, other terms or the full conversation.
Turn off AI interpretation and leave **Ask reference cards** unchecked for
local entry. The separate explanation button still uses OpenRouter.

1. In Acquisition, choose Capital contribution. Type “A is putting in a
   hundred grand.” Check A shows 100,000 and the guide asks for B.
2. Reply “B can contribute another thirty thousand dollars.” Check B shows
   30,000 and type “confirm” to advance.
3. Say “A will shoulder the whole mortgage, B won't owe anything.” Check
   the 100/0 preview. Try “On second thought, let's split that down the
   middle.” Check for 50/50 before confirming.

The guide labels local and AI previews. Python checks the response schema,
active term, allowed choices and numeric constraints. The model may still
misinterpret a valid choice. Review values before confirming. If the model
asks for clarification or a request fails, use explicit amounts or the form.
Only **Save revision** writes a snapshot. Direct numeric entry works offline.

Run `uv run --locked python -m tests.live_extraction_check` for 13 opt-in
provider checks using fictional examples. These checks are separate from
the final RAG evaluation.

## Milestone 4.3 · Three classroom assumptions

Confirm capital contributions of 100K for A and 200K for B. Choose Assumptions
and type each amount in the guide, followed by “confirm”.

| Input | Example | Expected result |
|---|---|---|
| Purchase price | 600K | Initial loan of $300,000 after subtracting both contributions |
| Assumed sale price | $700,000 | $14,000 selling cost and five simulated expense categories |
| Assumed payoff | 200000 | Separate payoff input for a hypothetical sale |

The loan stays unset if contributions are unconfirmed or exceed the purchase
price. A zero loan sets the demo financing payment to zero. The other costs
are synthetic assignment examples, including financing, with no mortgage model.
Each category uses 0.01% to 1% of the assumed sale price. Acquisition costs
are one-time. Financing, carrying, maintenance and usage are annual examples
stored as monthly amounts. Selling cost is fixed at 2%. The 10% cap counts
one year plus the one-time costs, excluding principal and payoff. These five
rates and selling cost can add up to 7% before cent rounding.

Rates persist across revisions, price changes and cloning. Reconfirming a
sale price on an older working copy replaces prior costs with the classroom
scenario. Earlier saved snapshots remain unchanged.

## Milestone 4.4 · Evaluation

The [baseline report](docs/EVALUATION_M4.4.md) records **94/100 supported
claims** after AI-assisted review. The separate abstention target was missed
at 3/4. This is a small synthetic test with no independent human rating.

Start `uv run --locked streamlit run app.py` and select **Evaluation**.
Choose run `20261218T064805988527Z`. Filter flagged questions, inspect E17
and expand its retrieved passages. Toggle the original judge groupings to
see why a 30/30 grouped score needed a finer review. The dashboard and the
following report command use saved files and spend no API credits.

```sh
uv run --locked python -m shared_ownership.evaluate --report 20261218T064805988527Z
```

To run the 18 questions again, first build the index and configure OpenRouter.
Then run `uv run --locked python -m shared_ownership.evaluate`. This sends
synthetic prompts and educational evidence to OpenRouter for generation and
judging. Each run creates a separate JSON file under `evals/runs/`. For a
finished run with failed reviews, use `--retry-reviews RUN_ID` with its file
stem. Judge retries reuse the original answers. Raw model groupings require
review for atomicity. The checked baseline has a separate file with the
same name under `evals/reviews/`. A new run never inherits that review.

## Milestone 5 · Review, compare and download

After setup, run `uv run --locked streamlit run app.py`. The saved-draft
calculations, comparisons and exports work locally. For an offline walkthrough,
disable AI interpretation and use the forms or explicit amounts and splits.

1. In **Structure & Create**, confirm contributions of $120,000 and $30,000,
   a $600,000 purchase, a $700,000 sale, a $450,000 payoff and 60/40 for
   DIS-03. Select **Save revision**.
2. In **Review & Analyze**, check the $450,000 initial loan. Ask “Net sale
   proceeds?” and expand **Inputs and formulas**. Subtract $14,000 and the
   payoff from the sale price to get $236,000, split $141,600 and $94,400.
3. Download Markdown and JSON. Check the ID and revision in both. The JSON
   contains the saved record under `sheet` and calculations under
   `illustrations_usd`. Both downloads include notes and unconfirmed entries.
4. Choose **Clone as new draft**, change DIS-03 to 50/50, confirm and save.
   In **Compare**, put the original on the left. Each owner receives $118,000
   on the right. The changes are −$23,600 for A and +$23,600 for B.

Contributions and the initial loan fund the purchase price. Acquisition costs
stay separate. Confirm ACQ-02, TEN-02, TEN-03 and TEN-05 for complete monthly
and annual totals. Partial subtotals count only allocated categories. A rounds
half-up to cents and B receives the remaining cents. Annual totals use 12
identical months. Deficits have no assumed split. Check the Basis column when
inputs differ or an owner difference is unavailable.

[Class write-up and timed demo](docs/CLASS_SUBMISSION.md) ·
[Cumulative specification](docs/IMPLEMENTATION_SPEC_M5.1.md)

## Milestone 5.1 · Explore two completed examples

Open **Review & Analyze** and select **Example · Cedar** or **Example · Maple**.
Each has 11 confirmed terms with plain-language notes and ten assumptions.
Cedar splits everything equally. Maple gives Alex 70% equity but only 60%
of positive sale proceeds. Blair lives there full time and pays 80% of utilities.
The purchase, sale and cost assumptions match so you can compare the splits.

Ask “What does equity mean?”, “Who pays for utilities?” or “Explain net sale
proceeds” for local answers. Ask “Net sale proceeds?” for the dollar calculation.
For cited background select a field and click **Explain this term** (requires
the index and OpenRouter). In **Compare**, select both and ask “Compare equity”.

Choose **Clone as new draft** to customize an example. Review its notes when
changing the terms. **Save revision** writes a new JSON snapshot under
`runtime/sheets/` on the machine running Streamlit. Reopen it from **Review &
Analyze** after restarting. The examples are built in and never written to this
folder. Unapplied form inputs, chat previews and unsaved edits can disappear
when the session ends. Download JSON for a separate copy.
