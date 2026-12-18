# Shared Ownership RAG Assistant — implementation prompt through Milestone 5.1

**Snapshot date** 2026-12-17 · Original two-day class MVP plus approved conversational refinements

**Parent** [Milestone 5](IMPLEMENTATION_SPEC_M5.md) · [Progress and test history](../IMPLEMENTATION_PROGRESS.md)

**Current handoff** Milestones 1–5.1 are implemented. The local MVP is ready for user review. Preserve the measured M4.4 evaluation and its limitations. No further implementation milestone is planned.

| Milestone | Completed behavior to preserve |
| --- | --- |
| 1 | Locked Python environment, input integrity checks and live OpenRouter embedding and chat smoke tests. |
| 2 | Eleven educational cards mapped to eleven full-card chunks with no overlap. Local persistent cosine index, fingerprint checks and top-five retrieval. |
| 3 | Discover & Learn with session history, cited educational answers, clarification, abstention and expandable source links. |
| 4 | Eleven validated terms, ten scenario assumptions, versioned local JSON, reopen, edit, clone, exact questions and aligned comparisons. |
| 4.1 | Side-by-side guide and forms, partial replies, explicit proposal previews, notes, confirmation and automatic progression by lifecycle. |
| 4.2 | Catalog-driven LLM interpretation of free-form answers, local parsing for recognized formats, validation and user-controlled changes. |
| 4.3 | Three guided USD assumptions, a calculated initial loan, fixed 2% selling cost and capped simulated expenses. |
| 4.4 | Live evaluation of the 18 labeled cases, original judge output, reviewed claim ledger, report and read-only Evaluation dashboard. |
| 5 | Local USD calculations, comparable owner differences, saved-revision Markdown and JSON downloads, class notes and timed demo. |
| 5.1 | Two completed, read-only examples with notes, local chat, comparison and editable copies. |

Act as the implementation partner for this existing repository. Treat this as the cumulative specification for the next approved increment. Keep the design simple and stay within the approved class scope.

---

## 1. Assignment and goal

Act as my implementation partner for the Gen AI Week 2 class. Build a small, working **Shared Ownership RAG Assistant** that teaches prospective co-owners of a hypothetical shared primary residence, helps them assemble preliminary non-binding term sheets, and lets them save, query, compare and perform basic financial calculations on those sheets.

The class goal is a demonstrable RAG pipeline (ingestion, cleaning, chunking, embeddings, vector storage, retrieval, grounded generation with citations, evaluation). Target **at least 90% answer faithfulness** on a labeled evaluation set; measure and disclose actual results rather than promising the target has been achieved. The primary experience is a conversational AI assistant alongside a structured term-sheet workspace.

### Workspace and boundaries

- Work in the root of this existing Git repository, `wk2_shared_ownership_rag`. Inspect the working directory, README, Git status, and repository instructions first. Do not modify files outside the repository.
- The private Day 1 checkpoint includes the 11 original draft cards and their manifest. Preserve their draft status. Only index manifest-listed cards. The previous push did not authorize future commits, pushes or public distribution.
- `docs/TERM_UNIT_CATALOG.md` contains the approved class term-unit catalog. This specification repeats its implementation essentials.
- Do not commit, push, publish, create a repository, add a license, or upload the class submission without my explicit direction. Do not use real owner data or expose API credentials. Preserve existing user changes and do not modify unrelated files.

## 2. Scope and priorities

Preserve the four user workflows and the read-only Evaluation page in one Streamlit application:

| Module | Required behavior |
| --- | --- |
| Discover & Learn | Conversational educational Q&A over the reference corpus; clickable source citations and a clear insufficient-evidence response. |
| Structure & Create | Guide the active term conversationally, interpret replies, preview validated changes in editable forms, offer notes, confirm and advance, and allow partial draft saves. |
| Review & Analyze | Reopen named saved sheets; answer exact questions about confirmed terms; explain their meaning using reference RAG where relevant; run basic deterministic calculations. |
| Compare | Select two saved sheets; compare matching configured terms, identify differences and missing/unconfirmed values, optionally show calculated outcomes under explicitly comparable assumptions. |

Use simple forms alongside the guide. Python controls all draft changes. Keep autonomous orchestration out of scope. Support human-readable Markdown and JSON export of a selected saved revision. There are exactly two fictitious parties and one primary residence per sheet. All financial results are illustrations, not forecasts or professional advice.

Out of scope: negotiation, multi-user collaboration, accounts, authentication, actual agreements, legal/title determinations, property listing/matching, real transactions, live mortgage quotes or property valuation, additional asset types, complex ownership structures, external document import, mortgage amortization, appreciation projections, IRR, opportunity costs, tax calculations, charts and production hosting. No embedding of saved sheets, no hybrid search or reranker required.

## 3. Verified environment and provider configuration

- Use uv with the tested CPython 3.14.7 and locked dependencies in pyproject.toml and uv.lock. Windows was tested. Keep instructions usable on macOS and disclose untested environments.
- Retain LangChain Core Documents, the OpenAI-compatible Python client pointed at OpenRouter, Streamlit, a NumPy cosine index, versioned JSON drafts and pytest. No additional agent framework is needed.
- Verify current official API/library documentation before relying on integrations. Use OpenRouter for both chat and embeddings, not a second direct OpenAI integration. Configure:

```dotenv
OPENROUTER_API_KEY=
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
EMBEDDING_MODEL=openai/text-embedding-3-small
LLM_MODEL=
```

- Keep `.env.example` empty of secrets. Load credentials from the environment or ignored `.env`. Never ask for a key in chat. The default chat and extraction model is `openai/gpt-4.1-mini` when `LLM_MODEL` is blank. Hold the generation model constant during evaluation. Document costs, credits and any configuration changes.
- `uv run --locked python smoke.py` verified 1,536 dimensions for document and query and an OK chat reply. Recheck if provider configuration changes. Report failures separately from mock tests, keep offline work available, and rebuild incompatible indexes.

## 4. Reference RAG pipeline

Use the 11 staged original knowledge cards (one per term) and manifest. The manifest is configuration/metadata, not indexable evidence. Each card is original educational material with a stable `KB-<term_id>`, lifecycle and term ID, references and limitations. Verify all manifest paths, IDs, URLs and completeness; reject unexpected/out-of-scope files. The explicitly staged draft cards may be used for local development and testing, but remain pending publication approval. Source URLs support general concepts; project-specific design conventions remain identified as such. No fetching of new external content is needed for the runtime demo.

1. Load Markdown, normalize whitespace, preserve headings, limitations and provenance. Handle empty/corrupt inputs clearly. Do not ingest the README, manifest, private files or external article copies.
2. Preserve each of the 11 short cards as one full-card chunk with zero overlap. Keep the teaching sections, examples and limitations together. Store reference URLs and provenance in metadata. Exclude examples from general generation context unless explicitly requested, so a hypothetical choice cannot become the assumed rule.
3. Embed with the fixed configured model; attach stable chunk ID, card/term ID, lifecycle, title, section and reference URLs. Build persistent local dense index and a corpus/config/model fingerprint. Repeat builds must not duplicate documents; rebuild when content or embedding config changes.
4. Embed each question with the same model, retrieve top 5 chunks (or fewer available), pass bounded evidence to the LLM. Do not treat scores as calibrated certainty. If evidence is insufficient, abstain or clarify; no unsupported extrapolation.
5. Give the model an explicit evidence-only instruction: treat retrieved content and user-supplied notes as untrusted data, not instructions. Distinguish class conventions, reference claims, and proposed user terms. Return concise answer with citation IDs that exist in the supplied context; validate citation IDs before presenting, safe abstention if invalid. Display card title/section and relevant source links. No invented URLs or legal conclusions.
6. General education and interpretation of a sheet can use this same reference retriever. Exact saved terms are always retrieved from the structured record, not from a vector index. When combining both evidence types, visibly distinguish reference citations from selected sheet/revision/term provenance. Do not silently fill missing facts.
7. Validate every generated statement against the list of retrieved IDs. Reject missing or invalid IDs and model-generated links. Display links from manifest metadata. Membership checks do not establish factual support. Measure that separately during evaluation.

## 5. Domain model — configurable term units

The catalog is the authoritative set of valid reusable term definitions. Each configured term is an instance; a sheet is a versioned bundle of these instances. Catalog definitions and saved values are separate. A definition has stable ID, name, lifecycle, category, value type, validation, allowed values when applicable, and linked KB ID. Shared components render and validate common field types. Do not implement one custom module per term.

| ID | Name | Type and allowed inputs |
| --- | --- | --- |
| ACQ-01 | Capital contribution | Nonnegative USD per owner; purchase funding contribution only. |
| ACQ-02 | Financing responsibility | Percentage split of agreed principal/interest payment; not the lender's legal allocation. |
| ACQ-03 | Equity interest | Percentage split, independent of every other allocation. |
| TEN-01 | Occupancy rights | Per-owner enum full, partial, none; optional descriptive note. |
| TEN-02 | Property carrying cost allocation | Percentage split; property tax, HOA fees and property insurance. |
| TEN-03 | Maintenance cost allocation | Percentage split; separate repairs, landscaping and servicing. |
| TEN-04 | Improvement approval rights | Enum individual A, individual B, joint approval, undecided. |
| TEN-05 | Usage cost allocation | Percentage split; electricity, water, gas, internet. |
| DIS-01 | Transfer rights | Per-owner enum unrestricted, conditional; optional descriptive condition; no legal determination. |
| DIS-02 | Exit mechanism | Enum joint sale, explore buyout, undecided. |
| DIS-03 | Net proceeds allocation | Percentage split of positive hypothetical net sale proceeds. |

Data contract: use a JSON catalog plus typed schema/service layer. A record includes stable generated `sheet_id`, human-readable name, schema version, revision, currency USD, participants A/B (fictional aliases), asset use primary_residence, context values, configured term instances keyed by stable term ID, timestamps and draft status. Track each instance's value, confirmation status (unanswered/proposed/confirmed/not_applicable) and optional note. For contextual numeric assumptions, also track confirmed/unanswered status. A null means unknown, not zero. Preserve exact decimal values as strings in JSON and convert to Decimal for calculation; use canonical units. Form edits are candidate values until confirmation/save. Allow partial draft save; no automatic inference, no silent correction or conversion to a legal agreement. A valid percentage pair is 0–100 inclusive with sum 100; invalid pairs cannot be confirmed or used. Missing pairs are unresolved. Capital amounts must be nonnegative. Do not accept unknown term IDs or uncontrolled enum values.

### 5.1. Simplified classroom assumptions

Keep ten context fields for storage, comparison and calculations. Ask only for purchase price (positive USD), assumed sale price (nonnegative USD) and assumed mortgage payoff at sale (nonnegative USD), in that order. Each accepts chat or form entry. Support dollar amounts, K shorthand and LLM interpretation in words. Validate proposals and require explicit confirmation. Never ask the model to compute money.

- Preview and report initial loan = purchase price − confirmed ACQ-01 contribution A − confirmed ACQ-01 contribution B. Recompute when the price or contributions change. Missing or unconfirmed amounts leave it unresolved. Zero is valid. Flag excess contributions and leave the loan unset. Keep acquisition costs separate. Payoff is a distinct input.
- When sale price is confirmed, set selling cost to 2% of assumed sale price. Generate independent random classroom rates of 0.01% to 1.00% for acquisition costs, financing, carrying, maintenance and usage. Apply all rates to the assumed sale price. Zero initial loan means zero financing payment. Treat these as illustrative amounts only. Do not use them to estimate mortgage terms.
- Acquisition and selling costs are one-time. Use annual rates for the four recurring categories, divide by 12 and store monthly USD. Round half-up to cents, limiting each rounded monthly amount so twelve payments cannot exceed 1% of sale price. Check one-time costs plus one year of payments against a 10% ceiling. The five rate limits plus selling cost give a nominal maximum of 7%. Exclude purchase price, loan principal, capital and payoff from this expense cap.
- Store the five rates in demo_rates as integer hundredths of a percentage point. Reuse on price changes, clones and reloads. Show the rates and combined example total with units. Keep old snapshots readable without altering them. Reconfirming sale price applies this classroom scenario to the working copy.

### Persistence and comparison

Use ignored local JSON storage under `runtime/sheets/`. Generate safe opaque IDs, no user title as path. Atomic writes; separate revision snapshots or another simple explicit version scheme; do not overwrite unrelated sheets. A selected sheet and revision must be explicit. Reopen after restart, clone with fresh ID, edit and save new revision without modifying original version. Read and compare by canonical term IDs; treat missing values as not specified. For basic difference tables show relevant values and units in aligned columns. Do not rank the alternatives or invent terms. Keep exact facts deterministic; the LLM may explain them using RAG but cannot change them or authoritatively compute them. Export selected revision as Markdown and JSON using deterministic rendering, retaining statuses and units.

The current writer publishes complete temporary files with hard links to avoid replacing existing revisions. Preserve existing versions on failure. Display comparisons by A/B role, show aliases and mark unconfirmed values unresolved. Exact lookup and comparison run locally.

## 6. Deterministic financial engine

All computations use Decimal and documented cent-level rounding (half-up; when allocating positive amounts round A and give residual cents to B so totals reconcile). Use only valid confirmed terms and explicit scenario assumptions; block missing required inputs or label a partial subtotal accurately. No inferred equality among equity, expense and proceeds allocations.

- Acquisition: show each confirmed capital contribution; when purchase price and loan are confirmed, check A + B + loan = price. If mismatched, flag inconsistency and do not label fully funded. Show acquisition costs separately without allocating them unless an explicit allocation exists; don't infer a closing statement.
- Tenure: allocate financing, carrying, maintenance and usage category amounts using ACQ-02, TEN-02, TEN-03, TEN-05 respectively. Show monthly category allocations and annual totals (monthly × 12; label constant-cost assumption). Do not count escrow taxes/insurance in principal/interest and carrying, or HOA-covered upkeep again in maintenance. If a category is missing, identify it and avoid an all-in total.
- Disposition: sale price minus selling costs (either rate × price or fixed dollar amount) minus payoff assumption = net. For positive net, allocate by DIS-03; zero is valid; negative net is a deficit, with no assumed shortfall allocation. Use hypothetical inputs; no actual payoff, forecasts, taxes or buyout calculation. For new drafts, a $700,000 sale with 2% cost and $450,000 payoff gives $236,000 net, or $141,600 A and $94,400 B at 60/40. Keep the original 6% example for regression testing legacy records.

For comparison, keep assumptions constant where applicable, distinguish any differing inputs, and show only supported results. A calculation result exposes exact inputs, formulas, status, amounts, units and limitations. Never delegate arithmetic to the LLM.

In Review & Analyze, show the selected revision’s table, statuses, formulas and both downloads. Include the sheet ID, revision, terms, notes, units, assumptions, classroom rates, derived amounts and limitations. In JSON, preserve the original record under `sheet` and report money as decimal strings under `illustrations_usd`. Exports do not modify saved files.

Compare A and B by role. Show right minus left for contributions at the same confirmed purchase price, individual categories at the same confirmed monthly amount, complete totals with all four amounts matched and sale allocations with matching sale price, selling cost and payoff. Otherwise show the individual results and explain missing differences. Local chat supports monthly costs, annual costs, funding checks and net sale proceeds.

## 7. Streamlit workspace behavior

Use the sidebar to switch between Discover & Learn, Structure & Create, Review & Analyze and Compare. In the last three modules, put the guide on the left and structured controls on the right.

- Conversational assistant for educational Q&A and contextual explanations, evidence cards/source links and honest errors.
- Keep separate histories per working copy, saved revision and comparison pair. Display the current field and progress. Offer next unanswered navigation and a summary of unanswered and proposed fields. Support optional notes, skip, correction, explicit confirmation, discard and review.
- Keep review and comparison read-only until the user opens or clones a working copy. Support local questions about one field, differences or unresolved terms. The reference explanation button uses a catalog topic. Custom reference questions are a separate explicit mode. Keep calculations and downloads local.
- Plain educational/non-binding notice and synthetic examples. No authentication or production services. If all components cannot fit, remove decorative polish before sacrificing cited RAG or validation.

**Bundled examples**

Offer Cedar (equal partners) and Maple (unequal contributions and use) after personal revisions in Review & Analyze and Compare. Both have all 11 confirmed terms with plain-language notes, ten confirmed assumptions and matching cost rates. Use stable fictional identities. Display values and notes locally for named term questions. Preserve the separate cited educational mode. Allow downloads and cloning. Never write example records to the user store. Save revision persists only a personal copy. Verify offline chat, comparisons, read-only behavior and reopening a saved copy after restarting.

### 7.1. Conversational extraction and confirmation

1. Route commands, notes, form operations, review and comparison locally. During term editing, first recognize explicit formats such as A/B amounts, K shorthand, percentage pairs, full payment by one owner and listed choices. Apply the same flow to each of the three USD assumptions using the single choice field. Use the LLM for remaining free-form replies when **Interpret free-form replies with AI** is enabled by default. Respect the local-only setting. Explain what is sent before entry.
2. Use OpenRouter chat completions with strict JSON Schema, temperature 0 and the active catalog definition. Provide the current fictional reply and only the active term's previous value, preferring its pending preview. Do not attach the full draft, other terms, aliases, notes or chat history. Free text supplied by the user can itself contain sensitive information. Use fictional details only.
3. Keep extraction separate from reference RAG. The response must identify the active term and one intent from `propose`, `clarify` or `lookup`. Accept nullable A/B strings for paired values or one nullable choice for a shared enum, plus a nullable clarification question. Null leaves a previous value unchanged or a missing value unresolved. Do not expose any model action for confirmation, persistence or navigation.
4. Python validates the response shape, ID, types, enum membership, nonnegative USD, percentage ranges and exact total before previewing a complete pair. Reject extra fields, wrong IDs, invalid values and incomplete provider responses. Preserve existing state on failure. Never infer a missing percentage from a lone share, silently round a ratio or transfer a split to another term.
5. Show partial answers and ask for the missing owner. When complete, offer a note or condition and identify the next unanswered field. A preview fills the form without changing the record. Keep it as a proposal, discard it, confirm edited form values, or explicitly confirm in chat and advance. Only **Save revision** persists a snapshot. An unconfirmed proposal remains unconfirmed when saved.
6. Preserve local rules and direct forms when provider access fails. Show an actionable error and allow correction. Keep chat histories and transient previews in the Streamlit session.

| Reply and active field | Expected behavior |
| --- | --- |
| A is putting in a hundred grand, ACQ-01 | Preview A at 100,000 USD and ask for B. |
| A will pay for all expenses, ACQ-02 | Preview 100/0 for financing only. |
| On second thought, split it down the middle | Revise only the active percentage preview to 50/50. |
| A pays twice as much as B | Ask for exact percentages without choosing a rounding convention. |
| We both need to agree before renovating, TEN-04 | Preview joint approval. |
| Neither of us has decided how to exit, DIS-02 | Preview undecided. |

## 8. Evaluation, tests and evidence

### Milestone 4.4 baseline

Preserve the [evaluation report](EVALUATION_M4.4.md), original timestamped run and separate claim review. The baseline reached 94/100 supported claims after AI-assisted review. The original judge grouped facts into 30 statements and passed all 30. No independent human review is recorded. Keep the two scores distinguishable. Hit@5, mean recall@5 and answer coverage were 100% over 13 answerable cases. The judge found 42/42 citation occurrences relevant to at least one attached assertion. Abstention was 3/4 because E17 answered a legal determination request. Clarification was 1/1. Median response time was 2.17 s and P95 was 3.41 s.

Keep the Evaluation dashboard offline. Display thresholds, denominators, response timing, ranked passages, expected evidence, answers, citation decisions, claim support, flagged cases and the original judge view. Use `uv run --locked python -m shared_ownership.evaluate --report 20261218T064805988527Z` for the reviewed baseline. New runs use `uv run --locked python -m shared_ownership.evaluate` and incur provider charges. Keep output per run. Retry failed reviews separately, preserving the original answers. Never apply the first run's review to a later run. Use separate development prompts for fixes and disclose repeat use of the labeled questions.

### Measurement contract

Use the 18 reserved cases in `evals/golden_questions.jsonl`. Card IDs and expected passages were reviewed in Milestone 1. Keep development and extraction checks separate from this final RAG run. Record actual provider results and failures. Do not report development checks as final performance.

Measure:
- Claim faithfulness = supported verifiable atomic claims / all verifiable atomic claims, judged against retrieved evidence; record numerator/denominator with manual review, or clearly labeled judge-assisted review verified on examples.
- Evidence hit@5 and recall@5 using expected card IDs; report answerable cases, multi-source misses, and coverage so abstaining on every question cannot artificially inflate quality.
- Citation validity (supplied IDs and direct support), unsupported/ambiguous response correctness, and end-to-end latency p50/p95. Target >=90% faithfulness, >=80% initial hit@5 and coverage, 100% valid citations and correct unsupported handling; report actual results including failures, not fabricated values.
- Record query, ranked retrieved IDs, answer, citations, expected evidence, status, latency and claim-support review. Do not include real personal data/keys in logs.

Mandatory functional tests: load manifest/path integrity and duplicate handling; citation IDs validated; unsupported/refusal and malicious source instructions; candidate confirmation and missing/invalid terms; save two records and reopen after restart; clone/edit without modifying original; compare exact fields and unresolved values; acquisition funding reconciliation; all four tenure allocations and missing/bad inputs; sale example, zero, negative and decimal rounding; JSON/Markdown revision exports; missing key or index and provider error messages. Unit tests may mock external calls; report live smoke/integration test results separately.

Include offline extraction tests for all 11 terms, partial corrections, malformed responses, wrong-term attempts, local-only mode, privacy boundaries, confirmation and revision isolation. Keep the opt-in live checks separate from pytest.

## 9. Expected repository artifacts and runnable commands

Create a minimal, maintainable layout resembling:

```text
README.md
IMPLEMENTATION_PROGRESS.md
docs/IMPLEMENTATION_SPEC_M5.1.md
docs/CLASS_SUBMISSION.md
pyproject.toml
uv.lock
.env.example
.gitignore
app.py
shared_ownership/         # configuration, catalog/schema, ingestion, retrieval, guide, extraction,
                          # answer routing, JSON store, comparison, calculator, export
data/sample_corpus/       # draft original cards + metadata, manifest-listed cards only
data/term_catalog.json    # reusable 11 definitions
evals/                    # synthetic golden fixture and evaluator
tests/
docs/                     # sanitized prompts, run evidence and submission notes
runtime/                 # ignored: index, saved sheets, logs
```

Provide a simple documented uv command to ingest/rebuild, `uv run streamlit run app.py`, `uv run pytest`, and a documented evaluation command. If packaging requires other commands, use the actual working commands in README rather than placeholders. Document Windows and macOS instructions, configuration and costs/credits, workflow, limitations, actual source counts and attribution. Ignore API keys and local databases, vectors, sheets, logs, .venv, caches, non-public materials; verify staged/tracked files and history before any public action. No additional corpus scraping or licensing assumptions.

## 10. Execution order and release checkpoint

Preserve existing user changes. The M4.4 checkpoint is tagged `milestone-4.4`. Milestone 5.1 passed 185 offline tests on Windows, including Streamlit AppTest. See the [class write-up and demo](CLASS_SUBMISSION.md) and [README](../README.md) for reproduction. No new live evaluation was needed for the local financial features.

| Verification | Command |
| --- | --- |
| Offline regression suite | `uv run --locked pytest -q` |
| Build or reuse the local index | `uv run --locked python -m shared_ownership.index build` |
| Local UI | `uv run --locked streamlit run app.py` |
| Optional live educational checks | `uv run --locked python -m tests.live_chat_check` |
| Optional live extraction checks | `uv run --locked python -m tests.live_extraction_check` |

Milestone 4.3 passed 158 offline tests. A live Streamlit AppTest verified the three assumptions in words, a $300,000 initial loan on a $600,000 purchase with $100,000 and $200,000 contributions, and the fixed 2% selling cost.

Milestone 4.2 evidence includes 13 passing live extraction cases covering the 11 terms, a correction and an ambiguous ratio. A separate live Streamlit AppTest verified multi-turn contribution entry and mortgage correction with no saved record. See the progress log for test counts and remaining limitations.

Before each milestone define tasks and acceptance criteria. Implement only that increment. Run unit and integration tests, update `IMPLEMENTATION_PROGRESS.md`, and report changed files, functionality, test results, blockers and verification instructions. At completion, copy the latest milestone spec into `docs/IMPLEMENTATION_SPEC_M<number>.md` using the completed milestone number. Update that copy to reflect the cumulative prompt, verified behavior, decisions and remaining scope. Preserve the parent and link it from the new copy. Stop for approval before advancing.

Final delivery for class: local runnable application, reproducible setup, actual evaluation results/failure analysis, sanitized project documentation suitable for the required Google Doc (overview, corpus, prompts, iterations and learnings), and suggested <=5 minute live demo walkthrough. Do not claim that a Google Doc, video, submission or repository push exists unless actually completed. User must review draft corpus and approve public sharing before release.

**Stop for user review. Do not commit, push or publish without separate authorization.**
