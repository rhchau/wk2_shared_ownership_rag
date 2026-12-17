# Two-day MVP implementation progress

Each milestone ends with a test report and user approval before the next starts.
The user authorized the Day 1 local commit and push to the configured GitHub
repository. The cards remain drafts. No change to repository visibility or
separate public release was requested.

| Day | Milestone and tasks | Acceptance criteria | Status |
| --- | --- | --- | --- |
| 1 | 1. Pin Python and dependencies, inspect inputs, smoke-test OpenRouter | Imports pass, 11 cards match the catalog, evaluation labels checked, live vectors and chat verified | Approved |
| 1 | 2. Validate, clean, chunk, embed and persist manifest cards with LangChain Core and a small NumPy index | Reject invalid inputs, preserve provenance and limitations, record chunk count, retrieve top five, prevent duplicates and stale model/config reuse | Approved |
| 1 | 3. Build Streamlit Discover & Learn and evidence-only generation | Demonstrate cited live Q&A, validate links and IDs, clarify or abstain safely, test malicious instructions and provider/index errors | Passed, awaiting approval for Milestone 4 |
| 2 | 4. Implement catalog, guided editing, JSON snapshots, exact lookup and comparison | Validate all 11 terms and assumptions, confirm or skip, reopen two drafts after restart, preserve originals across clone/edit, show unresolved values and revision provenance | Pending |
| 2 | 5. Add Decimal calculations, exports, evaluation and delivery notes | Pass acquisition, four tenure categories, sale, rounding and revision export tests. Report measured faithfulness, hit/recall, coverage, citations, unsupported handling, latency and misses. Finish demo and setup docs | Pending |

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
