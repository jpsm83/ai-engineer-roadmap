# ---------------------------------------------------------------------------
# Study copy: model and dataset downloads are disabled to keep this repository
# light. To run this lab later, remove this SystemExit guard and uncomment the
# model-loading block further down.
# ---------------------------------------------------------------------------
raise SystemExit(
    "Downloads are disabled in this study copy. "
    "See the comments in 03_retrival_metrics.py to enable them."
)

# fetch_20newsgroups downloads the labeled news corpus (a dict-like bunch with
# .data documents and integer .target labels). target_names maps those label
# numbers to readable category names such as "sci.space".
import pandas as pd
from sentence_transformers import SentenceTransformer
from sklearn.datasets import fetch_20newsgroups
import numpy as np
import joblib
import os


# Load the 20 Newsgroups dataset and put its text and labels in a DataFrame so
# rows can be indexed later with df.iloc[...].
# Load the 20 Newsgroups dataset
newsgroups_train = fetch_20newsgroups(subset='train', shuffle=True, random_state=42)

# Convert the dataset to a DataFrame
df = pd.DataFrame({
    'text': newsgroups_train.data,
    'category': newsgroups_train.target
})

print(df.head())

print("\nDataset Size:", df.shape)
print("\nNumber of Categories:", len(newsgroups_train.target_names))
print("\nCategories:", newsgroups_train.target_names)

print(f"TEXT:\n\t{df['text'][0]}\nCATEGORY:\n\t{newsgroups_train.target_names[df['category'][0]]}")

# Study copy: uncomment this model-loading block after removing the guard at
# the top of the file.
# On the DeepLearning.AI lab the model is loaded from the local MODELS directory
# and the document embeddings are loaded from embeddings.joblib.
# Locally, load the same model from Hugging Face and build the embeddings if the file is absent.
# model_name = "BAAI/bge-base-en-v1.5"
# local_model_path = os.environ.get("MODELS")
# if local_model_path:
#     model = SentenceTransformer(os.path.join(local_model_path, model_name))
# else:
#     model = SentenceTransformer(model_name)

# The cached embeddings file holds one vector per dataset row, in the same
# order as df. If it is absent, encode every document with the model and save
# the array so later runs (and the retrieval comparison below) can reuse it.
embeddings_path = os.path.join(os.path.dirname(__file__), "embeddings.joblib")
if os.path.exists(embeddings_path):
    embedding_vectors = joblib.load(embeddings_path)
else:
    embedding_vectors = model.encode(df["text"].tolist(), batch_size=32, show_progress_bar=True)
    joblib.dump(embedding_vectors, embeddings_path)

print(len(embedding_vectors))
print(embedding_vectors[0].shape)


# Normalize the query text before encoding it; the dataset documents are
# already clean strings, so only the query goes through this step.
def preprocess_text(text):
    """
    Preprocess the text data by removing leading and trailing whitespace.
    """
    text = text.strip()
    return text


# Same cosine helper as the embeddings lab: compare one query vector with one
# document vector and return a list containing that score (hence [0] later).
def cosine_similarity(v1, array_of_vectors):
    """
    Compute the cosine similarity between a vector and an array of vectors.

    Parameters:
    v1 (array-like): The first vector.
    array_of_vectors (array-like): An array of vectors or a single vector.

    Returns:
    list: A list of cosine similarities between v1 and each vector in array_of_vectors.
    """
    v1 = np.array(v1)
    similarities = []
    if len(np.shape(array_of_vectors)) == 1:
        array_of_vectors = [array_of_vectors]
    # Iterate over each vector in the array
    for v2 in array_of_vectors:
        v2 = np.array(v2)
        # Compute the dot product of v1 and v2
        dot_product = np.dot(v1, v2)
        # Compute the norms of the vectors
        norm_v1 = np.linalg.norm(v1)
        norm_v2 = np.linalg.norm(v2)
        # Compute the cosine similarity and append to the list
        similarity = dot_product / (norm_v1 * norm_v2)
        similarities.append(similarity)
    return similarities


# Turn a score list into the indices of its k largest values. enumerate keeps
# the original position, which is the row index in df and embedding_vectors.
def top_k_greatest_indices(lst, k):
    """
    Get the indices of the top k greatest items in a list.

    Parameters:
    lst (list): The list of elements to evaluate.
    k (int): The number of top elements to retrieve by index.

    Returns:
    list: A list of indices corresponding to the top k greatest elements in lst.
    """
    indexed_list = list(enumerate(lst))
    sorted_by_value = sorted(indexed_list, key=lambda x: x[1], reverse=True)
    top_k_indices = [index for index, value in sorted_by_value[:k]]
    return top_k_indices


# Retrieval demo: encode the query, score it against every stored document
# embedding, pick the top_k indices, and print the matching rows from df.
def retrieve_documents(query, embeddings, model, top_k=5):
    """
    Retrieve the top-k most similar documents to a given query based on cosine similarity.

    Parameters:
    query (str): The search query for which similar documents are to be retrieved.
    embeddings (list): A list of document embeddings against which the query is compared.
    model (object): A model with an 'encode' method to transform the query into an embedding.
    top_k (int, optional): The number of top documents to retrieve. Defaults to 5.
    """
    query_clean = preprocess_text(query)
    query_embedding = model.encode(query_clean, convert_to_tensor=True)

    cosine_scores = []
    for x in embeddings:
        cosine_scores.append(cosine_similarity(query_embedding, x))

    top_results = top_k_greatest_indices(cosine_scores, k=top_k)

    # Display the results
    print(f"Query: {query}")
    for x in top_results:
        print(f"Document: {df.iloc[x]['text'][:200]}...")
        print(f"Category: {newsgroups_train.target_names[df.iloc[x]['category']]}...")
        print("\n\n")


# Run the retrieval loop once to inspect its ranked output before measuring
# how often the retrieved categories match a desired category.
example_query = "space exploration"
retrieve_documents(example_query, embedding_vectors, model, top_k=3)


# Precision is true positives divided by everything retrieved as relevant;
# recall is true positives divided by everything that should have been relevant.
# Both return 0.0 instead of dividing by zero on an empty denominator.
def precision(tp, tn, fp, fn):
    """
    Calculate the precision of a binary classification model.
    """
    if tp < 0 or tn < 0 or fp < 0 or fn < 0:
        raise ValueError("All input values must be non-negative.")

    if tp + fp == 0:
        return 0.0

    return tp / (tp + fp)


def recall(tp, tn, fp, fn):
    """
    Calculate the recall (sensitivity) of a binary classification model.
    """
    if tp < 0 or tn < 0 or fp < 0 or fn < 0:
        raise ValueError("All input values must be non-negative.")

    if tp + fn == 0:
        return 0.0

    return tp / (tp + fn)


# Evaluation queries each carry the category a relevant document should have.
# test_queries with their corresponding desired categories
test_queries = [
    {"query": "advancements in space exploration technology", "desired_category": "sci.space"},
    {"query": "real-time rendering techniques in computer graphics", "desired_category": "comp.graphics"},
    {"query": "latest findings in cardiovascular medical research", "desired_category": "sci.med"},
    {"query": "NHL playoffs and team performance statistics", "desired_category": "rec.sport.hockey"},
    {"query": "impacts of cryptography in online security", "desired_category": "sci.crypt"},
    {"query": "the role of electronics in modern computing devices", "desired_category": "sci.electronics"},
    {"query": "motorcycles maintenance tips for enthusiasts", "desired_category": "rec.motorcycles"},
    {"query": "high-performance baseball tactics for championships", "desired_category": "rec.sport.baseball"},
    {"query": "historical influence of politics on society", "desired_category": "talk.politics.misc"},
    {"query": "latest technology trends in the Windows operating system", "desired_category": "comp.os.ms-windows.misc"}
]


# For each query, retrieve the top_k documents and compare each one's dataset
# category with desired_category. Hits in the top_k become true positives;
# everything else retrieved is a false positive. The false-negative line counts
# desired-category hits in the top_k and subtracts true positives, matching the
# lesson's simplified setup. Returns one {query, precision, recall} dict per query.
def compute_metrics(queries, embeddings, model, top_k=5):
    """
    Compute precision and recall metrics for a list of queries against a dataset of document embeddings.

    Parameters:
    queries (list): A list of dictionaries, each containing a "query" and a "desired_category".
    embeddings (list): A list of document embeddings to which queries will be compared.
    model (object): A model with an 'encode' method to transform queries into embeddings.
    top_k (int, optional): The number of top documents to consider for each query. Defaults to 5.

    Returns:
    list: A list of dictionaries, each containing the query, its precision, and recall.
    """

    results = []

    for item in queries:
        query = item["query"]
        desired_category = item["desired_category"]

        query_clean = preprocess_text(query)
        query_embedding = model.encode(query_clean, convert_to_tensor=True)

        # Compute cosine similarities with the dataset embeddings
        cosine_scores = []
        for x in embedding_vectors:
            cosine_scores.append(cosine_similarity(query_embedding, x))

        # Retrieve top-k documents based on cosine similarity
        top_results = top_k_greatest_indices(cosine_scores, k=top_k)

        # Check the categories of the retrieved documents
        retrieved_categories = [
            newsgroups_train.target_names[df.iloc[idx]["category"]] for idx in top_results
        ]

        # Calculate true positives and false positives
        true_positives = sum(1 for cat in retrieved_categories if cat == desired_category)
        false_positives = top_k - true_positives
        # Assume all other relevant documents in this context are false negatives
        false_negatives = sum(
            newsgroups_train.target_names[df.iloc[idx]["category"]] == desired_category
            for idx in top_results
        ) - true_positives
        # TN (True Negatives) is generally not well-defined in this informational retrieval context
        true_negatives = 0

        # Calculate precision and recall using defined functions
        p = precision(true_positives, true_negatives, false_positives, false_negatives)
        r = recall(true_positives, true_negatives, false_positives, false_negatives)

        # Append the results to the list
        results.append({
            "query": query,
            "precision": p,
            "recall": r,
        })

    return results


# Run the metric loop over all test queries and print each query's scores.
results = compute_metrics(test_queries, embedding_vectors, model)

print("Results:")
for result in results:
    print(f"Query: {result['query']}, Precision: {result['precision']:.2f}, Recall: {result['recall']:.2f}")
