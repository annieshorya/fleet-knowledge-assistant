# Fleet Knowledge Assistant

Ask questions about US (FMCSA) and Australian (NHVR) heavy-vehicle rules and get answers that cite the document and page, or a plain refusal when the documents don't cover it.

<!-- ![Screenshot](docs/screenshot.png) -->

## The problem

Hours-of-service, logging-device and work-diary rules are spread across long regulatory documents, and the two jurisdictions use different numbers for similar ideas. A plain LLM answers these questions fluently, but it hasn't seen the documents and will invent rules that don't exist. This project retrieves the relevant passages first and makes the model answer only from them.

## Architecture

<!-- ![Architecture](docs/architecture.png) -->

**Indexing (once):** 10 PDFs listed in `data/sources.csv` → `PyPDFLoader` (one Document per page, with title, jurisdiction, date and URL metadata) → `RecursiveCharacterTextSplitter` (1,000 characters, 150 overlap) → `text-embedding-3-small` → ChromaDB collection `fleet_c1000` on disk.

**Answering one question:**
1. The question is embedded with the same embedding model.
2. Chroma returns the 4 nearest chunks.
3. Each chunk is numbered `[1]`–`[4]` with its title, jurisdiction, date and page.
4. The system prompt (`prompts/v3.txt`) plus the numbered sources and the question go to `gpt-6-luna`.
5. The answer cites `[n]`, which maps back to a document and page — or it returns the exact refusal sentence.

## Quick start

```bash
git clone <this repo>
cd fleet-knowledge-assistant
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        # then put your OpenAI API key in .env
```

Download the PDFs listed in `data/sources.csv` into `data/raw/` using the exact file names (they aren't committed — NHVR material is copyright). Then:

```bash
python -m src.ingest
streamlit run app.py
```

## Project layout

| Path | What it is |
|---|---|
| `src/ingest.py` | Load PDFs, chunk, embed, store in Chroma |
| `src/rag.py` | `build_rag()` → `ask(question)` returning answer, sources and context |
| `src/evaluate.py` | Run the test set, LLM-judge grading, summary metrics |
| `prompts/` | `v1`–`v3` system prompts and change log |
| `notebooks/01–06` | Baseline, chunking, embeddings, RAG chain, prompts, evaluation |
| `eval/` | Test questions, manual labels, results |
| `app.py` | Streamlit demo |

## Design decisions

- **Chunk size:** _fill in from Phase 7 — compared 500 / 1000 / 1500 on retrieval hit rate._
- **k = 4:** more chunks raise the chance of including the answer but add noise, cost and latency.
- **Models:** `gpt-6-luna` for answers (cheapest current model), `gpt-6.1-terra` as judge, `text-embedding-3-small` for embeddings.
- **Prompts:** see `prompts/README.md`.

## Evaluation

_Fill in after Phase 7: method, the results table from `eval/results.csv`, judge agreement with 20 manual labels, sample-size caveat._

## Limitations

- Tables in PDFs are extracted as scrambled text.
- US and Australian chunks can be mixed in one retrieval.
- Answers are only as current as the document dates.
- Not legal advice.

## Next steps

_Pick two from: jurisdiction filter, hybrid BM25 + vector search, reranking, prompt-injection test set._
