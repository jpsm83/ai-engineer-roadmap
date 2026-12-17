# Advanced Retrieval for AI with Chroma — Q&A

Fast-reference notes for Anton Troynikov's *Advanced Retrieval for AI with Chroma* (DeepLearning.AI).
**Embeddings-based retrieval → retrieval failure modes → query expansion → cross-encoder re-ranking → embedding adaptors → other techniques.**

---

## Part 1 — Embeddings-based retrieval

### Retrieval pipeline

**Question: What is embeddings-based retrieval?**
An **embedding** is a dense vector that represents a text's meaning. **Embeddings-based retrieval** embeds the query with the same model used for stored chunks, ranks chunks by **cosine similarity**, and returns the closest **top-k** results.

**Question: How do you build a retrieval index in Chroma?**
(1) Extract text and split it into **chunks** that fit the embedding model's maximum token length, because the model truncates text beyond that limit. (2) Embed the chunks. (3) Store IDs, documents, embeddings, and metadata in a Chroma collection with `get_or_create_collection` and `upsert` for repeatable ingestion.

```python
import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

client = chromadb.PersistentClient(path="./chroma")
embedding_fn = SentenceTransformerEmbeddingFunction()  # or a model from the current model list
collection = client.get_or_create_collection(
    name="documents", embedding_function=embedding_fn
)
collection.upsert(ids=["doc-1"], documents=["..."], metadatas=[{"source": "..."}])
results = collection.query(query_texts=["..."], n_results=5)
```

**Question: What does a Chroma query return, and how do you control the result count?**
`collection.query(query_texts=[...], n_results=k)` returns nested lists per input query, including `documents`, `ids`, `distances`, and `metadatas`; use `include` to request `embeddings`. `n_results` defaults to 10 in the current Python client. Use `chromadb.Client()` for an in-memory database that vanishes with the process, and `PersistentClient(path=...)` to persist on disk.

**Question: How does retrieved context reach the LLM?**
**Retrieval augmented generation (RAG)** places the retrieved chunks in the prompt and instructs the model to answer from them. The LLM writes the reply from those passages, so irrelevant passages can pull the answer off target.

### Visualizing the embedding space

**Question: Why project embeddings into two dimensions, and how?**
High-dimensional embeddings cannot be plotted directly, so **UMAP** (**Uniform Manifold Approximation and Projection**) projects them nonlinearly into two dimensions while trying to preserve neighborhoods. Fit it on collection embeddings, then transform query and retrieved embeddings with the same object. The projection is for inspection only; its distances are approximate and never rank results.

---

## Part 2 — Pitfalls of retrieval

### Semantic similarity vs. relevance

**Question: Why does vector search return results that are similar but do not answer the query?**
**Semantic similarity** measures topical closeness, while **relevance** measures whether a chunk helps answer this query for this application. The embedding model is general-purpose and knows nothing about your task, so nearest neighbors can share the topic without containing the answer.

**Question: Why does vector search return results even when nothing in the collection matches the query?**
Similarity search has no "no match": it always ranks every stored vector and returns the closest ones. A query inside a dense document region retrieves tightly related neighbors, while one outside the cloud retrieves scattered chunks from unrelated regions. An out-of-domain query therefore fills the prompt with distractors unless the pipeline checks relevance.

### Distractors and the long tail

**Question: What is a distractor, and why is it harmful?**
A **distractor** is a retrieved chunk irrelevant to the query. Distractors degrade LLM answers, and the failure is hard to diagnose because the model still writes fluent text from mixed context.

**Question: What is the long-tail problem in retrieval?**
A relevant passage can rank below the first few nearest neighbors because embedding similarity is coarse. Retrieving a wider candidate set, such as 10 or more results, and re-ranking it can bring a relevant **long-tail** chunk to the top.

**Question: Why is a single query embedding often not enough for a complex question?**
A complex question may span several concepts, but one query compresses into one point in embedding space. That point may sit closest to chunks about one aspect and miss chunks covering the others, so expanding or reformulating the query can improve recall.

---

## Part 3 — Query expansion

### Expansion with generated answers

**Question: What is query expansion?**
**Query expansion** rewrites or augments the user query before embedding it, moving the search toward a more relevant region of embedding space. Indexed documents stay unchanged; only the query is transformed.

**Question: How does expansion with a generated answer work?**
Ask an LLM to write a hypothetical answer that might appear in the corpus, then concatenate the query and that answer into a joint query. Embedding the joint text shifts the vector toward answer-like vocabulary and structure, so retrieval more likely finds chunks containing the answer.

**Question: When should you use a generated answer for expansion?**
Use it for short or vague queries whose wording lacks terms found in the documents. The generated answer is only a search probe, never presented as fact; it costs an extra LLM call and can drift off topic if poorly constrained.

### Expansion with multiple queries

**Question: How does expansion with multiple queries work?**
Prompt the LLM for several short related questions covering different aspects of the original question. Send the original and generated queries in one Chroma call with `query_texts=[original, *generated]`, then merge the nested per-query results and deduplicate chunks by ID. Ask for a bounded number of complete, short questions, one per line, without compound sentences or numbering, and filter the returned lines before querying.

**Question: What are the tradeoffs of multiple-query expansion?**
It improves recall for multi-aspect questions by searching several regions of embedding space. It also adds results, duplicates, distractors, and latency, so deduplicate and re-rank candidates against the original query before keeping top k.

```python
from openai import OpenAI

client = OpenAI()
response = client.chat.completions.create(
    model="<model-id>",  # take the id from the provider's current model list
    messages=[
        {"role": "system", "content": "Suggest up to five related questions, one per line."},
        {"role": "user", "content": query},
    ],
)
generated = [line.strip() for line in response.choices[0].message.content.splitlines() if line.strip()]
```

---

## Part 4 — Cross-encoder re-ranking

### Bi-encoders vs. cross-encoders

**Question: What is the difference between a bi-encoder and a cross-encoder?**
A **bi-encoder** embeds query and document separately, so document vectors can be precomputed, but the texts never attend to each other. A **cross-encoder** feeds a query-document pair jointly through a transformer and outputs one relevance score; it is more accurate but must run per candidate and is too slow for the whole corpus. Use the bi-encoder for recall and the cross-encoder to re-rank a bounded candidate list.

**Question: What does re-ranking do?**
**Re-ranking** scores the retrieved candidates conditioned on the query and reorders them so the most relevant come first. The score changes with the query because the reranker can emphasize different query parts than embedding similarity does.

### Re-ranking a candidate list

**Question: How do you re-rank candidates with a cross-encoder in current Sentence Transformers?**
Load a `CrossEncoder` with a current model ID from the model list, retrieve more candidates than needed from Chroma, and call `rank(query, documents)`, which returns entries sorted by score with `corpus_id`. `predict([(query, doc), ...])` remains available for raw per-pair scores. MS MARCO models return logits rather than 0 to 1 scores; pass `activation_fn=torch.nn.Sigmoid()` for calibrated scores without changing the ranking.

```python
from sentence_transformers import CrossEncoder

reranker = CrossEncoder("<reranker-model-id>")  # take the id from the current model list
reranked = reranker.rank(query, candidates)
top_documents = [candidates[item["corpus_id"]] for item in reranked[:5]]
```

**Question: How do you combine query expansion with re-ranking?**
Collect and deduplicate chunks from the original and expanded queries, score every unique chunk against the original query with the cross-encoder, and keep the top k. Re-ranking removes distractors from the broad pool while preserving expansion's extra recall.

**Question: When should you add a reranker?**
Add it when relevant chunks are in the candidate list but ranked low or buried among distractors, and the latency budget can absorb the scoring call. A reranker only reorders received candidates, so widen `n_results` first if the right chunk never enters the list.

---

## Part 5 — Embedding adaptors

### What an adaptor does

**Question: What is an embedding adaptor?**
An **embedding adaptor** is a small learnable transformation applied to the query embedding after the embedding model and before vector search, such as the linear map `q' = W q`. It is trained from relevance feedback to reshape embedding space for a specific corpus or application; documents stay in the original space, and only the query is transformed.

**Question: How does an adaptor help retrieval?**
It stretches embedding dimensions relevant to the application's queries and squeezes dimensions that matter less, pulling relevant query-document pairs closer in cosine similarity and pushing irrelevant pairs apart.

**Question: When is an adaptor appropriate?**
Use it when you have relevance feedback for your corpus, or can synthesize a starting set, and base embeddings still rank relevant documents too low. Real user feedback is preferred; LLM labels are a bootstrap.

### Building feedback data

**Question: How do you build adaptor training data without user feedback?**
(1) Ask an LLM to generate representative domain queries. (2) Retrieve candidates for each query from Chroma. (3) Label each query-chunk pair relevant or irrelevant, for example by asking an LLM yes or no, and store the query embedding, document embedding, and label.

**Question: Why use +1 and -1 labels with cosine similarity?**
Cosine similarity ranges from -1 to 1, so a relevant pair can be trained toward `+1` and an irrelevant pair toward `-1`. Training the score with mean squared error teaches the adaptor to separate positive from negative pairs in direction.

### Training and applying the adaptor

**Question: How is the adaptor trained?**
Initialize a weight matrix `W` of size `d_model × d_model`, map each query embedding to `W q`, compute cosine similarity with its document embedding, and compare that score with the label using MSE loss. Backpropagate and update `W` with a PyTorch optimizer such as `torch.optim.Adam`; the course's manual gradient step is a simplified version.

```python
import torch
from torch import nn

adaptor = nn.Linear(dim, dim, bias=False)  # W: maps query embeddings only
optimizer = torch.optim.Adam(adaptor.parameters(), lr=1e-3)
for _ in range(epochs):
    adapted = adaptor(query_embeddings)  # shape: (n, dim)
    scores = nn.functional.cosine_similarity(adapted, doc_embeddings)
    loss = nn.functional.mse_loss(scores, labels)  # labels: +1 relevant, -1 irrelevant
    optimizer.zero_grad()
    loss.backward()
    optimizer.step()
```

**Question: How do you apply a trained adaptor at query time?**
Embed the query with the same embedding model, transform it with `W`, and pass the adapted vector to Chroma with `query(query_embeddings=[adapted])`. Do not use `query_texts`, because Chroma would embed the unadapted query again; documents need no re-embedding.

---

## Part 6 — Other techniques

### Research directions

**Question: What other retrieval improvements does the course identify?**
The course points to fine-tuning the embedding model directly on relevance data, fine-tuning the LLM to reason over retrieved results, using a neural network or transformer adaptor, a stronger relevance model than a cross-encoder, and learned or transformer-based chunking. These are active research directions, so evaluate changes on your own queries and corpus.

**Question: Why does chunking quality matter so much for retrieval?**
Chunking is often overlooked, but retrieval quality depends on how source text is split before indexing. Chunks should stay coherent, fit the model's maximum input length so the tail is not truncated, and carry enough context to answer a question; chunk size and boundaries change which chunks are retrieved.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Embedding | Dense vector representing a text's meaning. |
| Bi-encoder | Model that embeds query and document separately for fast vector search. |
| Cross-encoder | Model that jointly scores a query-document pair for relevance. |
| Cosine similarity | Normalized dot product measuring the angle between two vectors. |
| Vector database | Store that indexes embeddings for nearest-neighbor retrieval. |
| Chroma | Vector database used to store documents, embeddings, and metadata. |
| Chunking | Splitting source text into passages small enough to embed and retrieve. |
| Top-k retrieval | Returning the k nearest stored vectors to a query vector. |
| UMAP | Nonlinear projection used to visualize high-dimensional embeddings in 2D. |
| Semantic similarity | General topical closeness between a query and a document. |
| Relevance | Whether a retrieved chunk actually helps answer the query. |
| Distractor | Irrelevant retrieved chunk that can mislead the LLM. |
| Long tail | Relevant results ranked below the first few nearest neighbors. |
| Query expansion | Rewriting or augmenting a query before embedding it. |
| Expansion with a generated answer | Adding an LLM-written hypothetical answer to the query text. |
| Expansion with multiple queries | Querying with several related questions and pooling the results. |
| Re-ranking | Reordering candidates with a query-conditioned relevance score. |
| Embedding adaptor | Learned transformation applied to query embeddings before search. |
| Relevance feedback | Labels indicating whether retrieved results are relevant to queries. |

---

## Formulas

- **Cosine similarity:** `cos(q, d) = (q · d) / (‖q‖ ‖d‖)`
- **Adapted query:** `q' = W q`
- **Adaptor score:** `s(q, d) = cos(W q, d)`
- **Adaptor loss:** `L = (s(q, d) - y)²`, where `y = +1` for relevant and `y = -1` for irrelevant

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
