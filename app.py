"""Local Streamlit workspace for the shared ownership class demo."""

from urllib.parse import urlsplit

import streamlit as st

from shared_ownership import chat

st.set_page_config(page_title="Shared Ownership • Discover & Learn", page_icon="🏡")
st.caption("SHARED OWNERSHIP   /   EDUCATIONAL WORKSPACE")
st.title("Discover & Learn")
st.write("Explore how two people might share a primary residence.")
st.caption("Use fictional details only. Questions go to OpenRouter. This class model "
           "is non-binding and does not provide legal or financial advice.")

if "turns" not in st.session_state:
    st.session_state.turns = []
turns = st.session_state.turns


def show_reply(reply):
    with st.chat_message("assistant"):
        st.text(reply.text)
        for doc in reply.citations:
            meta = doc.metadata
            with st.expander(f"{meta['card_id']} · {meta['title']} · {meta['section']}"):
                st.text(doc.page_content)
                st.caption("External references for general concepts")
                for url in meta["reference_urls"]:
                    source = urlsplit(url)
                    label = source.path.strip("/").split("/")[-1].replace("-", " ").replace("_", " ")
                    st.page_link(url, label=f"{source.hostname} · {label}")


if st.button("Clear conversation"):
    turns.clear()

if not turns:
    st.info("Try asking “Who needs to sign off on a major kitchen remodel?”")

for question, reply in turns:
    st.chat_message("user").text(question)
    show_reply(reply)

if question := st.chat_input("Ask about funding, living together or planning an exit", max_chars=1000):
    st.chat_message("user").text(question)
    previous = ""
    if turns:
        last_question, last_reply = turns[-1]
        topics = ", ".join(doc.metadata["title"] for doc in last_reply.citations)
        previous = f"{topics} — {last_question}"
    try:
        with st.spinner("Checking the reference cards…"):
            reply = chat.ask(question, previous)
    except ValueError as exc:
        st.error(str(exc))
    except OSError:
        st.error("Cannot read the local reference files. Check the corpus and rebuild the index.")
    else:
        turns.append((question, reply))
        show_reply(reply)
