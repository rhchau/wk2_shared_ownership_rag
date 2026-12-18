# Shared Ownership RAG Assistant — The Framework

| Field | Fill in |
| --- | --- |
| **Use case (one line)** | Prospective home co-owners use a Streamlit chat assistant to ask “How can we split ownership, expenses and sale proceeds?” while drafting and comparing non-binding term sheets. |
| **Corpus** | The project maintainer curates 11 original English Markdown cards, one per term, with 12 references from the CFPB, FTC, Cornell Legal Information Institute and Freddie Mac. The cards are the source of truth for explanations, the JSON catalog defines valid terms, and saved JSON revisions record each draft’s values. |
| **Ingestion + cleaning** | A Python loader reads only the local Markdown files listed in a JSON manifest and validates their paths, IDs, headings and reference links. It normalizes whitespace, separates metadata and URLs from the text, and preserves headings, examples and limitations. |
| **Ingestion + freshness** | The maintainer updates the cards and manually rebuilds the index after changes, with no scheduled refresh or time-based freshness SLA. Before retrieval, the app checks a SHA-256 fingerprint and blocks stale results until the index is rebuilt. |
| **Chunking + embedding** | Each card forms one topic-based chunk of roughly 180–215 words with zero overlap, keeping each term’s definition, example and limitations together. The app uses `openai/text-embedding-3-small` through OpenRouter for both cards and queries to match paraphrased questions at low cost. |
| **Retrieve** | Two-step RAG uses one dense search over 11 cards in a local NumPy index, ranking 1,536-dimensional vectors by cosine similarity to match paraphrases. The top five accommodate questions spanning several terms, as [E13’s fifth-ranked equity card illustrates](APP_ARCHITECTURE.md#why-five-cards-a-real-retrieval-trace). |
