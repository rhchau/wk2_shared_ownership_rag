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
