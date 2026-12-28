# Book Semantic Search & Indexing (OpenSearch)

Local OpenSearch setup and index lifecycle commands for `books_v1.0`, supporting lexical search (with accent-folding analysis) and dense vector similarity search (768-dim HNSW via FAISS).

## Overview & Flow

1. **Start OpenSearch locally** as a single-node Docker container with security enabled on `https://localhost:9200`.
2. **Verify cluster health** (node status and installed plugins, including k-NN).
3. **Create `books_v1.0`** with strict mappings, a `folding_text` analyzer, `refresh_interval: "-1"` for fast bulk ingestion, and a 768-dimension `knn_vector` field (`faiss` + `cosinesimil`).
4. **Bulk index books & embeddings** from your ingestion pipeline.
5. **Restore & refresh** (`refresh_interval: "30s"`, `_refresh`) so newly indexed documents become searchable.
6. **Query & tear down** with `_search` and `docker stop`.

## Prerequisites

* Docker Desktop / Docker Engine
* `curl`
* OpenSearch Docker image: https://hub.docker.com/r/opensearchproject/opensearch

---

## Commands

### 1. Pull & Run OpenSearch (Single-Node Docker)

```bash
docker pull opensearchproject/opensearch:latest

docker run -it -d \
  -p 9200:9200 \
  -p 9600:9600 \
  -e OPENSEARCH_INITIAL_ADMIN_PASSWORD=<strong-password> \
  -e "discovery.type=single-node" \
  --name opensearch-node \
  opensearchproject/opensearch:latest
```

### 2. Health & Plugin Checks

Replace `<strong-password>` with the password you set in `OPENSEARCH_INITIAL_ADMIN_PASSWORD`.

```bash
curl -X GET "https://localhost:9200" -ku admin:<strong-password>
curl -X GET "https://localhost:9200/_cat/nodes?v" -ku admin:<strong-password>
curl -X GET "https://localhost:9200/_cat/plugins?v" -ku admin:<strong-password>
```

### 3. Create `books_v1.0` Index & Mapping

```bash
curl -X PUT "https://localhost:9200/books_v1.0" -ku admin:<strong-password> \
  -H 'Content-Type: application/json' \
  -d '{
    "settings": {
      "index": {
        "number_of_shards": 1,
        "number_of_replicas": 0,
        "knn": true,
        "refresh_interval": "-1"
      },
      "analysis": {
        "analyzer": {
          "folding_text": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "asciifolding"]
          }
        }
      }
    },
    "mappings": {
      "dynamic": "strict",
      "properties": {
        "book_id": { "type": "keyword" },
        "title": {
          "type": "text",
          "analyzer": "folding_text",
          "fields": {
            "keyword": { "type": "keyword", "ignore_above": 512 }
          }
        },
        "description": {
          "type": "text",
          "analyzer": "folding_text"
        },
        "author_names": {
          "type": "keyword",
          "fields": {
            "text": { "type": "text", "analyzer": "folding_text" }
          }
        },
        "genres_list": { "type": "keyword" },
        "language_code": { "type": "keyword" },
        "publication_year": { "type": "integer" },
        "num_pages": { "type": "integer" },
        "ratings_count": { "type": "long" },
        "text_reviews_count": { "type": "long" },
        "average_rating": { "type": "float" },
        "image_url": { "type": "keyword", "index": false },
        "link": { "type": "keyword", "index": false },
        "embedding": {
          "type": "knn_vector",
          "dimension": 768,
          "method": {
            "name": "hnsw",
            "engine": "faiss",
            "space_type": "cosinesimil"
          }
        }
      }
    }
  }'
```

### 4. Bulk Indexing Controls

```bash
# Pause automatic refreshes during bulk indexing
curl -k -u "admin:<strong-password>" -X PUT "https://localhost:9200/books_v1.0/_settings" \
  -H "Content-Type: application/json" \
  -d '{"index": {"refresh_interval": "-1"}}'

# Restore normal refresh interval after indexing
curl -k -u "admin:<strong-password>" -X PUT "https://localhost:9200/books_v1.0/_settings" \
  -H "Content-Type: application/json" \
  -d '{"index": {"refresh_interval": "30s"}}'

# Force a segment refresh so recent writes are searchable
curl -k -u "admin:<strong-password>" -X POST "https://localhost:9200/books_v1.0/_refresh"
```

### 5. Search & Stop Container

```bash
# Sample search
curl -k -u "admin:<strong-password>" "https://localhost:9200/books_v1.0/_search?size=3&pretty"

# Stop container
docker stop opensearch-node
```