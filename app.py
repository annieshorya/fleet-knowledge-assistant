"""Streamlit demo. Run from the project root:  streamlit run app.py"""
import re
import time

import pandas as pd
import streamlit as st

from src.rag import build_rag

# Settings chosen in notebook 06
COLLECTION = "fleet_c1000"
K = 4
PROMPT_VERSION = "v3"

COUNTRIES = {"Both": None, "US": "US", "Australia": "AU"}
EXAMPLES = {  # button label: question asked
    "Lost work diary (Australia)":
        "How soon must a driver in Australia notify the NHVR that their work diary has been lost or stolen?",
    "Short-haul exception (US)": "Within what radius can a US driver use the short-haul exception?",
    "Correcting an EWD entry (Australia)": "Can an Australian driver correct an entry in an electronic work diary?",
    "ELD malfunction (US)": "What must a US driver do if their ELD malfunctions?",
}

st.set_page_config(page_title="Fleet Knowledge Assistant", page_icon="🚛", layout="centered")


@st.cache_resource  # build the pipeline once, not on every click
def get_ask():
    return build_rag(collection=COLLECTION, k=K, prompt_version=PROMPT_VERSION)


@st.cache_data
def load_sources():
    return pd.read_csv("data/sources.csv")


def cited_numbers(answer):
    """The [n] numbers the answer actually cites, e.g. "[1][3]" or "[1, 3]" -> {1, 3}."""
    return {int(n) for group in re.findall(r"\[([\d,\s]+)\]", answer) for n in re.findall(r"\d+", group)}


def show_answer(turn):
    st.markdown(turn["answer"])
    cited = cited_numbers(turn["answer"])
    if not turn["sources"]:
        return
    label = f"Sources: {len(cited)} cited of {len(turn['sources'])} retrieved" if cited else "Sources retrieved"
    with st.expander(label, expanded=False):
        for i, d in enumerate(turn["sources"], start=1):
            m = d.metadata
            country = "US" if m["jurisdiction"] == "US" else "Australia"
            title = f"[{m['title']}]({m['url']})" if m.get("url") else m["title"]
            used = " · **cited**" if i in cited else ""
            st.markdown(f"**[{i}]** {title} ({country}), page {m['page'] + 1} · {m['doc_date']}{used}")
            st.caption(d.page_content[:400].replace("\n", " ") + "…")
    st.caption(f"{turn['country']} documents · answered in {turn['seconds']:.1f} s")


def answer(question, country):
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Searching the documents..."):
            start = time.perf_counter()
            result = get_ask()(question, jurisdiction=COUNTRIES[country])
            seconds = time.perf_counter() - start
        turn = {"question": question, "answer": result["answer"], "sources": result["sources"],
                "country": country, "seconds": seconds}
        show_answer(turn)
    st.session_state.history.append(turn)


# ---------- Sidebar ----------
with st.sidebar:
    st.header("🚛 Fleet Knowledge Assistant")
    country = st.segmented_control(
        "Search documents from", list(COUNTRIES), default="Both",
        help="Pick one country to get a complete answer for it. 'Both' may answer for only one.",
    ) or "Both"

    sources = load_sources()
    with st.expander(f"The {len(sources)} documents it answers from"):
        for code, name in [("US", "US (FMCSA)"), ("AU", "Australia (NHVR)")]:
            st.markdown(f"**{name}**")
            for r in sources[sources["jurisdiction"] == code].itertuples():
                st.markdown(f"- [{r.title}]({r.url}) · {r.doc_date}")

    st.divider()
    if st.button("Clear conversation", use_container_width=True):
        st.session_state.history = []
        st.rerun()
    st.caption("Answers come only from these documents and may be out of date. Not legal advice.")

# ---------- Main ----------
st.session_state.setdefault("history", [])

st.title("Fleet Knowledge Assistant")
st.markdown("Ask about hours of service, work diaries and electronic logging devices in the **US** and **Australia**. "
            "Every answer cites the document and page it came from.")

for turn in st.session_state.history:
    with st.chat_message("user"):
        st.markdown(turn["question"])
    with st.chat_message("assistant"):
        show_answer(turn)

picked = None
if not st.session_state.history:
    st.markdown("##### Try one of these")
    cols = st.columns(2)
    for i, (label, q) in enumerate(EXAMPLES.items()):
        if cols[i % 2].button(label, key=f"example{i}", help=q, use_container_width=True):
            picked = q

typed = st.chat_input("Ask a question. Name the country for the best answer.")
question = typed or picked
if question:
    answer(question, country)
    st.rerun()  # redraw from history, so the example buttons disappear after the first question
