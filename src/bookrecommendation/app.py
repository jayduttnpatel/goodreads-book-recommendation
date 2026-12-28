import streamlit as st

from book_search.config import SETTINGS
from book_search.embeddings import embed_query, load_embedder
from book_search.filters import build_knn_filter, parse_filters
from book_search.opensearch_io import create_opensearch_client, fetch_genres, knn_search
from book_search.ui import render_results, render_sidebar_filters


@st.cache_resource(show_spinner="Loading embedding model...")
def get_embedder():
    return load_embedder(SETTINGS.model_name)


@st.cache_resource(show_spinner="Connecting to OpenSearch...")
def get_opensearch_client():
    return create_opensearch_client(SETTINGS)


@st.cache_data(ttl=3600, show_spinner="Loading genres from OpenSearch...")
def get_genres() -> list[str]:
    return fetch_genres(get_opensearch_client())


def main() -> None:
    st.title("Book Search (OpenSearch k-NN)")

    st.session_state.setdefault("last_results", None)
    st.session_state.setdefault("active_query", "")
    st.session_state.setdefault("author_suggestions", [])
    st.session_state.setdefault("selected_authors", [])

    client = get_opensearch_client()

    try:
        genre_options = get_genres()
    except Exception as exc:
        st.warning(f"Could not load genres aggregation: {exc}")
        genre_options = []

    raw_filters = render_sidebar_filters(client, genre_options)

    with st.form("search_form", clear_on_submit=False):
        st.text_area(
            "What are you looking for?:",
            key="search_query_input",
            placeholder="e.g., fast-paced sci-fi rebellion with political intrigue",
        )
        top_k = st.slider("Results", min_value=1, max_value=20, value=5)
        submitted = st.form_submit_button("Search")

    if submitted:
        query = st.session_state.search_query_input.strip()
        st.session_state.active_query = query

        if not query:
            st.warning("Please enter a query first.")
            st.session_state.last_results = []
        else:
            try:
                filters = parse_filters(
                    year_min_raw=raw_filters["year_min_raw"],
                    year_max_raw=raw_filters["year_max_raw"],
                    pages_min_raw=raw_filters["pages_min_raw"],
                    pages_max_raw=raw_filters["pages_max_raw"],
                    genres=raw_filters["genres"],
                    selected_authors=raw_filters["selected_authors"],
                    author_fuzzy_text=raw_filters["author_fuzzy_text"],
                )
                knn_filter = build_knn_filter(client, filters)

                with st.spinner("Embedding query & searching OpenSearch..."):
                    tokenizer, model = get_embedder()
                    query_vec = embed_query(query, tokenizer, model)
                    st.session_state.last_results = knn_search(
                        client=client,
                        query_vector=query_vec,
                        k=top_k,
                        knn_filter=knn_filter,
                    )
            except Exception as exc:
                st.error(f"Search failed: {exc}")
                st.session_state.last_results = []

    results = st.session_state.last_results
    if results is None:
        return
    if not results:
        st.info("No matching documents found.")
        return

    render_results(results, st.session_state.active_query)


if __name__ == "__main__":
    main()