# Fleet Knowledge Assistant

Ask questions about US (FMCSA) and Australian (NHVR) heavy-vehicle rules and get answers that cite the document and page, or a plain refusal when the documents don't cover it.

![The app answering a question, with its sources](docs/screenshot.png)

▶️ **[Watch the 90-second demo](docs/demo.mp4)**: cited answers, suggested questions, the question history and a partial refusal.

## The problem

Hours-of-service, logging-device and work-diary rules are spread across long regulatory documents, and the two countries use different numbers for similar ideas. A plain LLM answers fluently whether or not it's right. Asked how long an Australian solo driver can work before resting, it said 5½ hours. The limit is 5¼ hours of work in any 5½-hour period. This project finds the relevant passages first and tells the model to answer only from them.

## Architecture

![Architecture diagram](docs/architecture.png)

**Answering one question:**
1. The question is embedded with the same model as the documents (`text-embedding-3-small`).
2. ChromaDB returns the 4 nearest chunks.
3. Each chunk is numbered `[1]` to `[4]` with its title, country, date and page.
4. The instructions (`prompts/v3.txt`), numbered sources and question go to `gpt-6-luna`.
5. The answer cites `[n]`, which maps back to a document and page, or it returns a fixed refusal sentence.

Answers took 2.6 seconds on average (5 questions, prompt v1).

## Quick start

Needs Python 3.12 or newer (built on 3.14) and an OpenAI API key.

```bash
git clone https://github.com/annieshorya/fleet-knowledge-assistant.git
cd fleet-knowledge-assistant
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Put your OpenAI API key in `.env`. Then download the PDFs listed in `data/sources.csv` into `data/raw/` using the exact file names. They aren't committed because NHVR material is copyright. One is a Word file to save as PDF, and the AFM page is a web page saved as PDF. Then:

```bash
python -m src.ingest
streamlit run app.py
```

The app opens at http://localhost:8501. Pick a country in the sidebar, or leave it on Both, then type a question or click an example. Each answer lists the sources it cited, and you can open every retrieved passage. After each answer it suggests three more tested questions. The sidebar lists your questions: click one from this conversation to jump to its answer, or ask an earlier one again. Thumbs up or down saves a rating. Questions and ratings are saved in `eval/question_log.csv` and `eval/feedback.csv`, which stay on your computer.

## Project layout

| Path | What it is |
|---|---|
| `src/ingest.py` | Load PDFs, chunk, embed, store in Chroma |
| `src/rag.py` | `build_rag()` → `ask(question)` returning answer, sources and context |
| `src/evaluate.py` | Run the test set, LLM-judge grading, summary metrics |
| `prompts/` | `v1`–`v3` system prompts and change log |
| `notebooks/01–06` | Baseline, chunking, embeddings, RAG chain, prompts, evaluation |
| `eval/` | Test questions, manual labels, results |
| `app.py` | Streamlit app: chat, country filter, example questions, cited sources, suggested questions, question history, ratings |
| `label_answers.py` | Page for hand-labelling answers to check the judge |

## Design decisions

- **Chunk size 1,000 characters, 150 overlap:** beat 500 and 1,500 on both retrieval hit rate and correctness (below).
- **k = 4:** more chunks raise the chance of including the answer but add noise, cost and latency. I haven't tested other values.
- **Models:** `gpt-6-luna` answers because it's cheap; a stronger model, `gpt-6.1-terra`, grades it.
- **Prompt v3:** chosen for reliable refusals and citations. See [prompts/README.md](prompts/README.md).

## Evaluation

40 questions: 24 factual, 4 two-part, 6 that don't name a country and 6 the documents don't cover. A stronger model grades each answer against a reference answer and the retrieved sources.

| Setup | Right page retrieved | Correct | Hallucinated | Out-of-scope refused | Wrongly refused |
|---|---|---|---|---|---|
| 1,000 chunks, prompt v1 | 91% | 94% | 12% | 0% | 0% |
| **1,000 chunks, prompt v3** | **91%** | **91%** | **12%** | **100%** | **0%** |
| 500 chunks, prompt v3 | 85% | 74% | 12% | 100% | 15% |
| 1,500 chunks, prompt v3 | 88% | 76% | 21% | 100% | 6% |

- **The weak spot is questions that don't name a country.** With the chosen setup, all 28 factual and two-part questions were correct, but only 3 of 6 no-country ones.
- **The prompt fixed refusals, not hallucinations.** Exact refusals went from 0 of 6 to 6 of 6. The hallucination rate didn't change, and all four v3 cases are one prompt flaw: the "Based on documents dated…" line can give the wrong date.
- **I checked the judge against 20 answers I labelled blind.** It agreed on correctness for 18 of 20. Both misses were no-country questions answered for one country, which the judge accepted and I didn't, so the correctness figure is a little generous. It agreed on hallucination for 15 of 20, and 4 of the 5 misses were the date line, which the judge counted and I didn't.
- **Small sample:** one question is about 3 percentage points, so small gaps are noise.

## Limitations

- **Tables lose their headings.** Asked how long a driver can work before a break, the app gave the Basic Fatigue Management limit (6 hours) as if it applied to every Australian solo driver.
- **Some Australian documents may be out of date.** The law changed on 1 August 2026, and several of these documents are from 2018 and 2021.
- **Four chunks often cover only one country**, so a question that applies to both can get half an answer. In the app, picking a country in the sidebar avoids this; the evaluation used no filter.
- **Exact section numbers** such as 395.3(a)(2) are found poorly.
- Not legal advice.

## Next steps

1. **Search each country separately** when a question doesn't name one, and combine the answers. The app's manual country filter is a first step; doing it automatically targets the weakest group in the evaluation.
2. **Add keyword search (BM25)** alongside embeddings, to find exact section numbers.
