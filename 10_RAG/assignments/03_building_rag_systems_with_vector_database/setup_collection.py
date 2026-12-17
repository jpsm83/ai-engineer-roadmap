# Local setup helper for Assignment 3.
#
# The Coursera environment already contains the Weaviate collection
# "bbc_collection", built from BBC News articles with embeddings.
# This study copy stores the raw articles in data/bbc_data.joblib and builds a
# local collection the first time the assignment runs. Chunking here is a local
# approximation: it keeps the fields the assignment uses and embeds the chunk
# text with the local BGE inference server.

from pathlib import Path

import joblib
from weaviate.classes.config import Configure, DataType, Property
from weaviate.util import generate_uuid5

FOLDER = Path(__file__).resolve().parent
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP):
    """Yield overlapping character chunks from an article."""
    text = " ".join(str(text).split())
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        chunks.append(text[start:end])
        if end == len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def load_bbc_data():
    return joblib.load(FOLDER / "data" / "bbc_data.joblib")


def ensure_bbc_collection(client):
    """Create and populate bbc_collection when it does not exist yet."""
    if client.collections.exists("bbc_collection"):
        return client.collections.get("bbc_collection")

    collection = client.collections.create(
        name="bbc_collection",
        vectorizer_config=[
            Configure.NamedVectors.text2vec_transformers(
                name="main_vector",
                source_properties=["chunk"],
                vectorize_collection_name=False,
                inference_url="http://127.0.0.1:5000",
            )
        ],
        reranker_config=Configure.Reranker.transformers(),
        properties=[
            Property(name="title", data_type=DataType.TEXT),
            Property(name="pubDate", data_type=DataType.TEXT),
            Property(name="guid", data_type=DataType.TEXT),
            Property(name="link", data_type=DataType.TEXT),
            Property(name="description", data_type=DataType.TEXT),
            Property(name="article_content", data_type=DataType.TEXT),
            Property(name="chunk", data_type=DataType.TEXT),
            Property(name="chunk_index", data_type=DataType.INT),
        ],
    )

    articles = load_bbc_data()
    with collection.batch.fixed_size(batch_size=32, concurrent_requests=1) as batch:
        for article in articles:
            article_text = article.get("article_content", "")
            chunks = chunk_text(article_text)
            for index, chunk in enumerate(chunks):
                properties = {
                    "title": article.get("title", ""),
                    "pubDate": str(article.get("pubDate", "")),
                    "guid": article.get("guid", ""),
                    "link": article.get("link", ""),
                    "description": article.get("description", ""),
                    "article_content": article_text,
                    "chunk": chunk,
                    "chunk_index": index,
                }
                uuid = generate_uuid5(
                    f"{article.get('guid', article.get('title', ''))}-{index}"
                )
                batch.add_object(properties=properties, uuid=uuid)
    return collection
