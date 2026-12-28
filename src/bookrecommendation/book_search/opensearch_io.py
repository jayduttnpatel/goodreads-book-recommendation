import ssl
from typing import Any

from opensearchpy import OpenSearch

from book_search.config import SETTINGS


def create_opensearch_client(settings=SETTINGS) -> OpenSearch:
    use_ssl = settings.opensearch_url.startswith("https://")
    ssl_ctx = None
    if use_ssl:
        ssl_ctx = ssl.create_default_context()
        ssl_ctx.check_hostname = False
        ssl_ctx.verify_mode = ssl.CERT_NONE

    return OpenSearch(
        hosts=[settings.opensearch_url],
        http_auth=(settings.opensearch_user, settings.opensearch_password)
        if settings.opensearch_password
        else None,
        use_ssl=use_ssl,
        ssl_context=ssl_ctx,
        verify_certs=False,
        ssl_show_warn=False,
        timeout=settings.timeout,
        max_retries=settings.max_retries,
        retry_on_timeout=True,
    )


def resolve_keyword_field(
    client: OpenSearch, field: str, index_name: str = SETTINGS.index_name
) -> str:
    """Use <field>.keyword if mapped as text with a keyword subfield, else <field>."""
    mapping = client.indices.get_mapping(index=index_name)
    index_meta = next(iter(mapping.values()), {})
    props = index_meta.get("mappings", {}).get("properties", {})
    field_meta = props.get(field, {})
    if field_meta.get("type") == "keyword":
        return field
    if "keyword" in field_meta.get("fields", {}):
        return f"{field}.keyword"
    return field


def fetch_genres(
    client: OpenSearch,
    size: int = SETTINGS.genre_agg_size,
    index_name: str = SETTINGS.index_name,
    genre_field: str = SETTINGS.genre_field,
) -> list[str]:
    genre_agg_field = resolve_keyword_field(client, genre_field, index_name=index_name)
    resp = client.search(
        index=index_name,
        body={
            "size": 0,
            "aggs": {
                "genres": {
                    "terms": {
                        "field": genre_agg_field,
                        "size": size,
                    }
                }
            },
        },
    )
    buckets = resp.get("aggregations", {}).get("genres", {}).get("buckets", [])
    return sorted(b["key"] for b in buckets if b.get("key"))


def suggest_authors_fuzzy(
    client: OpenSearch,
    prefix_or_query: str,
    limit: int = SETTINGS.author_suggest_limit,
    index_name: str = SETTINGS.index_name,
    author_field: str = SETTINGS.author_field,
) -> list[str]:
    """Type-ahead + fuzzy author lookup against OpenSearch."""
    q = prefix_or_query.strip()
    if not q:
        return []

    author_kw_field = resolve_keyword_field(client, author_field, index_name=index_name)
    body = {
        "size": 0,
        "query": {
            "bool": {
                "should": [
                    {
                        "match_phrase_prefix": {
                            author_field: {
                                "query": q,
                                "max_expansions": 20,
                            }
                        }
                    },
                    {
                        "match": {
                            author_field: {
                                "query": q,
                                "fuzziness": "AUTO",
                                "operator": "and",
                            }
                        }
                    },
                ],
                "minimum_should_match": 1,
            }
        },
        "aggs": {
            "matched_authors": {
                "terms": {
                    "field": author_kw_field,
                    "size": limit,
                }
            }
        },
    }

    try:
        resp = client.search(index=index_name, body=body)
        buckets = resp.get("aggregations", {}).get("matched_authors", {}).get("buckets", [])
        return [b["key"] for b in buckets if b.get("key")]
    except Exception:
        fb = client.search(
            index=index_name,
            body={
                "size": 0,
                "aggs": {
                    "matched_authors": {
                        "terms": {
                            "field": author_kw_field,
                            "include": f".*{q}.*",
                            "size": limit,
                        }
                    }
                },
            },
        )
        buckets = fb.get("aggregations", {}).get("matched_authors", {}).get("buckets", [])
        return [b["key"] for b in buckets if b.get("key")]


def knn_search(
    client: OpenSearch,
    query_vector: list[float],
    k: int = 5,
    knn_filter: dict[str, Any] | None = None,
    index_name: str = SETTINGS.index_name,
    embed_field: str = SETTINGS.embed_field,
) -> list[dict[str, Any]]:
    knn_clause: dict[str, Any] = {
        "vector": query_vector,
        "k": k,
    }
    if knn_filter is not None:
        knn_clause["filter"] = knn_filter

    body = {
        "size": k,
        "_source": {"excludes": [embed_field]},
        "query": {"knn": {embed_field: knn_clause}},
    }
    resp = client.search(index=index_name, body=body)
    hits = resp.get("hits", {}).get("hits", [])

    return [
        {
            "_id": hit.get("_id"),
            "_score": hit.get("_score"),
            "book_id": hit.get("_source", {}).get("book_id") or hit.get("_id"),
            "title": hit.get("_source", {}).get("title") or "Untitled",
            "description": hit.get("_source", {}).get("description") or "",
            "author_names": hit.get("_source", {}).get("author_names") or [],
            "genres_list": hit.get("_source", {}).get("genres_list") or [],
            "average_rating": hit.get("_source", {}).get("average_rating"),
            "ratings_count": hit.get("_source", {}).get("ratings_count"),
            "text_reviews_count": hit.get("_source", {}).get("text_reviews_count"),
            "num_pages": hit.get("_source", {}).get("num_pages"),
            "publication_year": hit.get("_source", {}).get("publication_year"),
            "language_code": hit.get("_source", {}).get("language_code"),
            "image_url": hit.get("_source", {}).get("image_url"),
            "link": hit.get("_source", {}).get("link"),
        }
        for hit in hits
    ]