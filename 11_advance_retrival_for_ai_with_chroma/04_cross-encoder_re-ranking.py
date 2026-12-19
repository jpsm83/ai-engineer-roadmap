from pathlib import Path

from helper_utils import load_chroma, word_wrap, project_embeddings
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
import numpy as np

BASE_DIR = Path(__file__).resolve().parent

embedding_function = SentenceTransformerEmbeddingFunction()

# Rebuild the in-memory Chroma collection from the annual report PDF.
chroma_collection = load_chroma(filename=BASE_DIR / 'microsoft_annual_report_2022.pdf', collection_name='microsoft_annual_report_2022', embedding_function=embedding_function)
print(chroma_collection.count())

# Re-ranking the long tail

# Retrieve a wider candidate set (top 10) so the cross-encoder has more chunks
# to reorder than the default top-5 retrieval would give.
query = "What has been the investment in research and development?"
results = chroma_collection.query(query_texts=query, n_results=10, include=['documents', 'embeddings'])

retrieved_documents = results['documents'][0]

# Print the initial embedding-based ranking (1st through 10th chunk).
for document in results['documents'][0]:
    print(word_wrap(document))
    print('')

# CrossEncoder scores each (query, document) pair together, unlike embedding
# similarity which encodes query and document separately. This reranker reads
# the query and passage jointly to judge relevance.
from sentence_transformers import CrossEncoder
cross_encoder = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')

# pair each query with its candidate document; predict returns one relevance
# score per pair, higher meaning more relevant.
pairs = [[query, doc] for doc in retrieved_documents]
scores = cross_encoder.predict(pairs)
print("Scores:")
for score in scores:
    print(score)

# argsort ascending then [::-1] gives indices from highest to lowest score.
# Adding 1 turns the 0-based index into the 1-based position in
# retrieved_documents printed above, so the reader can map indices to chunks.
print("New Ordering:")
for o in np.argsort(scores)[::-1]:
    print(o+1)

# Re-ranking with Query Expansion

# Hardcoded alternative queries that approach the same revenue-growth topic
# from different angles. They broaden recall before the cross-encoder reranks.
original_query = "What were the most important factors that contributed to increases in revenue?"
generated_queries = [
    "What were the major drivers of revenue growth?",
    "Were there any new product launches that contributed to the increase in revenue?",
    "Did any changes in pricing or promotions impact the revenue growth?",
    "What were the key market trends that facilitated the increase in revenue?",
    "Did any acquisitions or partnerships contribute to the revenue growth?"
]

# Query with the original plus all generated queries in one call; results hold
# one top-10 document list per query.
queries = [original_query] + generated_queries

results = chroma_collection.query(query_texts=queries, n_results=10, include=['documents', 'embeddings'])
retrieved_documents = results['documents']

# Deduplicate the retrieved documents
# Flatten the per-query document lists into a set so each chunk appears once.
unique_documents = set()
for documents in retrieved_documents:
    for document in documents:
        unique_documents.add(document)

# Sets have arbitrary order; converting to a list gives stable indexing for the
# reranking step below.
unique_documents = list(unique_documents)

# Score every unique candidate against the ORIGINAL query only with the
# cross-encoder, so all chunks are reranked on the same question.
pairs = []
for doc in unique_documents:
    pairs.append([original_query, doc])

scores = cross_encoder.predict(pairs)


print("Scores:")
for score in scores:
    print(score)

# Print indices from highest to lowest score. These are 0-based positions in
# unique_documents (unlike the 1-based positions in the first demo).
print("New Ordering:")
for o in np.argsort(scores)[::-1]:
    print(o)
