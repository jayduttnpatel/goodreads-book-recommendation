import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    model_name: str = "nomic-ai/nomic-embed-text-v1.5"
    max_length: int = 512

    opensearch_url: str = os.environ.get("OPENSEARCH_URL", "https://localhost:9200")
    opensearch_user: str = os.environ.get("OPENSEARCH_USER", "admin")
    opensearch_password: str = os.environ.get("OPENSEARCH_PASSWORD", "")

    index_name: str = os.environ.get("OPENSEARCH_INDEX", "books_v1.0")
    embed_field: str = "embedding"
    genre_field: str = "genres_list"
    author_field: str = "author_names"

    timeout: int = 30
    max_retries: int = 2
    genre_agg_size: int = 500
    author_suggest_limit: int = 15


SETTINGS = Settings()