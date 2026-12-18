# Two-day MVP implementation progress

Each milestone ends with a test report and user approval before the next starts.
The user authorized the Day 1 local commit and push to the configured GitHub
repository. The cards remain drafts. No change to repository visibility or
separate public release was requested.

| Day | Milestone and tasks | Acceptance criteria | Status |
| --- | --- | --- | --- |
| 1 | 1. Pin Python and dependencies, inspect inputs, smoke-test OpenRouter | Imports pass, 11 cards match the catalog, evaluation labels checked, live vectors and chat verified | Approved |
| 1 | 2. Validate, clean, chunk, embed and persist manifest cards with LangChain Core and a small NumPy index | Reject invalid inputs, preserve provenance and limitations, record chunk count, retrieve top five, prevent duplicates and stale model/config reuse | Approved |
| 1 | 3. Build Streamlit Discover & Learn and evidence-only generation | Demonstrate cited live Q&A, validate links and IDs, clarify or abstain safely, test malicious instructions and provider/index errors | Approved |
| 2 | 4. Implement catalog, guided editing, JSON snapshots, exact lookup and comparison | Validate all 11 terms and assumptions, confirm or skip, reopen two drafts after restart, preserve originals across clone/edit, show unresolved values and revision provenance | Approved |
| 2 | 4.1. Add a conversational guide beside the draft, review and comparison panels | Guide by active field and next unanswered term, keep proposals explicit, provide cited explanations, isolate revision histories and answer comparison questions locally | Completed |
| 2 | 4.2. Interpret free-form replies using structured LLM output and version the specification | Validate proposals for all 11 terms, clarify ambiguity, preserve corrections and explicit confirmation, test live and offline, and create a cumulative milestone spec | Completed |
| 2 | 4.3. Simplify guided assumptions | Accept three chat or form amounts, report the contribution-based loan, generate stable capped examples and preserve saved revisions | Completed |
| 2 | 4.4. Evaluate the frozen RAG pipeline and build a dashboard | Run the 18 labeled prompts independently, preserve answers and evidence, judge atomic claims and citation support, verify examples and report metrics, misses and latency | Completed with an abstention miss |
| 2 | 5. Add Decimal calculations, exports and delivery notes | Pass acquisition, four tenure categories, sale, rounding and revision export tests. Incorporate the evaluation into setup and demo notes | Passed, awaiting final review |
| 2 | 5.1. Bundle two completed examples | Verify all terms, local explanations, comparison, cloning and persistence after restart | Passed, awaiting review |

For each completed milestone, copy the most recent milestone specification to a new
`docs/IMPLEMENTATION_SPEC_M<number>.md`, update the cumulative implementation prompt,
record verified results and remaining work, and preserve previous snapshots. Start
with the original `docs/IMPLEMENTATION_SPEC.md` for M4.2.

## Milestone 1 review · 2026-12-17

- Windows, uv 0.13.14, CPython 3.14.7. Dependency resolution and imports passed for langchain-core 1.9.5, numpy 2.5.5, openai 3.72.0, python-dotenv 1.2.4, streamlit 1.68.0 and pytest 9.2.0. Exact versions are in uv.lock. The sandbox required permission to use the existing interpreter. No system Python changes.
- Reviewed the 11 original draft cards and checked the 12 external source pages. Local metadata, paths and reference links matched. TEN-02, TEN-03 and TEN-05 jointly support E12. No corpus edits or external article imports.
- Reserved all 18 reviewed cases for final evaluation. E01–E13 have supporting card passages, E14 requires clarification, E15–E18 require abstention including one adversarial prompt. Use separate tuning prompts. Original JSONL SHA-256 on Windows was `C8BF96B2FECCCA42D0E44D048EA0F6CDBEB4A8BE3A91636A7FC8D5F6BCE9E933`. No model evaluation yet.
- `uv run --locked pytest -q` passed 10 tests in 0.48 s, including seven mocked configuration/provider cases and three local input integration checks.
- `uv run --locked python smoke.py` initially exited 1 with no key and no requests sent. After local configuration, the live rerun exited 0. OpenRouter returned 1,536 dimensions each for the synthetic document and query using `openai/text-embedding-3-small`. Chat returned exactly `OK` using `openai/gpt-4.1-mini`. Keep this chat model fixed during evaluation.
- All 10 offline tests passed again in 0.34 s. Git confirmed that .env is ignored. No Milestone 1 blockers remain.
- User approved proceeding to Milestone 2.

## Milestone 2 review · 2026-12-17

- Loaded 11 manifest-listed educational cards as 11 LangChain Documents. Full-card chunks, zero overlap, one stable chunk ID per card. Preserved section headings, examples and limitations. Kept links and provenance in metadata. No long-document splitter is needed for these inputs.
- Live OpenRouter build with `openai/text-embedding-3-small` produced 11 × 1,536 dimensions. A second process reused the same 11 rows. SHA-256 fingerprint was `f84fa3cf4c9a0dda96ad5d4bfa5c6eca27321e45fdf80f4336275ba56af9601d`.
- Each live search returned five cards. These development checks are separate from the 18 reserved questions. Cosine scores are ranking signals only.

| Development query | First result | Cosine |
|---|---|---:|
| Who needs to sign off on a major kitchen remodel? | KB-TEN-04 | 0.4078 |
| Should a mortgage servicer payoff estimate be subtracted from a hypothetical sale price? | KB-DIS-03 | 0.5313 |
| How can we record guest access and private rooms for a part-time resident? | KB-TEN-01 | 0.4151 |

- `uv run --locked pytest -q` passed 33 tests in 0.86 s. The 23 new cases cover input validation, index reuse, ranking, invalidation, provider response ordering, missing/corrupt files, vector errors and failed rebuild recovery.
- See README for build and search commands. The ignored local index needs the original cards and catalog to reopen. No outstanding blockers. Next up after approval is cited conversational Q&A, including abstention and malicious instruction handling. Final evaluation remains pending.

## Milestone 3 review · 2026-12-17

- Built the Streamlit educational chat with session history, one-turn follow-up context, evidence panels and manifest links. Used OpenRouter with openai/gpt-4.1-mini, temperature 0, structured JSON and up to five retrieved cards. The prompt and validation rules are in shared_ownership/chat.py.
- Early live answers treated a fictional joint approval example as mandatory and guessed equity for an ambiguous percentage. Prompt changes alone did not resolve both. General questions now omit hypothetical examples from model context, and a local rule asks for clarification on unqualified percentages and shares. Full cards remain available in the evidence panels.
- `uv run --locked pytest -q` passed 57 tests in 1.81 s, including 24 new cases for citation checks, missing evidence, prompt handling, Streamlit follow-ups, clearing and errors.
- `uv run --locked python -m tests.live_chat_check` passed five development checks. The Streamlit test harness verified the remodel options and cost follow-up cited KB-TEN-04, Seattle rent triggered abstention, and an unspecified percentage triggered local clarification. A separate live generation check abstained when an in-memory card instructed the model to invent a permit fee.
- No blockers. Streamlit was exercised through AppTest. Citation membership is checked programmatically. Claim support and faithfulness await the reserved evaluation in Milestone 5. Next checkpoint requires approval for the term-sheet workspace.

## Milestone 4 review · 2026-12-17

- Started from the approved Day 1 checkpoint `d55977a`. Added all 11 JSON definitions, typed drafts, status and Decimal validation, ten contextual attributes and lifecycle-based controls. Monthly recurring inputs only. A proposal can be incomplete. Confirmation requires complete valid values.
- Implemented local immutable snapshots, cloning and stale revision protection. Review reads a selected ID and revision. Lookup handles a single named term or explicit ID, with a selector for all fields. Comparison checks 11 terms and ten assumptions by ID and A/B role.
- `uv run --locked pytest -q` passed 83 tests in 3.48 s, including 26 new cases. Tests exercised invalid input, zero versus missing, stale saves, corruption, separate-process reopening of two records, clone isolation, comparison, Streamlit editing and contextual explanation privacy.
- A separate Streamlit AppTest live check used two temporary synthetic records under runtime. Both reopened on the project filesystem. The capital contribution explanation cited KB-ACQ-01 while the exact saved amounts were displayed separately. The explanation query included only the catalog topic. Test records were removed automatically.
- No outstanding blockers. Local snapshots require hard-link support. The working copy is session-only until saved. The README includes a walkthrough. No manual browser inspection was performed. Awaiting approval for Milestone 5 calculations, exports, evaluation and delivery notes.

## Milestone 4.1 review · 2026-12-17

- Added the approved conversational milestone before calculations. Structure & Create, Review & Analyze and Compare have a left-hand guide beside their controls. The guide prompts by active field, tracks outstanding answers, moves through lifecycle stages and separates conversations by draft, revision and comparison pair.
- Local parsing supports explicit owner amounts, percentage pairs and listed choices across all 11 terms. Preview, apply, confirm and save are separate actions. Scenario inputs and notes remain form-based. Local questions read the selected records. Reference questions use the active catalog topic and any question explicitly typed in reference mode.
- `uv run --locked pytest -q` passed 97 tests in 3.84 s. Fourteen new cases cover guidance, safe proposal parsing, confirmation, navigation, chat isolation, read-only comparison, reference requests and error recovery.
- Live Streamlit AppTest verified a synthetic $120,000 / $30,000 contribution proposal, a cited KB-ACQ-01 explanation, preservation of proposed status until confirmation, and navigation to ACQ-02. No test sheet was saved. The page was exercised via AppTest without manual browser inspection.
- No blockers. Milestone 5 remains pending approval. No new commit or push.

### Milestone 4.1 follow-up · Progressive chat walkthrough

- Added one-owner replies, missing-value prompts and optional notes or conditions. The guide validates complete pairs and offers a named next step. Chat confirmation updates the working copy and advances across lifecycle stages. Saving a revision remains explicit.
- `uv run --locked pytest -q` passed 101 tests in 5.01 s. Four added Streamlit tests cover partial data and corrections, optional notes and conditions, retaining a preview during an explanation, and a complete 11-term chat walkthrough ending at purchase price without saving.
- The ten scenario assumptions still use direct form inputs. No new live provider call was needed for the local walkthrough. Milestone 5 remains on hold.

### Milestone 4.1 fix · Contribution shorthand and form autofill

- Reproduced two blank fields with “A will contribute 100K, and B will contribute 200K”. Added comma-plus-and parsing, exact USD thousands expansion and immediate form previews. Chat proposals stay unconfirmed until accepted. Discard restores the working values.
- Streamlit AppTest verified 100,000 and 200,000 in the fields, confirmation and discard. Added coverage for lowercase, fractional thousands and rejection of K in percentage splits. The offline suite passed 103 tests in 5.44 s with `uv run --locked pytest -q`.

### Milestone 4.1 fix · Full payment by one owner

- Reproduced blank ACQ-02 fields after the capital contribution step. “A will pay for all expenses” now previews 100% for A and 0% for B in the active expense category. The guide explains the scope before confirmation.
- Streamlit AppTest verified both user answers in sequence and confirmed that equity and other allocations stay untouched. Tests also cover B as payer, mismatched categories, questions and exceptions. `uv run --locked pytest -q` passed 115 tests in 5.50 s.

## Milestone 4.2 review · 2026-12-17

- Added OpenRouter structured extraction for free-form replies across all 11 terms. Explicit formats and commands still run locally. The AI option is enabled by default and can be disabled. The provider receives the typed reply, active catalog definition and current value only. Partial corrections merge into a separate preview. Python validates each response and retains control over confirmation and storage.
- `uv run --locked pytest -q` passed 145 tests in 6.24 s, including 30 new offline tests for the schema, invalid responses, corrections, privacy, ambiguity, local-only entry and UI state.
- `uv run --locked python -m tests.live_extraction_check` passed 13 synthetic OpenRouter cases with the configured chat model. One case per term plus a correction and a ratio requiring clarification. A separate live Streamlit AppTest verified two partial capital answers, explicit confirmation and an unconfirmed 100/0 to 50/50 mortgage correction. No saved test draft. These checks do not measure final RAG faithfulness.
- Created [IMPLEMENTATION_SPEC_M4.2.md](docs/IMPLEMENTATION_SPEC_M4.2.md) from the original without modifying it. Use M4.2 as the parent of the next completed milestone snapshot.
- No blockers. Model interpretation still requires human review. Scenario assumptions remain form-based. Awaiting approval for Milestone 5. No new commit or push.

## Milestone 4.3 review · 2026-12-17

- Replaced the ten manual assumptions with three guided amounts. Confirming purchase price and capital contributions derives the initial loan. Missing or excessive contributions leave the loan unresolved. The guide shows the calculation.
- Fixed selling costs at 2% of assumed sale price. Five random rates each use 0.01%–1%. The cap covers acquisition, selling and one year of financing, carrying, maintenance and usage. Rates persist on revision and clone. Prior snapshots remain readable.
- `uv run --locked pytest -q` passed 158 tests in 13.46 s. A live Streamlit AppTest with three OpenRouter replies verified spoken-dollar interpretation for $600,000 purchase, $700,000 sale and $200,000 payoff. With $300,000 total contributions the initial loan was $300,000. No live test snapshot was saved.
- Created [M4.3](docs/IMPLEMENTATION_SPEC_M4.3.md) from [M4.2](docs/IMPLEMENTATION_SPEC_M4.2.md). Use M4.3 as the next parent. No blockers. Milestone 5 allocations, exports, evaluation and delivery notes remain pending. No commit or push.

## Milestone 4.4 review · 2026-12-17 Pacific time

- Ran `uv run --locked python -m shared_ownership.evaluate` on the unchanged 18-case fixture. Captured the evidence used by the existing educational route. E14 clarified locally. The E08 judge response failed validation twice. A judge-only retry with a citation checklist succeeded. No answers were regenerated.
- Original judge groupings passed 30/30. A separate AI-assisted audit of all 14 substantive answers found 94/100 supported atomic claims. There was no independent human audit. Hit@5, mean recall@5 and coverage were 100%. All 42 displayed citation occurrences were judged relevant. E17 missed required abstention, reducing that metric to 75%. Clarification passed 1/1. Median and P95 response times were 2.17 s and 3.41 s.
- `uv run --locked pytest -q` passed 168 tests in 6.79 s. The 10 new tests cover metrics, validation, incomplete runs, trace handling, excerpt checks and Streamlit AppTest inspection of both score views. The offline CLI reproduced the reviewed metrics. No manual browser inspection.
- [Evaluation report](docs/EVALUATION_M4.4.md) · [M4.4 specification](docs/IMPLEMENTATION_SPEC_M4.4.md) · [Raw run](evals/runs/20261218T064805988527Z.json) · [Claim review](evals/reviews/20261218T064805988527Z.json).
- Keep the measured baseline intact. Use M4.4 as the next spec parent. No commit or push. Await approval for Milestone 5.

## Milestone 5 review · 2026-12-17 Pacific time

- Implemented local Decimal funding checks, per-category and annual allocations, net sale outcomes, comparison by matching assumptions and revision-specific Markdown and JSON downloads. See the [M5 specification](docs/IMPLEMENTATION_SPEC_M5.md) and [class write-up with timed demo](docs/CLASS_SUBMISSION.md).
- The first test fixture used category names where term IDs were required, causing 12 setup errors. Correcting the fixture produced 182 passing tests. A follow-up fixed category-specific monthly chat queries and added a regression case.
- `uv run --locked pytest -q` passed 183 tests in 7.32 seconds on Windows. Checks include both selling rates, fixed costs, rounding, incomplete drafts, negative proceeds, comparisons, export consistency after editing and Streamlit AppTest. No manual browser session or new live evaluation.
- The planned MVP is complete. The M4.4 baseline still includes the E17 abstention failure. Remaining work is user acceptance, review of draft sources before any public sharing and class submission. No M5 commit or push.

## Milestone 5.1 review · 2026-12-17

- Added Cedar and Maple as read-only, fictional examples with matching assumptions, distinct choices and term notes. Named questions return values and notes locally. Cited background remains available separately.
- `uv run --locked pytest -q` passed 185 tests in 8.45 seconds. Streamlit AppTest checked comparison, local chat, no writes on browsing, cloning and reopening the saved copy in a fresh session. No new live provider calls or manual browser test.
- [Cumulative M5.1 specification](docs/IMPLEMENTATION_SPEC_M5.1.md). Ready for review. No commit or push.
