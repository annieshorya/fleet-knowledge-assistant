"""Streamlit demo. Run from the project root:  streamlit run app.py"""
import csv
import random
import re
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from src.rag import build_rag

# Settings chosen in notebook 06
COLLECTION = "fleet_c1000"
K = 4
PROMPT_VERSION = "v3"

REFUSAL = "I can't find that in the documents I have."
FEEDBACK_FILE = Path("eval/feedback.csv")
QUESTION_LOG = Path("eval/question_log.csv")  # every question asked, kept between visits (git-ignored)
COUNTRIES = {"Both": None, "US": "US", "Australia": "AU"}
EXAMPLES = {  # button label: question asked
    "Lost work diary (Australia)":
        "How soon must a driver in Australia notify the NHVR that their work diary has been lost or stolen?",
    "Short-haul exception (US)": "Within what radius can a US driver use the short-haul exception?",
    "Correcting an EWD entry (Australia)": "Can an Australian driver correct an entry in an electronic work diary?",
    "ELD malfunction (US)": "What must a US driver do if their ELD malfunctions?",
}
USER_AVATAR = ":material/person:"
BOT_AVATAR = ":material/local_shipping:"

st.set_page_config(page_title="Fleet Knowledge Assistant", page_icon="🚛", layout="centered")


@st.cache_resource  # build the pipeline once, not on every click
def get_ask(code_version):
    # code_version is src/rag.py's last-modified time, so editing that file rebuilds the pipeline
    return build_rag(collection=COLLECTION, k=K, prompt_version=PROMPT_VERSION)


@st.cache_data
def load_sources():
    return pd.read_csv("data/sources.csv")


@st.cache_data
def load_suggestions():
    """Tested questions the app answered correctly (factual and two-part, q01-q28), with their country."""
    q = pd.read_csv("eval/questions.csv")
    return q[q["type"].isin(["factual", "two_part"])][["question", "jurisdiction"]]


def suggest_next(n=3):
    """Up to n unasked suggestions: mostly the same country as the last question, plus one from the other."""
    history = st.session_state.history
    asked = {t["question"] for t in history}
    pool = load_suggestions()
    pool = pool[~pool["question"].isin(asked)]
    last = history[-1]
    countries = [d.metadata["jurisdiction"] for d in last["sources"]]
    home = COUNTRIES[last["country"]] or max(set(countries), key=countries.count, default="US")
    rng = random.Random(len(history))  # same suggestions on every redraw, new ones after each question
    same = pool[pool["jurisdiction"] == home]["question"].tolist()
    other = pool[pool["jurisdiction"] != home]["question"].tolist()
    picks = rng.sample(same, min(n - 1, len(same))) + rng.sample(other, min(1, len(other)))
    return picks[:n]


def read_question_log():
    if not QUESTION_LOG.exists():
        return []
    return pd.read_csv(QUESTION_LOG)["question"].dropna().tolist()


def log_question(question, country):
    new_file = not QUESTION_LOG.exists()
    with QUESTION_LOG.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["time", "country", "question"])
        writer.writerow([datetime.now().isoformat(timespec="seconds"), country, question])


def short(text, limit=60):
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def cited_numbers(answer):
    """The [n] numbers the answer actually cites, e.g. "[1][3]" or "[1, 3]" -> {1, 3}."""
    return {int(n) for group in re.findall(r"\[([\d,\s]+)\]", answer) for n in re.findall(r"\d+", group)}


def split_footer(answer):
    """Separate the "Based on documents dated ..." line from the answer itself."""
    match = re.search(r"\n*\s*Based on documents dated.*$", answer, flags=re.S)
    return (answer[:match.start()].strip(), match.group().strip()) if match else (answer.strip(), "")


def badge_citations(text):
    """Show [1] or [1, 3] as small blue badges."""
    return re.sub(r"\[([\d,\s]+)\]", lambda m: " ".join(f":blue-badge[{n}]" for n in re.findall(r"\d+", m.group(1))), text)


def save_feedback(index):
    turn = st.session_state.history[index]
    rating = st.session_state.get(f"feedback{index}")
    if rating is None:
        return
    new_file = not FEEDBACK_FILE.exists()
    with FEEDBACK_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["time", "country", "question", "answer", "helpful"])
        writer.writerow([datetime.now().isoformat(timespec="seconds"), turn["country"],
                         turn["question"], turn["answer"], bool(rating)])


def source_line(i, d, cited):
    m = d.metadata
    country = "US" if m["jurisdiction"] == "US" else "Australia"
    title = f"[{m['title']}]({m['url']})" if m.get("url") else m["title"]
    mark = " :blue-badge[cited]" if i in cited else ""
    return f":blue-badge[{i}] {title} ({country}), page {m['page'] + 1} · {m['doc_date']}{mark}"


def show_answer(turn, index):
    body, footer = split_footer(turn["answer"])
    if body.startswith(REFUSAL):
        st.info(f"{REFUSAL} Try picking a country in the sidebar or rephrasing the question.",
                icon=":material/search_off:")
    else:
        st.markdown(badge_citations(body))

    cited = cited_numbers(body)
    sources = turn["sources"]
    if cited and not body.startswith(REFUSAL):
        st.markdown("**Cited:** " + " · ".join(
            f"[{sources[i - 1].metadata['title']}]({sources[i - 1].metadata.get('url', '')}) p. {sources[i - 1].metadata['page'] + 1}"
            for i in sorted(cited) if 0 < i <= len(sources)))
    with st.expander(f"Read the {len(sources)} retrieved passages", icon=":material/menu_book:"):
        for i, d in enumerate(sources, start=1):
            st.markdown(source_line(i, d, cited))
            st.caption(d.page_content[:500].replace("\n", " ") + "…")

    left, right = st.columns([4, 1], vertical_alignment="center")
    left.caption(f"{footer + ' · ' if footer else ''}Searched: {turn['country']} · {turn['seconds']:.1f} s")
    with right:
        st.feedback("thumbs", key=f"feedback{index}", on_change=save_feedback, args=(index,))


def answer(question, country):
    with st.chat_message("user", avatar=USER_AVATAR):
        st.markdown(question)
    with st.chat_message("assistant", avatar=BOT_AVATAR):
        with st.spinner("Searching the documents..."):
            start = time.perf_counter()
            try:
                result = get_ask(Path("src/rag.py").stat().st_mtime)(question, jurisdiction=COUNTRIES[country])
            except Exception as e:  # show a readable message instead of a traceback
                st.error(f"Couldn't get an answer: {e}\n\nCheck your internet connection and the API key in `.env`.",
                         icon=":material/error:")
                return False
            seconds = time.perf_counter() - start
    st.session_state.history.append({"question": question, "answer": result["answer"],
                                     "sources": result["sources"], "country": country, "seconds": seconds})
    log_question(question, country)
    return True


# ---------- Sidebar ----------
with st.sidebar:
    st.header("Fleet Knowledge Assistant")
    country = st.segmented_control(
        "Search documents from", list(COUNTRIES), default="Both",
        help="Pick one country to get a complete answer for it. 'Both' may answer for only one.",
    ) or "Both"
    if country == "Both":
        st.caption("Tip: if your question is about one country, pick it here.")

    st.subheader("Your questions")
    history = st.session_state.setdefault("history", [])
    if history:
        st.caption("This conversation (click to jump to the answer)")
        st.markdown("\n".join(f"{i}. [{short(t['question'])}](#turn-{i})" for i, t in enumerate(history, start=1)))
    earlier = list(dict.fromkeys(reversed(read_question_log())))  # newest first, no repeats
    earlier = [q for q in earlier if q not in {t["question"] for t in history}][:10]
    if earlier:
        with st.expander(f"Earlier questions ({len(earlier)})", icon=":material/history:"):
            st.caption("Click one to ask it again.")
            for j, q in enumerate(earlier):
                if st.button(short(q, 70), key=f"earlier{j}", help=q, use_container_width=True):
                    st.session_state.pending = q
            if st.button("Forget earlier questions", icon=":material/delete_history:", key="forget"):
                QUESTION_LOG.unlink(missing_ok=True)
                st.rerun()
    if not history and not earlier:
        st.caption("Questions you ask will be listed here.")

    sources_df = load_sources()
    with st.expander(f"The {len(sources_df)} documents it answers from", icon=":material/description:"):
        for code, name in [("US", "US (FMCSA)"), ("AU", "Australia (NHVR)")]:
            st.markdown(f"**{name}**")
            for r in sources_df[sources_df["jurisdiction"] == code].itertuples():
                st.markdown(f"- [{r.title}]({r.url}) · {r.doc_date}")

    with st.expander("How it works", icon=":material/info:"):
        st.markdown(
            "1. Your question is matched against 1,557 passages from the documents.\n"
            "2. The 4 closest passages go to the model with instructions to use only them.\n"
            "3. Every sentence cites a passage, or it says it can't find the answer.\n\n"
            "In testing on 40 questions, a grading model marked 91% of answers correct."
        )

    st.divider()
    if st.button("Clear conversation", icon=":material/delete:", use_container_width=True):
        st.session_state.history = []
        st.rerun()
    st.caption("Answers come only from these documents and may be out of date. Not legal advice.")

# ---------- Main ----------
st.session_state.setdefault("history", [])

st.title("Fleet Knowledge Assistant")
st.markdown("Ask about hours of service, work diaries and electronic logging devices in the **US** and **Australia**. "
            "Every answer cites the document and page it came from.")
st.caption("10 regulator documents · 298 pages · US (FMCSA) and Australia (NHVR)")

for i, turn in enumerate(st.session_state.history):
    st.markdown(f'<div id="turn-{i + 1}"></div>', unsafe_allow_html=True)  # target for the sidebar links
    with st.chat_message("user", avatar=USER_AVATAR):
        st.markdown(turn["question"])
    with st.chat_message("assistant", avatar=BOT_AVATAR):
        show_answer(turn, i)

picked = st.session_state.pop("pending", None)
if st.session_state.history:
    suggestions = suggest_next()
    if suggestions:
        st.markdown("##### You could also ask")
        for i, q in enumerate(suggestions):
            if st.button(q, key=f"next{len(st.session_state.history)}_{i}", icon=":material/arrow_forward:",
                         use_container_width=True):
                picked = q
else:
    st.markdown("##### Try one of these")
    cols = st.columns(2)
    for i, (label, q) in enumerate(EXAMPLES.items()):
        if cols[i % 2].button(label, key=f"example{i}", help=q, use_container_width=True):
            picked = q

typed = st.chat_input("Ask a question. Name the country for the best answer.")
question = typed or picked
if question and answer(question, country):
    st.rerun()  # redraw from history, so the example buttons disappear after the first question
