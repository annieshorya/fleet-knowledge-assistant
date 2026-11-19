"""Streamlit demo. Run from the project root:  streamlit run app.py"""
import streamlit as st

from src.rag import build_rag

# Update these to the settings that won in Phase 7.
COLLECTION = "fleet_c1000"
K = 4
PROMPT_VERSION = "v3"

st.set_page_config(page_title="Fleet Knowledge Assistant")
st.title("Fleet Knowledge Assistant")
st.caption("Answers from 10 FMCSA (US) and NHVR (Australia) documents. Not legal advice.")


@st.cache_resource  # build the pipeline once, not on every click
def get_ask():
    return build_rag(collection=COLLECTION, k=K, prompt_version=PROMPT_VERSION)


question = st.text_input("Ask about hours of service, work diaries or electronic logging devices")

if question:
    with st.spinner("Searching the documents..."):
        result = get_ask()(question)
    st.markdown(result["answer"])
    with st.expander("Sources used"):
        for i, d in enumerate(result["sources"], start=1):
            m = d.metadata
            title = f"[{m['title']}]({m['url']})" if m.get("url") else m["title"]
            st.markdown(f"**[{i}] {title}**, page {m['page'] + 1} ({m['jurisdiction']}, {m['doc_date']})")
            st.caption(d.page_content[:400])
