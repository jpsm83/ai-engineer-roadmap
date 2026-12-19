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

# Folder containing this helper and its bundled data/bbc_data.joblib file.
FOLDER = Path(__file__).resolve().parent
# Chunking settings: each stored chunk is at most 1000 characters, and adjacent
# chunks overlap by 200 characters so a fact crossing a boundary stays intact.
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200


# chunk_text normalizes whitespace and slices an article into overlapping
# character windows. It returns a list of chunk strings; an empty article
# returns [] so the caller adds no objects for it.
def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP):
    """Yield overlapping character chunks from an article."""
    # Collapse all whitespace runs to one space so chunk boundaries are stable.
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
        # Next window starts before the previous end to create the overlap,
        # but always moves forward at least one character to terminate.
        start = max(end - overlap, start + 1)
    return chunks


# load_bbc_data reads the list of raw BBC article dicts from the joblib file.
def load_bbc_data():
    return joblib.load(FOLDER / "data" / "bbc_data.joblib")


# ensure_bbc_collection is the local stand-in for the course's prebuilt
# collection. It returns an existing "bbc_collection" handle immediately, or
# creates the collection with its schema and batch-inserts one object per chunk.
def ensure_bbc_collection(client):
    """Create and populate bbc_collection when it does not exist yet."""
    # collections.exists checks the schema; get returns a Collection handle for
    # later queries and mutations.
    if client.collections.exists("bbc_collection"):
        return client.collections.get("bbc_collection")

    # collections.create registers the class in Weaviate. The named vector
    # config tells Weaviate to vectorize the "chunk" property by calling the
    # text2vec-transformers inference server at 127.0.0.1:5000, and the
    # reranker config points reranking at the transformers reranker service.
    # Each Property entry defines a stored field returned in object.properties.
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

    # Load raw articles, then split each article into chunks. The batch context
    # manager groups inserts (32 per request here) and flushes them on exit.
    articles = load_bbc_data()
    with collection.batch.fixed_size(batch_size=32, concurrent_requests=1) as batch:
        for article in articles:
            article_text = article.get("article_content", "")
            chunks = chunk_text(article_text)
            for index, chunk in enumerate(chunks):
                # Each Weaviate object mirrors the article metadata plus one
                # chunk of its text; "chunk" is the field the vectorizer reads.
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
                # Deterministic UUIDs from the article identifier and chunk
                # index keep repeated runs from creating duplicate objects.
                uuid = generate_uuid5(
                    f"{article.get('guid', article.get('title', ''))}-{index}"
                )
                batch.add_object(properties=properties, uuid=uuid)
    return collection
