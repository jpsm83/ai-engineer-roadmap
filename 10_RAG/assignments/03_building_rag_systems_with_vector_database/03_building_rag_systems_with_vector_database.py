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

# Importing flask_app and weaviate_server prepares the local inference server
# and embedded Weaviate instance. Everything below reuses the same `client`
# and `collection` objects while walking from metadata filters to RAG calls.
# ---------------------------------------------------------------------------
# 2 - Setting up the Weaviate client and loading the data
# ---------------------------------------------------------------------------
# connect_to_local opens the HTTP and gRPC channels to a locally running
# Weaviate; the returned client is passed into all later queries and tests.
# The bare `client` expression is a notebook-style display of the connection.
client = weaviate.connect_to_local(port=8079, grpc_port=50050)
client

# The course environment already contains "bbc_collection".
# Locally, this builds the collection from data/bbc_data.joblib on first run.
# ensure_bbc_collection either returns the existing collection handle or creates
# the schema and batch-loads chunks; the returned handle queries that collection.
collection = ensure_bbc_collection(client)

# Load the raw BBC articles separately so the first article can be inspected.
# print_object_properties prints dict keys in sorted order and truncates long
# fields such as article_content and chunk.
bbc_data = joblib.load("data/bbc_data.joblib")
print_object_properties(bbc_data[0])

# len(collection) reports how many stored objects are in the collection.
print(f"The number of elements in the collection is: {len(collection)}")

# fetch_objects returns a response whose .objects list holds stored objects;
# include_vector adds the embedding dict under object.vector["main_vector"].
# A stored object separates user properties (dict) from its vector.
object = collection.query.fetch_objects(limit=1, include_vector=True).objects[0]
print("Printing the properties (some will be truncated due to size)")
print_object_properties(object.properties)
print("Vector: (truncated)", object.vector["main_vector"][0:15])
print("Vector length: ", len(object.vector["main_vector"]))


# ---------------------------------------------------------------------------
# 3.1 - Metadata filtering (GRADED EXERCISE 1)
# ---------------------------------------------------------------------------
# filter_by_metadata does an exact property lookup rather than a semantic search.
# Filter.by_property(...).contains_any(values) becomes Weaviate's where filter,
# matching objects whose property text contains at least one of the values.
# fetch_objects returns a response with .objects, and this helper returns only
# each object's properties dict so later prompt code can read fields by key.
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


# Demo: filter titles containing "Taylor Swift", then print the returned props.
res = filter_by_metadata("title", ["Taylor Swift"], collection, limit=2)
for x in res:
    print_object_properties(x)

# unittests calls filter_by_metadata with several properties, values, and limits
# and prints pass/fail feedback for the graded function.
unittests.test_filter_by_metadata(filter_by_metadata, client)


# ---------------------------------------------------------------------------
# 3.2 - Semantic search (GRADED EXERCISE 2)
# ---------------------------------------------------------------------------
# Semantic search lets Weaviate embed the query text and compare it to the
# collection's "main_vector" vectors. near_text returns the closest objects;
# the helper returns their properties dicts (without vectors).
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


# Demo prompt asks about a Taylor Swift show; top_k=2 prints two matching props.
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
# BM25 is keyword scoring instead of vector similarity. collection.query.bm25
# ranks objects by term overlap between the query and stored text, and this
# helper again returns just the properties of the matching objects.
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


# Demo runs the same question through keyword search so the ranking difference
# from semantic_search_retrieve can be compared.
print_object_properties(
    bm25_retrieve(
        "Tell me about the last Taylor Swift show", collection, top_k=2
    )
)
unittests.test_bm25_retrieve(bm25_retrieve, client)


# ---------------------------------------------------------------------------
# 3.4 - Hybrid search (GRADED EXERCISE 4)
# ---------------------------------------------------------------------------
# hybrid_retrieve combines BM25 and vector search into one ranking. `alpha`
# controls the blend passed to Weaviate (0.5 balances both methods here), and
# the helper returns the top_k objects' properties dicts.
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


# Demo uses the same question with hybrid retrieval and prints its properties.
print_object_properties(
    hybrid_retrieve(
        "Tell me about the last Taylor Swift show", collection, top_k=2
    )
)
unittests.test_hybrid_retrieve(hybrid_retrieve, client)


# ---------------------------------------------------------------------------
# 3.5 - Reranking (GRADED EXERCISE 5)
# ---------------------------------------------------------------------------
# This helper performs semantic retrieval first, then reranks the candidates.
# A Rerank object tells Weaviate which query to score with and which property
# (for example "chunk" or "title") holds the text for the cross-encoder.
# If rerank_query is omitted, the original query is reused for reranking.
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


# Demo queries about Latin America conflicts, retrieves semantically, reranks
# using the "chunk" text, and prints the reordered objects' properties.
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
# generate_final_prompt is the bridge from a retriever to the LLM. It expects
# retrieve_function to accept query, top_k, and collection, and to return a
# list of properties dicts. With use_rag=False the raw query is returned so the
# model answers without retrieved context.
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

    # use_rerank selects the reranking retriever's extra arguments; it raises
    # early when the required rerank_property is missing.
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
        # Ordinary retrievers only need query, collection, and top_k.
        top_k_documents = retrieve_function(
            query=query, top_k=top_k, collection=collection
        )

    # The retrieved properties dicts are flattened into one text block with
    # the fields the course's BBC records provide (title, chunk, pubDate, link).
    formatted_data = ""
    for document in top_k_documents:
        document_layout = (
            f"Title: {document['title']}, Chunk: {document['chunk']}, "
            f"Published at: {document['pubDate']}\nURL: {document['link']}"
        )
        formatted_data += document_layout + "\n"

    # The instruction text plus the question and retrieved 2024 news becomes
    # the single prompt string sent to the LLM in llm_call.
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


# Demo builds a RAG prompt with semantic_search_retrieve and ignores reranking.
# rerank_property is supplied here but unused because use_rerank=False.
prompt = generate_final_prompt(
    "Tell me the economic situation of the US in 2024.",
    top_k=5,
    retrieve_function=semantic_search_retrieve,
    use_rerank=False,
    rerank_property="title",
)
print(prompt)


# llm_call wraps the whole RAG flow: generate_final_prompt gathers context and
# forms the prompt, generate_with_single_input calls the chat model and returns
# a dict with "role" and "content", and .content is returned to the caller.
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


# Demo chooses hybrid_retrieve for US-Brazil relations in 2024 and prints the
# generated answer.
query = (
    "Tell me about United States and Brazil's relationship over the course of "
    "2024. Provide links for the resources you use in the answer."
)
print(llm_call(query=query, top_k=5, retrieve_function=hybrid_retrieve))

# In a notebook, experiment with the five RAG variants:
# display_widget builds a form that runs llm_call with each retrieval method
# and shows the results side by side; it is left commented here as an example.
# display_widget(
#     llm_call,
#     semantic_search_retrieve,
#     bm25_retrieve,
#     hybrid_retrieve,
#     semantic_search_with_reranking,
# )
