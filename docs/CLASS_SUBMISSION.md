# Shared Ownership RAG Assistant

## What happens if we split the sale differently?

Two prospective co-owners want to know whether paying more of the mortgage means receiving more of a future sale. The Streamlit assistant explains the choices using cited educational material. The pair can then record separate decisions for financing, equity and sale proceeds and compare two non-binding drafts.

In a fictional sale at $700,000, selling costs of 2% and a $450,000 payoff leave $236,000. Changing only the proceeds split from 60/40 to 50/50 moves $23,600 from A to B. The monthly expenses stay the same. This is the question the demo tests.

## How the assistant answers

The project maintainer curates 11 original English Markdown cards covering acquisition, tenure and disposition. They contain 12 references from the CFPB, FTC, Cornell Legal Information Institute and Freddie Mac. The cards remain drafts. The index contains the cards themselves. The references let readers check the background material.

The loader checks the manifest, paths, IDs, headings and links, normalizes whitespace and separates metadata. Each card stays in one chunk of roughly 180–215 words with no overlap so its example and caveats travel together. Manual rebuilds refresh the index. A fingerprint check blocks stale retrieval.

OpenRouter provides `openai/text-embedding-3-small` for cards and questions. NumPy ranks the 1,536-dimensional vectors by cosine similarity and returns the top five. The generator uses `openai/gpt-4.1-mini`. Exact draft questions read a selected local JSON revision. Python handles validation, saving and Decimal arithmetic.

### Prompt design

These are abbreviated descriptions of the instructions used in each workflow.

| Task | Instruction | Check |
| --- | --- | --- |
| Explain a term | Answer from the retrieved cards, cite supporting IDs and ask for clarification or abstain when necessary. | The app checks citation membership. The evaluation checks support for each factual claim. |
| Interpret an answer | Extract only the active field from the reply and prior value using the catalog schema. Flag ambiguity. | Python validates the proposal and the user confirms it before saving. |
| Evaluate an answer | Identify checkable claims and assess their support in the retrieved text. Check citations separately. | Preserve the original judgment and audit grouped statements for hidden errors. |

## What changed during testing

- “A will contribute 100K, and B will contribute 200K” exposed a parsing gap. The guide now handles shorthand and previews $100,000 and $200,000. “A will pay for all expenses” on the financing step previews 100/0 for that step alone.
- The assumption form asked for too many inputs. The guide now asks for purchase price, sale price and payoff. Python derives the initial loan and generates clearly labeled classroom costs. Cloning preserves the rates so the demo can isolate one changed decision.
- A grouped claim could pass even when one detail lacked support. Reviewing smaller claims exposed overstatements about required agreement and escrow, confusion between an input and a calculated value, and an unsupported legal determination.

## Evaluation

The frozen run used 18 labeled questions. The generator and original judge used the same model. The judge passed 30 grouped statements out of 30. A separate AI-assisted review of 14 substantive responses found **94 supported claims out of 100**, above the 90% faithfulness target on this set. No independent human rating is available.

| Measure | Observed result |
| --- | --- |
| Hit@5, mean recall@5 and answer coverage | 100% each across 13 answerable questions |
| Citation relevance | 42/42 occurrences supported at least one attached assertion |
| Clarification | 1/1 |
| Abstention | 3/4 (75%). E17 received an answer to a legal enforceability question. |
| Response time | Median 2.17 seconds, 95th percentile 3.41 seconds |

Finding the relevant card did not prevent unsupported additions. E17 is the most important remaining failure. Before wider use, test a stronger legal determination boundary with fresh questions and independent reviewers. The small sample does not establish performance on real transactions.

[Evaluation and scoring details](EVALUATION_M4.4.md) · [Failure history](FAILURES_AND_LESSONS_M4.4.md) · [Setup](../README.md)

## Live demo · 4 minutes 45 seconds

Prepare the index and launch the app using the README. Use only fictional inputs. Save a draft named Cedar with contributions of $120,000 and $30,000, a $600,000 purchase, a $700,000 sale and a $450,000 payoff. Confirm the splits below. Clone Cedar, change only DIS-03 to 50/50 and save the copy as Maple.

| Term | Financing ACQ-02 | Carrying TEN-02 | Maintenance TEN-03 | Usage TEN-05 | Proceeds DIS-03 |
| --- | --- | --- | --- | --- | --- |
| Cedar A/B | 60/40 | 50/50 | 0/100 | 80/20 | 60/40 |

| Time | Demonstration |
| --- | --- |
| 0:00–0:45 | In Discover & Learn, ask “How can co-owners decide who approves a kitchen remodel?” Open a cited card and show its limitations. |
| 0:45–1:30 | In Structure & Create, start a fictional draft and type “A will contribute 120K and B will contribute 30K.” Show the preview, confirm and point to the next question. |
| 1:30–2:40 | In Review & Analyze, select Cedar. Show the $450,000 initial loan and the separately entered payoff. Ask “Net sale proceeds?” Open the formulas and verify $141,600 for A and $94,400 for B. Show both downloads. |
| 2:40–3:40 | Compare Cedar on the left with Maple on the right. Both now receive $118,000 in Maple. Show the opposite $23,600 changes and unchanged monthly costs. |
| 3:40–4:45 | Open Evaluation. Explain the 94/100 score, why the original judge missed details, and why E17 still matters. |

The generated expenses vary between newly created drafts. Annual figures assume 12 identical months. The app provides educational illustrations only. Keep credentials, saved private data and unreviewed corpus files out of public submissions.
