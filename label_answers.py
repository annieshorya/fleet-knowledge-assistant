"""Label 20 answers by hand to check the LLM judge (Phase 7, step 5).

Run from the project root:  streamlit run label_answers.py

The judge's verdicts are deliberately not loaded, so your labels stay blind.
Every save goes straight to eval/manual_labels.csv, so you can stop and come back.
"""
from pathlib import Path

import pandas as pd
import streamlit as st

from src.ingest import get_vector_store
from src.rag import format_docs

EXPERIMENT = "c1000_k4_v3"
COLLECTION, K = "fleet_c1000", 4
LABELS = Path("eval/manual_labels.csv")
COLUMNS = ["id", "my_hallucinated", "my_correct"]

st.set_page_config(page_title="Label answers", layout="wide")


@st.cache_data
def load_answers():
    """The same 20 rows notebook 06 picks (same seed), without any of the judge's columns."""
    detail = pd.read_csv("eval/results_detail.csv", usecols=["experiment", "id", "type", "answer"])
    run = detail[(detail["experiment"] == EXPERIMENT) & (detail["type"] != "out_of_scope")]
    sample = run.sample(20, random_state=1)[["id", "answer"]]
    return sample.merge(pd.read_csv("eval/questions.csv"), on="id")


@st.cache_data(show_spinner="Fetching the sources the system was given...")
def load_sources(question):
    return format_docs(get_vector_store(COLLECTION).similarity_search(question, k=K))


def read_labels():
    if not LABELS.exists():
        return pd.DataFrame(columns=COLUMNS)
    return pd.read_csv(LABELS)


answers = load_answers()
labels = read_labels()
done = set(labels["id"])

st.title("Label 20 answers")
st.progress(len(done & set(answers["id"])) / len(answers), f"{len(done & set(answers['id']))} of {len(answers)} labelled")

todo = [i for i in answers["id"] if i not in done]
if not todo:
    st.success("All done. In notebook 06, run only the cell that reads manual_labels.csv.")
    st.stop()

row = answers[answers["id"] == todo[0]].iloc[0]
left, right = st.columns(2)
with left:
    st.subheader(f"{row['id']}: {row['question']}")
    st.markdown("**System answer**")
    st.info(row["answer"])
    st.markdown("**Expected answer**")
    st.success(row["expected_answer"])

    with st.form(f"form_{row['id']}", clear_on_submit=True):
        hallucinated = st.radio(
            "Hallucinated? (does it say anything the sources on the right don't support?)",
            ["No", "Yes"], index=None, horizontal=True)
        correct = st.radio(
            "Correct? (does it agree with the expected answer?)",
            ["Yes", "No"], index=None, horizontal=True)
        if st.form_submit_button("Save and go to next"):
            if hallucinated is None or correct is None:
                st.error("Answer both questions first.")
            else:
                new = pd.DataFrame([[row["id"], hallucinated == "Yes", correct == "Yes"]], columns=COLUMNS)
                out = new if labels.empty else pd.concat([labels, new])
                out.to_csv(LABELS, index=False)
                st.rerun()
with right:
    st.subheader("Sources the system was given")
    st.text(load_sources(row["question"]))
