from typing import Any

import streamlit as st
from opensearchpy import OpenSearch

from book_search.opensearch_io import suggest_authors_fuzzy


def render_sidebar_filters(client: OpenSearch, genre_options: list[str]) -> dict[str, Any]:
    with st.sidebar:
        st.header("Filters (Optional)")

        col_y1, col_y2 = st.columns(2)
        with col_y1:
            year_min_raw = st.text_input("Min Year", placeholder="e.g. 2000")
        with col_y2:
            year_max_raw = st.text_input("Max Year", placeholder="e.g. 2024")

        col_p1, col_p2 = st.columns(2)
        with col_p1:
            pages_min_raw = st.text_input("Min Pages", placeholder="e.g. 150")
        with col_p2:
            pages_max_raw = st.text_input("Max Pages", placeholder="e.g. 600")

        selected_genres = st.multiselect("Genres (keyword)", options=genre_options, default=[])

        st.divider()
        st.subheader("Author (Type-ahead + Fuzzy)")
        author_lookup_input = st.text_input(
            "Search author name",
            key="author_lookup_input",
            placeholder="e.g. Sanderson, Murakami, Rowl...",
        )
        if author_lookup_input.strip():
            st.session_state.author_suggestions = suggest_authors_fuzzy(client, author_lookup_input)
        else:
            st.session_state.author_suggestions = []

        suggestion_pool = list(
            dict.fromkeys(st.session_state.selected_authors + st.session_state.author_suggestions)
        )
        selected_authors = st.multiselect(
            "Matched authors",
            options=suggestion_pool,
            default=st.session_state.selected_authors,
            key="selected_authors_multiselect",
        )
        st.session_state.selected_authors = selected_authors

    return {
        "year_min_raw": year_min_raw,
        "year_max_raw": year_max_raw,
        "pages_min_raw": pages_min_raw,
        "pages_max_raw": pages_max_raw,
        "genres": selected_genres,
        "selected_authors": selected_authors,
        "author_fuzzy_text": author_lookup_input if not selected_authors else "",
    }


def render_results(results: list[dict[str, Any]], query: str) -> None:
    st.caption(f"Showing {len(results)} results for: {query}")

    for idx, item in enumerate(results, start=1):
        score = item.get("_score")
        score_str = f" (score: {score:.4f})" if isinstance(score, (int, float)) else ""
        header = f"{idx}. {item['title']}{score_str}"

        with st.expander(header, expanded=(idx == 1)):
            cols = st.columns([1, 3])
            with cols[0]:
                if item.get("image_url"):
                    st.image(item["image_url"], use_container_width=True)
            with cols[1]:
                authors = ", ".join(item["author_names"]) if item["author_names"] else "Unknown"
                st.markdown(f"**Authors:** {authors}")
                meta_parts = [
                    f"ID: `{item['book_id']}`",
                    f"Rating: {float(item['average_rating']):.2f}" if item.get("average_rating") is not None else None,
                    f"No of Ratings: {item['ratings_count']}" if item.get("ratings_count") is not None else None,
                    f"Pages: {item['num_pages']}" if item.get("num_pages") is not None else None,
                    f"Year: {item['publication_year']}" if item.get("publication_year") is not None else None,
                    f"Lang: {item['language_code']}" if item.get("language_code") else None,
                ]
                st.caption(" | ".join(p for p in meta_parts if p))

                if item.get("genres_list"):
                    st.markdown("**Genres:** " + ", ".join(item["genres_list"][:8]))
                if item.get("link"):
                    st.markdown(f"[Goodreads Link]({item['link']})")

            if item.get("description"):
                st.write(item["description"])