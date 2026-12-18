"""Retrieve the closest chunks and have the LLM answer from them with [n] citations."""
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from src.ingest import get_vector_store

load_dotenv(override=True)  # .env wins over a stale or empty OPENAI_API_KEY already in the environment
CHAT_MODEL = "gpt-6-luna"


def load_prompt(version):
    system_text = Path(f"prompts/{version}.txt").read_text(encoding="utf-8")
    return ChatPromptTemplate.from_messages([("system", system_text), ("human", "{question}")])


def format_docs(docs):
    """Number each chunk [1], [2]... with its title, jurisdiction, date and page (1-based)."""
    blocks = []
    for i, d in enumerate(docs, start=1):
        m = d.metadata
        header = f"[{i}] {m['title']} ({m['jurisdiction']}, {m['doc_date']}), page {m['page'] + 1}"
        blocks.append(f"{header}\n{d.page_content}")
    return "\n\n".join(blocks)


def build_rag(collection="fleet_c1000", k=4, prompt_version="v1"):
    store = get_vector_store(collection)
    retriever = store.as_retriever(search_kwargs={"k": k})
    answer_chain = load_prompt(prompt_version) | ChatOpenAI(model=CHAT_MODEL) | StrOutputParser()

    def ask(question, jurisdiction=None):
        """jurisdiction="US" or "AU" searches only that country's documents; None searches all."""
        if jurisdiction:
            docs = store.similarity_search(question, k=k, filter={"jurisdiction": jurisdiction})
        else:
            docs = retriever.invoke(question)
        context = format_docs(docs)
        answer = answer_chain.invoke({"context": context, "question": question})
        return {"question": question, "answer": answer, "sources": docs, "context": context}

    return ask
