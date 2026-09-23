"""Streamlit chat client for the RAG API."""

import json
import os
from collections.abc import Iterator
from typing import Any, Literal

import requests  # type: ignore[import-untyped]
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://api:8000")
REQUEST_TIMEOUT_SECONDS = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "120"))
SUPPORTED_TYPES = ["pdf", "txt", "md", "docx"]
DEFAULT_TOP_K = 5
MIN_TOP_K = 1
MAX_TOP_K = 20

st.set_page_config(
    page_title="Context desk", page_icon=":material/library_books:", layout="centered"
)


def api_health() -> bool:
    """Check API readiness.

    Returns:
        True when the API reports healthy.
    """
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        return response.ok
    except requests.RequestException:
        return False


def upload_documents(files: list[Any]) -> dict[str, Any]:
    """Upload selected documents to the API.

    Args:
        files: Streamlit uploaded files.

    Returns:
        API ingestion response.
    """
    multipart = [
        ("files", (file.name, file.getvalue(), file.type or "application/octet-stream"))
        for file in files
    ]
    response = requests.post(
        f"{API_BASE_URL}/ingest",
        files=multipart,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return response.json()


def stream_answer(question: str, options: dict[str, Any]) -> Iterator[str]:
    """Stream answer tokens and capture citations.

    Args:
        question: User question.
        options: Retrieval options.

    Yields:
        Answer text fragments.
    """
    payload = {"question": question, "stream": True, **options}
    with requests.post(
        f"{API_BASE_URL}/query",
        json=payload,
        stream=True,
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as response:
        response.raise_for_status()
        event_name = "message"
        for line in response.iter_lines(decode_unicode=True):
            if not line:
                continue
            if line.startswith("event: "):
                event_name = line.removeprefix("event: ")
                continue
            if not line.startswith("data: "):
                continue
            data = json.loads(line.removeprefix("data: "))
            if event_name == "token":
                yield str(data["token"])
            elif event_name == "citations":
                st.session_state.pending_citations = data["citations"]
            elif event_name == "error":
                raise RuntimeError(str(data.get("detail", "Streaming request failed")))


def render_citations(citations: list[dict[str, Any]]) -> None:
    """Render compact source citations.

    Args:
        citations: API citation dictionaries.
    """
    if not citations:
        return
    with st.expander("Sources", icon=":material/description:"):
        for citation in citations:
            st.caption(
                f"{citation['filename']} · page {citation['page']} · "
                f"similarity {citation['score']:.3f}"
            )


def search_all_documents() -> None:
    """Clear the active source scope and previous conversation."""
    st.session_state.source_filter = ""
    st.session_state.messages = []


st.session_state.setdefault("messages", [])
st.session_state.setdefault("pending_citations", [])
st.session_state.setdefault("source_filter", "")

with st.sidebar:
    st.subheader("Knowledge base")
    api_connected = api_health()
    status_label = "API connected" if api_connected else "API unavailable"
    status_color: Literal["green", "red"] = "green" if api_connected else "red"
    st.badge(status_label, icon=":material/database:", color=status_color)
    uploads = st.file_uploader(
        "Add documents",
        type=SUPPORTED_TYPES,
        accept_multiple_files=True,
    )
    if st.button(
        "Ingest documents",
        icon=":material/upload:",
        type="primary",
        disabled=not uploads,
        width="stretch",
    ):
        try:
            with st.spinner("Indexing documents..."):
                result = upload_documents(uploads)
            sources = result["sources"]
            if len(sources) == 1:
                st.session_state.source_filter = sources[0]
                st.session_state.messages = []
            st.toast(
                f"Indexed {result['chunks_upserted']} chunks from {result['files_processed']} files",
                icon=":material/check_circle:",
            )
        except requests.RequestException as exc:
            st.error(f"Ingestion failed: {exc}", icon=":material/error:")

    st.subheader("Retrieval")
    top_k = st.slider("Context chunks", MIN_TOP_K, MAX_TOP_K, DEFAULT_TOP_K)
    use_threshold = st.toggle("Minimum similarity")
    score_threshold = st.slider(
        "Score threshold", 0.0, 1.0, 0.35, disabled=not use_threshold
    )
    source_filter = st.text_input(
        "Source filename",
        key="source_filter",
        placeholder="Blank searches all documents",
    )
    st.button(
        "Search all documents",
        icon=":material/library_books:",
        on_click=search_all_documents,
        disabled=not source_filter,
        width="stretch",
    )
    if st.button("Clear chat", icon=":material/delete:", width="stretch"):
        st.session_state.messages = []
        st.rerun()

st.title("Context desk")
st.caption("Ask questions grounded in your indexed documents.")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message["role"] == "assistant":
            render_citations(message.get("citations", []))

if question := st.chat_input("Ask your knowledge base"):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    options: dict[str, Any] = {
        "top_k": top_k,
        "score_threshold": score_threshold if use_threshold else None,
        "source": source_filter or None,
    }
    with st.chat_message("assistant"):
        try:
            st.session_state.pending_citations = []
            answer = st.write_stream(stream_answer(question, options))
            citations = st.session_state.pending_citations
            render_citations(citations)
            st.session_state.messages.append(
                {"role": "assistant", "content": answer, "citations": citations}
            )
        except (requests.RequestException, RuntimeError) as exc:
            st.error(f"Query failed: {exc}", icon=":material/error:")
