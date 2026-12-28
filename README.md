opensearch: https://hub.docker.com/r/opensearchproject/opensearch

docker pull opensearchproject/opensearch:latest

docker run -it -d -p 9200:9200 -p 9600:9600 -e OPENSEARCH_INITIAL_ADMIN_PASSWORD=<strong-password> -e "discovery.type=single-node"  --name opensearch-node opensearchproject/opensearch:latest

curl -X GET "https://localhost:9200" -ku admin:Jaydutt@123
curl -X GET "https://localhost:9200/_cat/nodes?v" -ku admin:Jaydutt@123
curl -X GET "https://localhost:9200/_cat/plugins?v" -ku admin:Jaydutt@123

# Pause automatic refreshes during bulk indexing
curl -k -u "admin:Jaydutt@123" -X PUT "https://localhost:9200/books_v1.0/_settings" -H "Content-Type: application/json" -d '{"index": {"refresh_interval": "-1"}}'

# Restore normal refresh interval after indexing
curl -k -u "admin:Jaydutt@123" -X PUT "https://localhost:9200/books_v1.0/_settings" -H "Content-Type: application/json" -d '{"index": {"refresh_interval": "30s"}}'

curl -k -u "admin:Jaydutt@123" -X POST "https://localhost:9200/books_v1.0/_refresh"

curl -k -u "admin:Jaydutt@123" "https://localhost:9200/books_v1.0/_search?size=3&pretty"

docker stop opensearch-node

index mapping

curl -X PUT "https://localhost:9200/books_v1.0" -ku admin:Jaydutt@123 \
-H 'Content-Type: application/json' \
-d'
{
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
