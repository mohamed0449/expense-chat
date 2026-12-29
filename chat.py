"""The chat page. Start it with: uv run streamlit run chat.py"""

import logging

import streamlit as st

import demo
import storage
from reader import keep_order, process_message
from texts import ARABIC, ENGLISH, TEXTS

st.set_page_config(page_title="Tareeq expenses", page_icon="🧾")
language = st.sidebar.radio("Language / اللغة", [ENGLISH, ARABIC], key="language")
say = TEXTS[language]
if language == ARABIC:     # write the page from right to left
    st.markdown(
        "<style>[data-testid='stMainBlockContainer'] * {direction: rtl; text-align: right}</style>",
        unsafe_allow_html=True,
    )
technician = " ".join(st.sidebar.text_input(say["name"], key="technician").split())


def read_with_progress(message_id: int) -> None:
    """Read a stored message and show what is happening while the technician waits."""
    with st.status(say["reading"]) as status:
        process_message(
            message_id, language,
            on_retry=lambda attempt, tries: status.update(label=say["retrying"].format(attempt=attempt, tries=tries)),
        )


def show_message(message: dict) -> None:
    with st.chat_message("user"):
        if message["text"]:
            st.text(message["text"])
        for photo in message["photos"]:
            try:
                st.image(storage.photo_path(photo).read_bytes(), width=220)
            except Exception:     # a broken photo must not break the page
                st.caption("🖼️ ?")


def show_reply(message: dict) -> None:
    with st.chat_message("assistant"):
        if message["status"] in ("failed", "received"):
            st.error(message["reply"] or say["unfinished"])
            if st.button(say["try_again"], key=f"again-{message['id']}"):
                read_with_progress(message["id"])
                st.rerun()
        else:
            st.text(message["reply"])


def chat() -> None:
    messages = storage.last_messages(technician)
    for message in messages:
        show_message(message)
        show_reply(message)

    # Remind the technician of older questions. A question in the last reply is on the screen already.
    last_reply = messages[-1]["reply"] if messages else ""
    waiting = [e for e in storage.waiting_expenses(technician) if e["question"] not in last_reply]
    if waiting:
        questions = "\n".join(
            f"- {say[e['category']]}, {keep_order(e['description'])}: {keep_order(e['question'])}" for e in waiting
        )
        st.warning(f"{say['open_questions']}\n{questions}")

    sent = st.chat_input(say["input"], accept_file="multiple", file_type=["jpg", "jpeg", "png", "webp"])
    if sent and (sent.text.strip() or sent.files):
        # Store first, read second: from here on, the message can't get lost.
        message_id = storage.add_message(
            technician, sent.text.strip(), [(file.name, file.getvalue()) for file in sent.files]
        )
        show_message(storage.get_message(message_id))
        with st.chat_message("assistant"):
            read_with_progress(message_id)
        st.rerun()     # draw the page again, now with the reply


st.title(say["title"])
demo.start_page()
st.write(say["intro"])
if not technician:
    st.info(say["name_first"])
else:
    try:
        chat()
    except Exception:     # for example a full disk or a locked database
        logging.exception("the chat page failed")
        st.error(say["not_kept"])
