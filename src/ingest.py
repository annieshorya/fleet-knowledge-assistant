"""Load the fleet PDFs, split them into chunks, embed them and store them in ChromaDB.

Run from the project root:  python -m src.ingest
"""
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv(override=True)  # .env wins over a stale or empty OPENAI_API_KEY already in the environment

RAW_DIR = Path("data/raw")
SOURCES_CSV = Path("data/sources.csv")
EMBEDDING_MODEL = "text-embedding-3-small"
MIN_PAGE_CHARS = 50  # pages shorter than this are blank or contents pages
ADD_BATCH_SIZE = 500  # Chroma rejects very large single inserts


def load_sources():
    """Read sources.csv as text, so blank cells become "" instead of NaN (Chroma can't store NaN)."""
    return pd.read_csv(SOURCES_CSV, dtype=str, keep_default_na=False)


def load_documents():
    """Load every PDF listed in sources.csv, one Document per page."""
    sources = load_sources()
    missing = [f for f in sources["filename"] if not (RAW_DIR / f).exists()]
    if missing:
        raise FileNotFoundError(f"Download these into {RAW_DIR}/ first: {missing}")

    pages = []
    for row in sources.itertuples():
        for page in PyPDFLoader(str(RAW_DIR / row.filename)).load():
            page.metadata.update({
                "filename": row.filename,
                "title": row.title,
                "jurisdiction": row.jurisdiction,
                "doc_date": row.doc_date,
                "url": row.url,
            })
            pages.append(page)
    return pages


def split_documents(pages, chunk_size=1000, chunk_overlap=150):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        add_start_index=True,  # remembers where in the page each chunk starts
    )
    return splitter.split_documents(pages)


def get_vector_store(collection_name="fleet_c1000"):
    embeddings = OpenAIEmbeddings(model=EMBEDDING_MODEL)
    return Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory="chroma_db",
    )


def chunk_id(chunk):
    """Stable ID: same file, page and offset always gives the same ID."""
    m = chunk.metadata
    return f"{m['filename']}|p{m['page']}|{m['start_index']}"


def build_index(chunk_size=1000, chunk_overlap=150):
    pages = [p for p in load_documents() if len(p.page_content.strip()) >= MIN_PAGE_CHARS]
    chunks = split_documents(pages, chunk_size, chunk_overlap)
    collection_name = f"fleet_c{chunk_size}"
    store = get_vector_store(collection_name)
    store.reset_collection()  # start clean so re-running never duplicates chunks

    ids = [chunk_id(c) for c in chunks]
    for start in range(0, len(chunks), ADD_BATCH_SIZE):
        end = start + ADD_BATCH_SIZE
        store.add_documents(chunks[start:end], ids=ids[start:end])

    print(f"Indexed {len(chunks)} chunks into {collection_name}")
    return store


if __name__ == "__main__":
    build_index()
