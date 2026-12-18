# Shared Ownership RAG Assistant | Architecture guide

Through [Milestone 5.1](IMPLEMENTATION_SPEC_M5.1.md) · [Original plan](IMPLEMENTATION_SPEC.md) · [Implementation history](../IMPLEMENTATION_PROGRESS.md)

## One chat interface, three ways to answer

**The source of the answer determines how the app should respond.** A general explanation needs evidence from the educational cards. A question about Maple needs Maple’s selected revision. A request to calculate proceeds needs confirmed amounts and an explicit formula.

| Try this | What the app does | Uses RAG? |
| --- | --- | --- |
| In Discover & Learn, ask “What does equity interest mean?” | Retrieves relevant cards and asks a language model to explain the concept with citations. | Yes |
| In Review & Analyze, select Maple and ask “What does equity mean?” | Looks up ACQ-03 and shows the recorded 70/30 split and its plain-language note. | No, local lookup |
| Select ACQ-03 and click **Explain this term** | Sends a generic question about equity through the educational pipeline. | Yes |
| In Structure & Create, enter “A will contribute 100K and B will contribute 200K.” | Python recognizes the shorthand and previews the two amounts. | No, local parsing |
| Enter a free-form reply the parser cannot interpret, with AI enabled. | The model proposes structured values for the active field. Python checks them. | No, LLM extraction |
| In Compare, ask “Compare equity.” | Matches ACQ-03 in the two selected revisions and displays both records. | No, local comparison |
| Ask “Net sale proceeds?” in Review & Analyze. | Python calculates the outcome from the selected revision. | No, local arithmetic |

**RAG** means retrieval-augmented generation. In this app, the model receives passages selected from a knowledge base to answer a question. **LLM** means large language model. Asking an LLM to turn a user’s sentence into structured fields requires no search through the cards. That distinction explains why two AI features use different pipelines.

## How the plan became the specification

The [two-day MVP plan](IMPLEMENTATION_SPEC.md) defined four activities for two fictional co-owners of one home. The [term catalog](TERM_UNIT_CATALOG.md) turned those activities into 11 decisions across acquisition, tenure and disposition. Each decision has a stable identifier, which lets the app connect a definition to a form field, a saved answer and a comparison row.

| Phase | Design question | Decision that shaped the app |
| --- | --- | --- |
| M1–M3 | How can users check an explanation? | Verify the provider, index one card per term, then show generated answers with expandable evidence. |
| M4–M4.1 | How can people work through a draft conversationally? | Use a guide beside editable forms. Track proposals, optional notes, confirmation and progression through the catalog. |
| [M4.2](IMPLEMENTATION_SPEC_M4.2.md) | How should the guide handle unexpected phrasing? | Try local rules first. Use structured model extraction for remaining replies and let the user review the interpretation. |
| [M4.3](IMPLEMENTATION_SPEC_M4.3.md) | How much financial information should a classroom user enter? | Ask for purchase price, assumed sale price and payoff. Derive the initial loan and generate illustrative expenses in Python. |
| [M4.4](IMPLEMENTATION_SPEC_M4.4.md) | How can we measure the 90% faithfulness goal? | Run a labeled evaluation, preserve evidence and review individual claims. Add a read-only Evaluation page. |
| [M5](IMPLEMENTATION_SPEC_M5.md) | How can users reproduce a result? | Calculate from confirmed revision data, compare compatible inputs and export Markdown or JSON. |
| [M5.1](IMPLEMENTATION_SPEC_M5.1.md) | How can someone learn before creating a draft? | Bundle two complete fictional examples with identical financial assumptions and different choices. |

## How a request travels through the app

```mermaid
flowchart TD
    UI["Streamlit workspace"] --> Q{"What did the user select?"}
    C1["11 cleaned cards"] -->|Index build| E1["OpenAI text-embedding-3-small via OpenRouter"]
    E1 --> I["Local NumPy index of 11 card vectors"]
    Q -->|Educational question| R["OpenAI text-embedding-3-small via OpenRouter"]
    R -->|One query vector| S1["Rank cards by cosine similarity"]
    I --> S1
    S1 -->|Up to five card texts| G["GPT-4.1 mini generates the answer"]
    G --> V["Check citation IDs and show evidence"]
    Q -->|Draft entry| P["Form or local parser"]
    P -->|Free-form reply with AI enabled| L["LLM extracts proposed fields"]
    L --> C["Python validation and user review"]
    P -->|Recognized input| C
    C --> W["Session working copy"]
    W -->|Save revision| S["Local JSON snapshots"]
    Q -->|Review or compare| D["Selected revisions"]
    S --> D
    B["Built-in Cedar and Maple examples"] --> D
    D --> F["Local lookup, calculations and exports"]
    Q -->|Evaluation| E["Read saved evaluation results"]
```

[app.py](../app.py) selects the workspace. [workspace.py](../shared_ownership/workspace.py) uses the current page, active field and explicit controls to route the request. The same chat box can therefore behave differently on different pages.

## 1. RAG for educational questions

### Which model creates the embeddings?

**OpenAI’s `text-embedding-3-small` creates the embeddings for both the educational cards and the search query.** The app calls this hosted model through OpenRouter. An embedding is a list of numbers called a vector. The model learns to represent related text with similar vectors, so a question about a “kitchen remodel” can match a card about “improvement approval.”

| Component | What it does in this app |
| --- | --- |
| LangChain Core | Holds the cleaned card text in `Document.page_content` and keeps IDs and reference links in metadata. |
| OpenAI Python SDK and OpenRouter | The SDK sends the text to OpenRouter’s API, which routes the request to the configured model. |
| `openai/text-embedding-3-small` | Converts each input text into one vector. The project’s index has 1,536 numbers per vector. |
| NumPy | Normalizes, stores and compares the vectors locally to rank the cards. |
| `openai/gpt-4.1-mini` | Reads the question and retrieved **text** to write a cited answer. The similarity vectors stay in the search step. |

The actual embedding call is in [`provider.embed()`](../shared_ownership/provider.py). Both indexing and search use it.

```python
response = client.embeddings.create(model=model, input=texts, encoding_format="float")
```

Here, `model` defaults to `openai/text-embedding-3-small` and `texts` is a list of strings. The app checks that the response contains one vector per input and puts the vectors back in input order so each one stays paired with the correct card.

### When does the app create vectors?

| Stage | Text sent to the embedding model | What happens to the result |
| --- | --- | --- |
| Index build | One batch of 11 cleaned card titles and teaching sections, including examples and limitations. Reference URLs stay in metadata. | [`index.build()`](../shared_ownership/index.py) saves an **11 × 1,536** matrix in `runtime/index/cards.npz`. Each row represents one card. A matching index can be reused without another embedding call. |
| Each educational search | One query string, including limited previous context when available. | [`index.retrieve()`](../shared_ownership/index.py) compares the **1,536-number query vector** with the 11 stored rows. The result is 11 similarity scores. The query vector is temporary. |

**Why use the same model twice?** The model defines what the coordinates in each vector mean together. Even two models that produce the same number of coordinates can represent text differently. If you change `EMBEDDING_MODEL`, the app detects the mismatch and requires a rebuild with `uv run --locked python -m shared_ownership.index build`. Changing only the answer model (`LLM_MODEL`) leaves the card vectors usable.

The local index saves repeated work, but a new educational search still needs an OpenRouter connection to embed the question. Looking up Maple’s saved equity split requires no embedding call.

### Retrieval pattern and why we chose it

The app uses **two-step RAG with a single dense retrieval pass**. First, Python searches the educational cards by meaning. Then the language model generates a cited answer from the selected passages. For a question that reaches retrieval, the app runs one search. The model does not decide whether to run additional searches.

| Entry point | What goes into the search |
| --- | --- |
| Discover & Learn | The question and, for a follow-up, limited context from the last question and cited topics. |
| Explain this term | A standard question built from the selected catalog term’s name. The draft’s values and notes stay local. |
| Ask reference cards | The typed question and active field name. |

All three paths use [the same retriever](../shared_ownership/index.py). Ordinary saved-draft queries take a different path. Python resolves a term ID and reads the selected revision directly. For example, Maple’s equity percentage must come from Maple’s record, even if an educational card mentions another percentage.

| Design choice | Why it fits the two-day MVP | Tradeoff |
| --- | --- | --- |
| Dense semantic search | Embeddings can match everyday wording such as “sign off on a remodel” to “improvement approval rights.” | Exact labels and unusual keywords may be harder to match. The educational search has no keyword or hybrid ranking stage. |
| One full card per term | A definition, its scope and its caveats stay together under one citation ID. | A narrow question can retrieve extra text. |
| Exact cosine search in NumPy | With just 11 cards, Python can score every card locally. Normalizing vectors makes the dot product `vectors @ query` equal cosine similarity. | Work grows with the number of cards. A much larger corpus would warrant measuring search time again. |
| Fixed top five, no reranker | One ranking supplies evidence for questions spanning several terms while keeping the prompt bounded. | Extra cards consume tokens and can distract the model. There is no minimum similarity threshold, so even an out-of-scope query can return five cards. |

### Why five cards? A real retrieval trace

The [original specification](IMPLEMENTATION_SPEC.md) set **k = 5** before evaluation. The [recorded M4.4 run](../evals/runs/20261218T064805988527Z.json) shows what that choice bought us. In E13, the user asked whether 60% ownership could coexist with 40% responsibility for financing and maintenance.

| Rank | Card returned | Expected evidence for E13? |
| --- | --- | --- |
| 1 | ACQ-02 · Financing responsibility | Yes |
| 2 | TEN-03 · Maintenance cost allocation | Yes |
| 3 | TEN-02 · Property carrying cost allocation | No |
| 4 | TEN-05 · Usage cost allocation | No |
| 5 | ACQ-03 · Equity interest | Yes |

**The equity card ranked fifth.** Cutting this ranking off at three would still count as a retrieval hit because at least one expected card appeared. Evidence recall for this question would drop from 3/3 to 2/3. This illustrates why we track both hit rate and recall.

Across all 13 answerable cases, the top five included every expected card. That result supports the choice on this small set. It does not establish an optimal value for k or show how an answer generated with fewer cards would read. To test a change, compare retrieval recall, claim support, abstention, latency and token use on fresh questions.

### How the app prepares the cards

1. [corpus.py](../shared_ownership/corpus.py) reads the local manifest and validates 11 English Markdown cards, their IDs and references. The cards contain 12 references from the CFPB, FTC, Cornell Legal Information Institute and Freddie Mac. The app does not crawl the linked websites.
2. A **chunk** is the unit returned by search. Each short card becomes one LangChain Core `Document` of roughly 180–215 words with no overlap. This keeps each explanation, example and limitations together.
3. [index.py](../shared_ownership/index.py) computes a SHA-256 fingerprint from the corpus and index settings. A mismatch blocks stale retrieval until the index is rebuilt.

### When someone asks a question

For “Who signs off on a kitchen remodel?”, the app embeds the question using the same model and ranks cards by cosine similarity. This allows “remodel” to match “improvement approval” even if the wording differs.

[chat.py](../shared_ownership/chat.py) passes up to five cards, the question and limited prior context to the chat model. It normally removes illustrative examples from the prompt unless the user asks for one. The model can answer, ask for clarification or abstain. Some ambiguous questions trigger a local clarification before retrieval.

Python checks that every returned statement cites IDs from the retrieved set. Streamlit displays the matching cards and their reference links. **A valid card ID proves that the card was retrieved. Whether its text supports the claim is a separate evaluation question.**

## 2. LLM extraction for draft entry

Consider “A will pay for all expenses.” The active field matters. When the guide is on financing responsibility, the intended update is ACQ-02 at A 100% and B 0%. Applying that answer to every expense category would change decisions the user has not made.

- [guide.py](../shared_ownership/guide.py) handles recognized phrases, percentages, amounts and commands locally.
- If a reply needs interpretation and AI is enabled, [extraction.py](../shared_ownership/extraction.py) supplies the active definition, reply and relevant prior value to the model. A JSON Schema constrains the response shape.
- [sheets.py](../shared_ownership/sheets.py) checks rules such as nonnegative amounts, allowed choices and a complete percentage pair totaling 100%. A well-formed response can still misunderstand the user, so the guide previews the proposal.
- The user can correct, confirm or retain a proposal. **Save revision** writes the working copy to disk. Only confirmed values participate in calculations.

The catalog defines valid inputs. The model interprets language. Python controls changes, and the user decides what to accept.

## 3. Local records, calculations and comparison

### Follow one term through the code

| Layer | Equity example | Purpose |
| --- | --- | --- |
| Educational card | `KB-ACQ-03` | Explains the concept and its limitations. |
| [JSON catalog](../data/term_catalog.json) | `ACQ-03`, percentage pair | Defines the input format and validation rule. |
| [Maple example](../shared_ownership/examples.py) | A 70%, B 30%, confirmed | Records this draft’s economic interests. |
| [Lookup](../shared_ownership/lookup.py) | “What is our equity split?” | Resolves the question to ACQ-03 and reads the selected record. |
| [Calculator](../shared_ownership/calculator.py) | Uses DIS-03 for proceeds | Keeps equity and the sale distribution independent. |

### Worked example

Cedar and Maple both use a $600,000 purchase price and $150,000 combined contributions. The derived initial loan is $450,000. The assumed payoff is a separate input that happens to be $450,000 in both examples.

| Confirmed choice or result | Cedar A / B | Maple A / B |
| --- | --- | --- |
| Capital contribution | $75,000 / $75,000 | $120,000 / $30,000 |
| Equity | 50% / 50% | 70% / 30% |
| Financing responsibility | 50% / 50% | 40% / 60% |
| Positive sale proceeds split | 50% / 50% | 60% / 40% |
| Cash received on sale | $118,000 / $118,000 | $141,600 / $94,400 |

Both examples have $700,000 − $14,000 selling cost − $450,000 payoff = **$236,000** in net proceeds. Maple gives A 60% of that amount because DIS-03 controls the calculation. Using the 70% equity share would overstate A’s proceeds by $23,600.

The calculator uses Decimal arithmetic, rounds A’s allocation half-up to cents and assigns B the balance. Partial monthly subtotals identify missing allocations. Owner differences are shown only when the relevant assumptions match. Generated costs are classroom illustrations.

### What survives a restart?

| Data | Location | Lifetime |
| --- | --- | --- |
| Working draft, previews and conversation | Streamlit session state | Can disappear when the session ends |
| Personal saved revisions | `runtime/sheets/<sheet_id>.<revision>.json` | Persist on the machine running Streamlit until removed |
| Cedar and Maple | `shared_ownership/examples.py` | Recreated from fixed definitions each run |
| Educational vector index | `runtime/index/cards.npz` | Reusable until its inputs change |
| Evaluation evidence | `evals/runs/` and `evals/reviews/` | Preserved for reproducible reporting |

[store.py](../shared_ownership/store.py) publishes each revision as a separate JSON file and prevents overwriting an existing revision. [export.py](../shared_ownership/export.py) creates downloads from the selected snapshot. Cloning creates a new identity. Personal snapshots are ignored by Git, so a repository push does not back them up.

## Technology stack

| Layer | Technology | Responsibility |
| --- | --- | --- |
| Runtime and dependencies | Python 3.14.7, uv, [pyproject.toml](../pyproject.toml), [uv.lock](../uv.lock) | Pin the environment and reproduce the installation. |
| Interface | Streamlit | Render the five workspaces, chat, forms, tables and downloads. |
| Model access | OpenAI Python SDK, OpenRouter, python-dotenv | Load configuration and call the hosted embedding and chat models through the OpenRouter endpoint. |
| Language model | `openai/gpt-4.1-mini` by default | Generate educational answers, interpret replies and judge the baseline evaluation in separate calls. |
| Retrieval | LangChain Core, `openai/text-embedding-3-small`, NumPy | Represent documents, embed text and rank local vectors. Python implements the retrieval flow. |
| Domain logic and storage | Python dataclasses, regular expressions, Decimal, JSON and local files | Validate terms, resolve questions, calculate money and preserve revisions. |
| Verification | pytest, Streamlit AppTest, labeled evaluation cases | Test software behavior and separately measure generated-answer quality. |

## What leaves the machine?

- **Index construction** sends the educational card text for embedding. A reusable index avoids repeated card embedding.
- **Educational Q&A** sends query text for embedding and the question, relevant context and selected evidence for generation. **Explain this term** constructs a question from the catalog name. **Ask reference cards** sends the user’s typed question and active field name.
- **Free-form interpretation** sends the reply, active definition and relevant prior value. Disable AI interpretation for local entry. Anything typed into a provider-bound question can itself disclose personal details.
- **Local operations** include ordinary record questions, calculations, comparisons, saving, downloads and viewing the existing Evaluation dashboard. The app does not embed saved term sheets. Use fictional data for this classroom project.

## What the tests establish

The M5.1 offline suite passed **185 tests**. Those tests check software behavior such as validation, saving and reopening drafts. The [M4.4 evaluation](EVALUATION_M4.4.md) measured the educational pipeline separately on 18 labeled questions.

Retrieval found a relevant card for all 13 answerable questions. The original model judge passed 30 grouped statements. A separate AI-assisted review found **94 of 100 individual claims supported**, above the 90% goal on this small set. No independent human review was recorded. The assistant abstained on only three of four required cases, answering a legal enforceability question in E17. See [failures and lessons](FAILURES_AND_LESSONS_M4.4.md).

## Five-minute learning exercise

1. Follow the [setup instructions](../README.md), then run `uv run --locked streamlit run app.py`.
2. In **Review & Analyze**, select Maple and ask “What does equity mean?” Find the saved percentage and note.
3. Select **ACQ-03** and click **Explain this term**. Open the cited card. This step requires the index and OpenRouter.
4. Ask “Net sale proceeds?” and inspect the formula. Identify which term supplied the split.
5. In **Compare**, put Cedar on the left and Maple on the right. Ask “Compare equity” and then “Compare proceeds.” Explain why those two rows differ.

For a shorter assignment-ready summary of ingestion and retrieval, see [The RAG Framework](RAG_FRAMEWORK.md).
