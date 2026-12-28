from dataclasses import dataclass
from typing import Any

from opensearchpy import OpenSearch

from book_search.config import SETTINGS
from book_search.opensearch_io import resolve_keyword_field


@dataclass(frozen=True)
class SearchFilters:
    year_min: int | None
    year_max: int | None
    pages_min: int | None
    pages_max: int | None
    genres: list[str]
    selected_authors: list[str]
    author_fuzzy_text: str


def parse_optional_int(raw: str, label: str) -> int | None:
    text = raw.strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError as exc:
        raise ValueError(f"{label} must be a valid integer.") from exc


def parse_filters(
    year_min_raw: str,
    year_max_raw: str,
    pages_min_raw: str,
    pages_max_raw: str,
    genres: list[str],
    selected_authors: list[str],
    author_fuzzy_text: str,
) -> SearchFilters:
    year_min = parse_optional_int(year_min_raw, "Min Year")
    year_max = parse_optional_int(year_max_raw, "Max Year")
    pages_min = parse_optional_int(pages_min_raw, "Min Pages")
    pages_max = parse_optional_int(pages_max_raw, "Max Pages")

    if year_min is not None and year_max is not None and year_min > year_max:
        raise ValueError("Min Year cannot be greater than Max Year.")
    if pages_min is not None and pages_max is not None and pages_min > pages_max:
        raise ValueError("Min Pages cannot be greater than Max Pages.")

    return SearchFilters(
        year_min=year_min,
        year_max=year_max,
        pages_min=pages_min,
        pages_max=pages_max,
        genres=genres,
        selected_authors=selected_authors,
        author_fuzzy_text=author_fuzzy_text.strip(),
    )


def build_knn_filter(
    client: OpenSearch,
    filters: SearchFilters,
    index_name: str = SETTINGS.index_name,
    genre_field: str = SETTINGS.genre_field,
    author_field: str = SETTINGS.author_field,
) -> dict[str, Any] | None:
    clauses: list[dict[str, Any]] = []

    if filters.year_min is not None or filters.year_max is not None:
        year_range: dict[str, Any] = {}
        if filters.year_min is not None:
            year_range["gte"] = filters.year_min
        if filters.year_max is not None:
            year_range["lte"] = filters.year_max
        clauses.append({"range": {"publication_year": year_range}})

    if filters.pages_min is not None or filters.pages_max is not None:
        pages_range: dict[str, Any] = {}
        if filters.pages_min is not None:
            pages_range["gte"] = filters.pages_min
        if filters.pages_max is not None:
            pages_range["lte"] = filters.pages_max
        clauses.append({"range": {"num_pages": pages_range}})

    if filters.genres:
        genre_kw_field = resolve_keyword_field(client, genre_field, index_name=index_name)
        clauses.append({"terms": {genre_kw_field: filters.genres}})

    author_clauses: list[dict[str, Any]] = []
    if filters.selected_authors:
        author_kw_field = resolve_keyword_field(client, author_field, index_name=index_name)
        author_clauses.append({"terms": {author_kw_field: filters.selected_authors}})
    if filters.author_fuzzy_text:
        author_clauses.append(
            {
                "match": {
                    author_field: {
                        "query": filters.author_fuzzy_text,
                        "fuzziness": "AUTO",
                    }
                }
            }
        )

    if len(author_clauses) == 1:
        clauses.append(author_clauses[0])
    elif len(author_clauses) > 1:
        clauses.append({"bool": {"should": author_clauses, "minimum_should_match": 1}})

    if not clauses:
        return None
    return {"bool": {"filter": clauses}}