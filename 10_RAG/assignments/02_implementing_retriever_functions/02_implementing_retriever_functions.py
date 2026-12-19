# Module 2 Graded Assignment - Implementing Retriever Functions in a RAG System
# Study copy of the DeepLearning.AI *Retrieval Augmented Generation (RAG)*
# programming assignment "Implementing retriever functions in a RAG system".
#
# The notebook has three GRADED CELLS:
#   1. bm25_retrieve(query, top_k)
#   2. semantic_search_retrieve(query, top_k)
#   3. reciprocal_rank_fusion(list1, list2, top_k, K)
# See README.md for the course links and local adaptations.

# Lesson arc: build a BM25 keyword retriever, a semantic embedding retriever,
# and reciprocal rank fusion that merges both ranked lists; then feed the
# chosen retriever's document indices into the prompt and LLM call.

# ---------------------------------------------------------------------------
# Study copy: model downloads are disabled to keep this repository light.
# The semantic search section loads BAAI/bge-base-en-v1.5 to embed queries.
# Remove this guard once that model is available locally or on Hugging Face.
# ---------------------------------------------------------------------------
raise SystemExit(
    "Model loading is disabled in this study copy. "
    "See the comments in 02_implementing_retriever_functions.py to enable "
    "the BAAI/bge-base-en-v1.5 embedding model."
)

# ---------------------------------------------------------------------------
# 1 - Importing the libraries
# ---------------------------------------------------------------------------
# joblib loads the precomputed document embeddings, bm25s provides keyword
# scoring, numpy sorts similarity scores, and the utils imports supply data
# loading, the embedding model, cosine similarity, the LLM call, and the
# notebook widget shown at the end.
import joblib
import numpy as np
import bm25s

from utils import (
    cosine_similarity,
    display_widget,
    generate_with_single_input,
    get_embedding_model,
    pprint,
    read_dataframe,
)
import unittests

# ---------------------------------------------------------------------------
# 2 - Loading the dataset
# ---------------------------------------------------------------------------
# Load the news CSV as a list of row dicts and preview one row to see the
# fields (title, description, published_at, url) used by retrievers and prompts.
NEWS_DATA = read_dataframe("news_data_dedup.csv")
pprint(NEWS_DATA[5])


# query_news maps retrieved integer positions back to NEWS_DATA row dicts, so
# retrieval functions can work in index space while prompt building uses rows.
def query_news(indices):
    """Retrieve elements from NEWS_DATA using a list of indices."""
    return [NEWS_DATA[index] for index in indices]


# ---------------------------------------------------------------------------
# 3.2 - BM25 Retrieve (GRADED EXERCISE 1)
# ---------------------------------------------------------------------------
# BM25 is a keyword retriever: it tokenizes documents and scores matches using
# term frequency and inverse document frequency. Build one searchable string
# per article from title + description, create a BM25Retriever holding those
# strings as its corpus, tokenize the corpus, and index the tokens. Keeping the
# corpus list lets retrieved strings map back to NEWS_DATA positions.
corpus = [x["title"] + " " + x["description"] for x in NEWS_DATA]
BM25_RETRIEVER = bm25s.BM25(corpus=corpus)
TOKENIZED_DATA = bm25s.tokenize(corpus)
BM25_RETRIEVER.index(TOKENIZED_DATA)

# Run a sample query through BM25 the same way: tokenize the query, ask for
# the top 3 results and scores, and print each returned document's position in
# the corpus. retrieve returns (results, scores) batched per query, so results[0]
# is the list of document strings for this single query.
sample_query = "What are the recent news about GDP?"
tokenized_sample_query = bm25s.tokenize(sample_query)
results, scores = BM25_RETRIEVER.retrieve(tokenized_sample_query, k=3)
print(f"Results for query: {sample_query}\n")
for doc in results[0]:
    print(f"Document retrieved {corpus.index(doc)} : {doc}\n")


# Graded exercise 1 wraps that workflow in an index-returning function. It
# tokenizes the query, retrieves the top_k corpus strings, and converts each
# string to a NEWS_DATA index via corpus.index. The unittest fixes both the
# expected indices and the required return type (a list).
def bm25_retrieve(query: str, top_k: int = 5):
    """Retrieve top-k document indices for a query with BM25."""
    ### START CODE HERE ###

    tokenized_query = bm25s.tokenize(query)
    results, scores = BM25_RETRIEVER.retrieve(tokenized_query, k=top_k)
    # results is batched per query; results[0] holds the top_k strings.
    results = results[0]
    top_k_indices = [corpus.index(result) for result in results]

    ### END CODE HERE ###

    return top_k_indices


# Try the BM25 retriever on a question and run its grader.
print(bm25_retrieve("What are the recent news about GDP?"))
unittests.test_bm25_retrieve(bm25_retrieve)


# ---------------------------------------------------------------------------
# 3.3 / 3.4 - Semantic search with pre-computed embeddings
# ---------------------------------------------------------------------------
# Semantic search embeds the query with the BGE model and compares that vector
# against EMBEDDINGS, the precomputed matrix loaded from embeddings.joblib. Row
# order of EMBEDDINGS matches NEWS_DATA, so similarity positions are document
# indices.
EMBEDDINGS = joblib.load("embeddings.joblib")
model = get_embedding_model()

# Inspect the vector the model produces for a sample query (first 40 numbers).
query = "RAG is awesome"
model.encode(query)[:40]

# Compare related and unrelated sentence embeddings. cosine_similarity returns
# a list of scores aligned with the candidate vectors, so [0] reads the single
# pair value; related sentences should score higher than unrelated ones.
query1 = "What are the primary colors"
query2 = "Yellow, red and blue"
query3 = "Cats are friendly animals"
query1_embed = model.encode(query1)
query2_embed = model.encode(query2)
query3_embed = model.encode(query3)
print(
    f"Similarity between '{query1}' and '{query2}' = "
    f"{cosine_similarity(query1_embed, query2_embed)[0]}"
)
print(
    f"Similarity between '{query1}' and '{query3}' = "
    f"{cosine_similarity(query1_embed, query3_embed)[0]}"
)

# End-to-end manual semantic search: embed a query, score it against every
# document embedding, sort descending with argsort(-scores), keep the top 2
# indices, and expand them into rows with query_news.
query = "Taylor Swift"
query_embed = model.encode(query)
similarity_scores = cosine_similarity(query_embed, EMBEDDINGS)
similarity_indices = np.argsort(-similarity_scores)
top_2_indices = similarity_indices[:2]
print(top_2_indices)
query_news(top_2_indices)


# Graded exercise 2 packages the workflow above. It encodes the query, scores
# all documents, takes the first top_k sorted positions, and converts numpy
# integers to plain Python ints so equality checks against expected lists work.
def semantic_search_retrieve(query, top_k=5):
    """Retrieve top-k document indices by cosine similarity."""
    ### START CODE HERE ###

    query_embedding = model.encode(query)
    similarity_scores = cosine_similarity(query_embedding, EMBEDDINGS)
    similarity_indices = np.argsort(-similarity_scores)
    top_k_indices_array = similarity_indices[:top_k]

    ### END CODE HERE ###

    top_k_indices = [int(x) for x in top_k_indices_array]
    return top_k_indices


# Try semantic retrieval on the GDP question and run its grader.
print(semantic_search_retrieve("What are the recent news about GDP?"))
unittests.test_semantic_search_retrieve(semantic_search_retrieve, EMBEDDINGS)


# ---------------------------------------------------------------------------
# 3.5 - Reciprocal Rank Fusion (GRADED EXERCISE 3)
# ---------------------------------------------------------------------------
# Graded exercise 3 fuses two ranked index lists with Reciprocal Rank Fusion.
# Each list contributes 1/(rank + K) to every item's score, so documents ranked
# highly by either retriever gain points and rise in the combined ordering.
def reciprocal_rank_fusion(list1, list2, top_k=5, K=60):
    """Fuse two ranked lists with Reciprocal Rank Fusion."""
    ### START CODE HERE ###

    rrf_scores = {}
    for lst in [list1, list2]:
        # Ranks start at 1, so each list's best item gets 1/(1 + K).
        for rank, item in enumerate(lst, start=1):
            if item not in rrf_scores:
                rrf_scores[item] = 0
            rrf_scores[item] += 1 / (rank + K)

    # Sort distinct indices by accumulated score, highest first, and keep top_k.
    sorted_items = sorted(rrf_scores, key=rrf_scores.get, reverse=True)
    top_k_indices = [int(x) for x in sorted_items[:top_k]]

    ### END CODE HERE ###

    return top_k_indices


# Build the semantic and BM25 lists for the same GDP query, fuse them, and
# print all three lists so the reordering is visible before running the grader.
list1 = semantic_search_retrieve("What are the recent news about GDP?")
list2 = bm25_retrieve("What are the recent news about GDP?")
rrf_list = reciprocal_rank_fusion(list1, list2)
print(f"Semantic Search List: {list1}")
print(f"BM25 List: {list2}")
print(f"RRF List: {rrf_list}")
unittests.test_reciprocal_rank_fusion(reciprocal_rank_fusion)


# ---------------------------------------------------------------------------
# 4.1 - Creating the final prompt
# ---------------------------------------------------------------------------
# Turn the chosen retriever's indices into a RAG prompt. With use_rag=False the
# bare query is returned for the baseline. If the retriever is
# reciprocal_rank_fusion, first build both candidate lists and fuse them;
# otherwise call the retriever directly with query and top_k.
def generate_final_prompt(query, top_k, retrieve_function=None, use_rag=True):
    """Build a prompt from the selected retriever's top-k documents."""
    prompt = query
    if not use_rag:
        return prompt

    if retrieve_function.__name__ == "reciprocal_rank_fusion":
        list1 = semantic_search_retrieve(query, top_k)
        list2 = bm25_retrieve(query, top_k)
        top_k_indices = retrieve_function(list1, list2, top_k)
    else:
        top_k_indices = retrieve_function(query=query, top_k=top_k)

    # Fetch full rows for those indices, format each as Title/Description/
    # Published at/URL, and join the blocks with newlines for the prompt.
    relevant_documents = query_news(top_k_indices)
    formatted_documents = []
    for document in relevant_documents:
        formatted_document = (
            f"Title: {document['title']}, "
            f"Description: {document['description']}, "
            f"Published at: {document['published_at']}\n"
            f"URL: {document['url']}"
        )
        formatted_documents.append(formatted_document)
    retrieve_data_formatted = "\n".join(formatted_documents)

    prompt = (
        "Answer the user query below. There will be provided additional "
        "information for you to compose your answer. The relevant information "
        "provided is from 2024 and it should be added as your overall knowledge "
        "to answer the query, you should not rely only on this information to "
        "answer the query, but add it to your overall knowledge.\n"
        f"Query: {query}\n"
        f"2024 News: {retrieve_data_formatted}"
    )
    return prompt


# ---------------------------------------------------------------------------
# 4.2 - Experimenting with the RAG system
# ---------------------------------------------------------------------------
# llm_call wires prompt generation to the Together chat helper: it passes the
# retriever choice through, sends the resulting prompt, and returns the
# assistant's content string.
def llm_call(query, retrieve_function=None, top_k=5, use_rag=True):
    prompt = generate_final_prompt(
        query, top_k=top_k, retrieve_function=retrieve_function, use_rag=use_rag
    )
    generated_response = generate_with_single_input(prompt)
    return generated_response["content"]


# Ask the pipeline with semantic search enabled and print the response.
query = "Recent news in technology. Provide sources."
print(llm_call(query, retrieve_function=semantic_search_retrieve))

# The course notebook opens an ipywidgets UI here. In a notebook, run:
# display_widget(
#     llm_call,
#     semantic_search_retrieve,
#     bm25_retrieve,
#     reciprocal_rank_fusion,
# )
