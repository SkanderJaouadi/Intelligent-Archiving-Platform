from opensearchpy import OpenSearch

# اتصال بـ OpenSearch
client = OpenSearch(
    hosts=[{"host": "localhost", "port": 9200}],
    http_compress=True,
    use_ssl=False,
    verify_certs=False
)

index_name = "test-index"

# 1. Create index
if not client.indices.exists(index=index_name):
    client.indices.create(index=index_name)
    print("✅ Index created")

# 2. Insert document
doc = {
    "title": "AI Embeddings",
    "content": "This is a test document about embeddings and search."
}

response = client.index(
    index=index_name,
    body=doc,
    id=1,
    refresh=True
)

print("📥 Document inserted:", response["result"])

# 3. Search document
query = {
    "query": {
        "match": {
            "content": "embeddings"
        }
    }
}

response = client.search(
    index=index_name,
    body=query
)

print("\n🔎 Search results:")
for hit in response["hits"]["hits"]:
    print(f"Score: {hit['_score']}")
    print(f"Document: {hit['_source']}")