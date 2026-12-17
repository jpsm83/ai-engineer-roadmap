# Module 3 Graded Assignment - Building RAG Systems with a Vector Database
# Study copy of the DeepLearning.AI *Retrieval Augmented Generation (RAG)*
# programming assignment "Building RAG Systems with a Vector Database".
#
# The notebook has five GRADED CELLS:
#   1. filter_by_metadata
#   2. semantic_search_retrieve
#   3. bm25_retrieve
#   4. hybrid_retrieve
#   5. semantic_search_with_reranking
# See README.md for the course links and local adaptations.

# Study copy: importing flask_app stops here while model downloads are
# disabled, before Weaviate or any model files are downloaded.
import flask_app
import weaviate_server

import joblib
import weaviate
from weaviate.classes.query import Filter, Rerank

from setup_collection import ensure_bbc_collection
from utils import (
    display_widget,
    generate_with_single_input,
    print_object_properties,
)
import unittests

# ---------------------------------------------------------------------------
# 2 - Setting up the Weaviate client and loading the data
# ---------------------------------------------------------------------------
client = weaviate.connect_to_local(port=8079, grpc_port=50050)
client

# The course environment already contains "bbc_collection".
# Locally, this builds the collection from data/bbc_data.joblib on first run.
collection = ensure_bbc_collection(client)

bbc_data = joblib.load("data/bbc_data.joblib")
print_object_properties(bbc_data[0])

print(f"The number of elements in the collection is: {len(collection)}")

object = collection.query.fetch_objects(limit=1, include_vector=True).objects[0]
print("Printing the properties (some will be truncated due to size)")
print_object_properties(object.properties)
print("Vector: (truncated)", object.vector["main_vector"][0:15])
print("Vector length: ", len(object.vector["main_vector"]))


# ---------------------------------------------------------------------------
# 3.1 - Metadata filtering (GRADED EXERCISE 1)
# ---------------------------------------------------------------------------
def filter_by_metadata(
    metadata_property: str,
    values: list[str],
    collection: "weaviate.collections.collection.sync.Collection",
    limit: int = 5,
) -> list:
    """Fetch objects whose metadata property contains any of the values."""
    ### START CODE HERE ###

    response = collection.query.fetch_objects(
        limit=limit,
        filters=Filter.by_property(metadata_property).contains_any(values),
    )

    ### END CODE HERE ###

    return [x.properties for x in response.objects]


res = filter_by_metadata("title", ["Taylor Swift"], collection, limit=2)
for x in res:
    print_object_properties(x)

unittests.test_filter_by_metadata(filter_by_metadata, client)


# ---------------------------------------------------------------------------
# 3.2 - Semantic search (GRADED EXERCISE 2)
# ---------------------------------------------------------------------------
def semantic_search_retrieve(
    query: str,
    collection: "weaviate.collections.collection.sync.Collection",
    top_k: int = 5,
) -> list:
    """Run a Weaviate near_text query and return object properties."""
    ### START CODE HERE ###

    response = collection.query.near_text(query, limit=top_k)

    ### END CODE HERE ###

    return [x.properties for x in response.objects]


print_object_properties(
    semantic_search_retrieve(
        query="Tell me about the last Taylor Swift show",
        collection=collection,
        top_k=2,
    )
)
unittests.test_semantic_search_retrieve(semantic_search_retrieve, client)


# ---------------------------------------------------------------------------
# 3.3 - BM25 search (GRADED EXERCISE 3)
# ---------------------------------------------------------------------------
def bm25_retrieve(
    query: str,
    collection: "weaviate.collections.collection.sync.Collection",
    top_k: int = 5,
) -> list:
    """Run a Weaviate BM25 query and return object properties."""
    ### START CODE HERE ###

    response = collection.query.bm25(query, limit=top_k)

    ### END CODE HERE ###

    return [x.properties for x in response.objects]


print_object_properties(
    bm25_retrieve(
        "Tell me about the last Taylor Swift show", collection, top_k=2
    )
)
unittests.test_bm25_retrieve(bm25_retrieve, client)


# ---------------------------------------------------------------------------
# 3.4 - Hybrid search (GRADED EXERCISE 4)
# ---------------------------------------------------------------------------
def hybrid_retrieve(
    query: str,
    collection: "weaviate.collections.collection.sync.Collection",
    alpha: float = 0.5,
    top_k: int = 5,
) -> list:
    """Run a Weaviate hybrid query and return object properties."""
    ### START CODE HERE ###

    response = collection.query.hybrid(query, alpha=alpha, limit=top_k)

    ### END CODE HERE ###

    return [x.properties for x in response.objects]


print_object_properties(
    hybrid_retrieve(
        "Tell me about the last Taylor Swift show", collection, top_k=2
    )
)
unittests.test_hybrid_retrieve(hybrid_retrieve, client)


# ---------------------------------------------------------------------------
# 3.5 - Reranking (GRADED EXERCISE 5)
# ---------------------------------------------------------------------------
def semantic_search_with_reranking(
    query: str,
    rerank_property: str,
    collection: "weaviate.collections.collection.sync.Collection",
    rerank_query: str = None,
    top_k: int = 5,
) -> list:
    """Semantic search followed by reranking on a chosen property."""
    ### START CODE HERE ###
    if rerank_query is None:
        rerank_query = query

    reranker = Rerank(query=rerank_query, prop=rerank_property)
    response = collection.query.near_text(query, rerank=reranker, limit=top_k)

    ### END CODE HERE ###

    return [x.properties for x in response.objects]


query = "Tell me about the conflicts in Latin America"
results = semantic_search_with_reranking(
    query, collection=collection, top_k=2, rerank_property="chunk"
)
print_object_properties(results)
unittests.test_semantic_search_with_reranking(
    semantic_search_with_reranking, client
)


# ---------------------------------------------------------------------------
# 4 - Incorporating the Weaviate API into the previous RAG schema
# ---------------------------------------------------------------------------
def generate_final_prompt(
    query: str,
    top_k: int,
    retrieve_function: callable,
    rerank_query: str = None,
    rerank_property: str = None,
    use_rerank: bool = False,
    use_rag: bool = True,
) -> str:
    """Build a RAG prompt from Weaviate retrieval results."""
    if not use_rag:
        return query

    if use_rerank:
        if rerank_property is None:
            raise ValueError("rerank_property must be set if use_rerank = True")
        top_k_documents = retrieve_function(
            query=query,
            top_k=top_k,
            collection=collection,
            rerank_property=rerank_property,
            rerank_query=rerank_query,
        )
    else:
        top_k_documents = retrieve_function(
            query=query, top_k=top_k, collection=collection
        )

    formatted_data = ""
    for document in top_k_documents:
        document_layout = (
            f"Title: {document['title']}, Chunk: {document['chunk']}, "
            f"Published at: {document['pubDate']}\nURL: {document['link']}"
        )
        formatted_data += document_layout + "\n"

    return (
        "Answer the user query below. There will be provided additional "
        "information for you to compose your answer. The relevant information "
        "provided is from 2024 and it should be added as your overall knowledge "
        "to answer the query, you should not rely only on this information to "
        "answer the query, but add it to your overall knowledge."
        "The news data is ordered by relevance.\n"
        f"Query: {query}\n"
        f"2024 News: {formatted_data}"
    )


prompt = generate_final_prompt(
    "Tell me the economic situation of the US in 2024.",
    top_k=5,
    retrieve_function=semantic_search_retrieve,
    use_rerank=False,
    rerank_property="title",
)
print(prompt)


def llm_call(
    query: str,
    retrieve_function: callable = None,
    top_k: int = 5,
    use_rag: bool = True,
    use_rerank: bool = False,
    rerank_property: str = None,
    rerank_query: str = None,
) -> str:
    """Generate an answer using the selected Weaviate retriever."""
    PROMPT = generate_final_prompt(
        query,
        top_k=top_k,
        retrieve_function=retrieve_function,
        use_rag=use_rag,
        use_rerank=use_rerank,
        rerank_property=rerank_property,
        rerank_query=rerank_query,
    )
    generated_response = generate_with_single_input(PROMPT)
    return generated_response["content"]


query = (
    "Tell me about United States and Brazil's relationship over the course of "
    "2024. Provide links for the resources you use in the answer."
)
print(llm_call(query=query, top_k=5, retrieve_function=hybrid_retrieve))

# In a notebook, experiment with the five RAG variants:
# display_widget(
#     llm_call,
#     semantic_search_retrieve,
#     bm25_retrieve,
#     hybrid_retrieve,
#     semantic_search_with_reranking,
# )
