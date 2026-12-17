# Learning log

After each session: what I did, what broke, what I learned.

## 2026-11-16 · Phase 0: project skeleton
- **Did:** Set up the folder structure, `.venv`, `.gitignore`, `.env.example`, the `src/` modules (ingest, rag, evaluate), prompts v1–v3, the Streamlit app and notebook templates. Code was generated with Claude Code from my build plan; I'm working through each file to be able to explain it line by line.
- **Broke:** Only Python 3.14 was installed, not the 3.12 the plan assumed. All packages installed fine on 3.14.
- **Learned:** Secrets live in `.env`, which `.gitignore` excludes, with a committed `.env.example` showing what to set. Blank CSV cells become NaN in pandas, and Chroma can't store NaN, so `sources.csv` is read as text.

## 2026-11-19 · Git
- **Did:** Initialised the git repo and made the first commit (25 files), kept private for now.
- **Broke:** `git` wasn't on my PATH. GitHub Desktop has its own copy, which already had my name set.
- **Learned:** Check what's staged before the first commit: no `.env`, `.venv`, PDFs (copyright) or `chroma_db/`. Going public later still shows the full commit history, so the only reason to wait is that the repo looks unfinished.

## 2026-11-30 · Phases 1–2: baseline and documents
- **Did:** Ran the plain-LLM baseline (notebook 01) and saved five answers to `eval/baseline_no_rag.md`. Downloaded the 10 PDFs and filled every URL and date in `sources.csv`. Added `load_dotenv(override=True)` so `.env` wins over a stale or empty `OPENAI_API_KEY` already set in the environment.
- **Broke:** —
- **Learned:** The baseline sounds confident and specific (it even cites 49 CFR § 395.26), but nothing it says is checked against my documents. For "rule 47B" it said it couldn't identify the rule rather than inventing one.

## 2026-11-30 · Phase 3: loading and chunking (notebook 02)
- **Did:** Loaded all 10 PDFs: 265 pages, about 1.13 million characters.
- **Broke:** The first cell printed 507 red warnings: "fontTools is required to fully parse the encoding of a CFF Type1 font". The cell still finished, so they were warnings, not errors.
- **Learned:** pypdf needs the optional `fonttools` package to decode some fonts, mostly in the FMCSA PDFs. Without it, text in those fonts can come out wrong. Installing `fonttools` brought warnings to zero with the same page count, and I added it to `requirements.txt`. Lesson: a warning flood isn't always fatal, but read it, because it can quietly lower data quality. Also: restart the kernel after installing a package.

## 2026-11-30 · Phase 4: embeddings and ChromaDB (notebook 03)
- **Did:** Built the `fleet_c1000` index with `python -m src.ingest` and looked at what Chroma wrote to disk.
- **Broke:** —
- **Learned:** Chroma stores text, IDs and metadata in `chroma.sqlite3`, and the vectors in a separate HNSW index folder per collection (`data_level0.bin` holds the vectors and neighbour links; `index_metadata.pickle` maps index positions back to chunk IDs). Chroma reports **distance**, so lower means closer. `chroma_db/` can be deleted and rebuilt for under 1 cent, which is why it isn't committed. Never load a pickle from an untrusted source: it can run code.

## 2026-11-30 · Phase 5: RAG chain (notebook 04)
- **Did:** Ran `ask()` with prompt v1, k = 4, on the five baseline questions. Checked citations against the PDFs and filled in the baseline-vs-RAG table. Average latency 2.9 s per question; the first call took 6.4 s, including setup.
- **Broke:**
  - **Wrong country (AU rest break):** all four retrieved chunks were US (FMCSA), yet the model answered "5½ hours" from its own training. I first logged this as correct. **Correction (11 December):** it was wrong and not grounded. The limit is 5¼ hours of work in any 5½-hour period.
  - **Wrong document (EWD malfunction):** retrieval returned the EWD Standards, which are written for EWD vendors, instead of the EWD Guideline for Drivers, so the answer described what the device must do rather than what the driver should do.
  - **Duplicate chunks:** overlapping chunks from the same page took several of the 4 slots (EWD Standards p.7 three times).
  - **No exact refusal (rule 47B):** v1 correctly said the sources don't cover it, but not in the exact sentence my evaluation matches on.
- **Learned:** A confident answer can ignore its sources entirely, and that's a hallucination by my definition whether or not it happens to be right. v1 has no "use only the sources" rule, which is what v2 adds. Retrieval failures (wrong country, wrong document) can't be fixed by the prompt alone; the jurisdiction filter stretch goal targets the first one.

## 2026-12-11 · Phases 2–7: fixed documents, prompts, evaluation
- **Did:** Replaced the 3-page web print of the National Driver Work Diary with the real 36-page PDF, relabelled the AFM document as the web page it is, and rebuilt the index (1,557 chunks). Ran the prompt comparison and the four evaluation experiments. Best setup: 1000-character chunks, k = 4, prompt v3. Claude Code helped write up the notes and findings.
- **Broke:**
  - **My own "correct" note was wrong:** the rest-break answer had no source behind it, and the real diary contradicted it.
  - **My prompt caused the "hallucinations":** all four flagged v3 answers were flagged only for the date footer v3 asks for.
  - **Wrong Python:** running `jupyter.exe` used the system Python instead of `.venv`, which brought back the fontTools warnings. `python -m nbconvert` from `.venv` fixed it.
- **Learned:** Check the documents before blaming retrieval, because no setting can find a rule that isn't there. Read the failures, not just the rate: 12% before and after hid two different problems.

## 2026-12-17
- **Did:** Labelled 20 answers blind and compared them with the judge: 90% agreement on correctness, 75% on hallucination.
- **Learned:** The judge is too lenient when a question needs both countries and the answer covers one. Most hallucination disagreements were about the date line, so I need to decide whether that line counts as a claim before trusting the hallucination rate.
