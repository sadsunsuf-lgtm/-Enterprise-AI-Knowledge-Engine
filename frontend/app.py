"""The page of the knowledge engine. Run with: streamlit run app.py"""
import os

import requests
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000").rstrip("/")


class BackendError(Exception):
    """The text is safe to show to users."""


def call(method, path, password=None, **options):
    """Sends a request to the backend and returns its answer."""
    try:
        response = requests.request(
            method, BACKEND_URL + path, timeout=300,
            headers={"Authorization": f"Bearer {password or st.session_state.password}"}, **options,
        )
    except UnicodeError:
        raise BackendError("The password is not correct.")
    except requests.RequestException:
        raise BackendError("The backend can't be reached. Please check that it is running.")
    if response.ok:
        return response.json()
    if response.status_code == 401:
        st.session_state.pop("password", None)
    try:
        detail = response.json()["detail"]
    except (ValueError, KeyError, TypeError):
        detail = None
    raise BackendError(detail if isinstance(detail, str) else "Something went wrong. Please try again.")


def plain(text):
    """Shows text as it is, without Markdown or formulas."""
    for sign in "\\`*_{}[]<>#$~|:":
        text = text.replace(sign, "\\" + sign)
    return text


def show_login():
    with st.form("login"):
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Open", type="primary"):
            if not password.strip():
                st.warning("Please enter the password.")
                return
            try:
                call("GET", "/documents", password=password)
            except BackendError as error:
                st.error(str(error))
            else:
                st.session_state.password = password
                st.rerun()


def show_upload():
    st.header("Add documents")
    # A new key empties the upload box after the files are saved
    box = st.session_state.setdefault("upload_box", 0)
    files = st.file_uploader(
        "PDF, Word or text files, up to 20 MB each", type=["pdf", "docx", "txt"],
        accept_multiple_files=True, key=f"files_{box}",
    )
    st.caption("A file with the same name replaces the old version.")
    if files and st.button("Save", type="primary"):
        messages = []
        with st.spinner("Reading the documents..."):
            for file in files:
                try:
                    saved = call("POST", "/documents", files={"file": (file.name, file.getvalue())})
                    messages.append((True, f"{file.name} was {'replaced' if saved['replaced'] else 'saved'}."))
                except BackendError as error:
                    messages.append((False, f"{file.name}: {error}"))
        st.session_state.messages = messages
        st.session_state.upload_box = box + 1
        st.rerun()
    for good, message in st.session_state.pop("messages", []):
        (st.success if good else st.error)(plain(message))


def show_documents(documents):
    st.header("Saved documents")
    if not documents:
        st.caption("Nothing saved yet.")
        return
    for document in documents:
        name, button = st.columns([4, 1], vertical_alignment="center")
        name.text(document["name"])
        if button.button("✕", key=f"delete_{document['id']}", help="Delete this document"):
            remove(f"/documents/{document['id']}", f"{document['name']} was deleted.")
    with st.popover("Delete all documents"):
        st.write("This can't be undone.")
        if st.button("Yes, delete all"):
            remove("/documents", "All documents were deleted.")


def remove(path, message):
    try:
        call("DELETE", path)
        st.session_state.messages = [(True, message)]
        st.session_state.pop("result", None)
    except BackendError as error:
        st.session_state.messages = [(False, str(error))]
    st.rerun()


def show_answer(result):
    st.subheader(plain(result["question"]))
    # Images are switched off, because a document could use them to send data to another website
    st.markdown(result["answer"].replace("$", "\\$").replace("![", "!\\["))
    used = [source for source in result["sources"] if source["cited"]]
    other = [source for source in result["sources"] if not source["cited"]]
    if used:
        st.markdown("**Sources**")
        for source in used:
            show_source(source)
    if other:
        with st.expander("Other parts that the search found"):
            for source in other:
                show_source(source)
    st.download_button("Download the answer", as_text(result), file_name="answer.txt", on_click="ignore")


def place(source):
    return source["name"] + (f", page {source['page']}" if source["page"] else "")


def show_source(source):
    with st.container(border=True):
        st.markdown(f"**\\[{source['number']}\\] {plain(place(source))}**")
        st.text(source["text"])


def as_text(result):
    sources = "\n".join(f"[{s['number']}] {place(s)}" for s in result["sources"] if s["cited"])
    return f"Question: {result['question']}\n\n{result['answer']}\n\nSources:\n{sources or 'None'}\n"


def main():
    st.set_page_config(page_title="Enterprise AI Knowledge Engine", page_icon="🧠", layout="wide")
    st.title("🧠 Enterprise AI Knowledge Engine")
    st.caption("Ask questions about your documents and see the text behind each answer.")
    if "password" not in st.session_state:
        show_login()
        return

    try:
        documents = call("GET", "/documents")
    except BackendError as error:
        st.error(str(error))
        st.button("Try again")
        return
    with st.sidebar:
        show_upload()
        show_documents(documents)
        if st.button("Log out"):
            st.session_state.clear()
            st.rerun()

    with st.form("question_form"):
        question = st.text_input("Your question", placeholder="How many days of leave do employees get?", max_chars=1000).strip()
        asked = st.form_submit_button("Ask", type="primary", disabled=not documents)
    st.caption("The parts that fit your question are sent to Groq, which writes the answer.")
    if not documents:
        st.info("Add a document on the left to start.")
        return
    if asked:
        st.session_state.pop("result", None)
        if len(question) < 3:
            st.warning("Please enter a question.")
            return
        try:
            with st.spinner("Searching the documents..."):
                st.session_state.result = {"question": question, **call("POST", "/ask", json={"question": question})}
        except BackendError as error:
            st.error(str(error))
    if "result" in st.session_state:
        show_answer(st.session_state.result)


if __name__ == "__main__":
    main()
