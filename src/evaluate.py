"""Run the test set through a RAG configuration and grade each answer with an LLM judge."""
from functools import lru_cache

import pandas as pd
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from src.rag import build_rag

REFUSAL = "I can't find that in the documents I have."
JUDGE_MODEL = "gpt-6.1-terra"  # a stronger model than the one being graded


class Grade(BaseModel):
    relevant: bool = Field(description="Answer addresses the question, or correctly says the documents don't cover it")
    correct: bool = Field(description="Answer agrees with the reference answer")
    hallucinated: bool = Field(description="Answer contains at least one claim the sources do not support")
    unsupported_claims: list[str] = Field(description="Any claims not supported by the sources")


JUDGE_PROMPT = """You are grading an answer from a document question-answering system.

Question: {question}
Reference answer (written by a person from the documents): {expected}

Sources the system was given:
{context}

System answer:
{answer}

Judge strictly. A claim is supported only if the sources state it or it follows directly from them."""


@lru_cache(maxsize=1)
def get_judge():
    """Created on first use, so importing this module doesn't need an API key."""
    return ChatOpenAI(model=JUDGE_MODEL).with_structured_output(Grade)


def is_refusal(answer):
    return REFUSAL.lower() in answer.lower()


def retrieval_hit(sources, filename, page):
    """True if any retrieved chunk comes from the expected file and (1-based) page."""
    return any(d.metadata["filename"] == filename and d.metadata["page"] + 1 == int(page) for d in sources)


def run_experiment(name, collection, k, prompt_version):
    questions = pd.read_csv("eval/questions.csv")
    ask = build_rag(collection=collection, k=k, prompt_version=prompt_version)
    rows = []
    for q in questions.itertuples():
        result = ask(q.question)
        refused = is_refusal(result["answer"])
        row = {"experiment": name, "id": q.id, "type": q.type, "answer": result["answer"], "refused": refused}
        if q.type == "out_of_scope":
            row["correct_refusal"] = refused
        else:
            row["hit"] = retrieval_hit(result["sources"], q.expected_filename, q.expected_page)
            grade = get_judge().invoke(JUDGE_PROMPT.format(
                question=q.question, expected=q.expected_answer,
                context=result["context"], answer=result["answer"]))
            row.update(grade.model_dump())
        rows.append(row)
        print(f"{name} {q.id} done")
    return pd.DataFrame(rows)


def summarise(df):
    answerable = df[df["type"] != "out_of_scope"]
    unanswerable = df[df["type"] == "out_of_scope"]
    return pd.Series({
        "retrieval_hit_rate": answerable["hit"].mean(),
        "answer_relevance": answerable["relevant"].mean(),
        "correctness": answerable["correct"].mean(),
        "hallucination_rate": answerable["hallucinated"].mean(),
        "correct_refusals": unanswerable["correct_refusal"].mean(),
        "false_refusals": answerable["refused"].mean(),
    })
