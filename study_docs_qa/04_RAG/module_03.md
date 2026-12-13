# Retrieval Augmented Generation (RAG) — Information Retrieval with Vector Databases — Q&A

Fast-reference notes for Zain Hasan's *Retrieval Augmented Generation (RAG)* (DeepLearning.AI).
**Approximate nearest neighbors → vector databases → chunking → advanced chunking → query parsing → cross-encoders and ColBERT (Contextualized Late Interaction over BERT) → reranking.**

---

## Part 1 — Approximate nearest neighbors

**Question: Why does exact k-nearest-neighbors search not scale?**
**K-nearest neighbors (KNN)** compares the query vector with every stored vector and sorts by distance, so one search costs one distance calculation per document. That cost grows linearly with the collection: fine for thousands of vectors, too slow for millions or billions. ANN (approximate nearest neighbor)trades exactness for speed.

**Question: What is approximate nearest neighbors search?**
**Approximate nearest neighbors (ANN)** uses an index structure to visit only a small part of the collection, so it returns close vectors without comparing against all of them. It is not guaranteed to find the true closest vectors, but in practice it finds good neighbors far faster.

**Question: How does a navigable small world graph find neighbors?**
A **navigable small world (NSW)** graph stores one node per vector and connects each node to its nearest neighbors. A search enters at one node, walks along edges toward closer vectors, and stops when no neighbor is closer. It follows the best local step, so it can miss the globally closest vector, but it reaches a good neighbor in few hops.

**Question: What does HNSW (Hierarchical Navigable Small World) add to that graph?**
**Hierarchical navigable small world (HNSW (Hierarchical Navigable Small World))** stacks graphs in layers, and each higher layer holds an exponentially smaller random subset of the vectors below (for example 1,000 → 100 → 10). The search makes large jumps in the sparse top layer, then refines in the denser lower layers, which turns the cost from linear in the collection into approximately logarithmic. HNSW (Hierarchical Navigable Small World) is the default index type in Weaviate.

**Question: What does ANN (approximate nearest neighbor)cost, and how do you tune it?**
The proximity graph costs compute and memory to build, and it is usually held in memory, so the index size grows with the collection. A query returns approximate results, so recall is slightly below exact KNN. Raise the search-time `ef` value to widen the candidate list and improve recall at the cost of latency.

---

## Part 2 — Vector databases

**Question: What is a vector database?**
A **vector database** stores high-dimensional vectors together with their source objects and metadata, and searches them with an ANN (approximate nearest neighbor)index. It adds persistence, filtering, updates, and batch ingestion around the index, which a plain array of vectors does not provide.

**Question: Why not use a relational database for vector search?**
A relational database can store vectors, but without a vector index it compares the query against rows one by one, which behaves like exact KNN. A vector database maintains an ANN (approximate nearest neighbor)index and computes vector distances natively, so it scales to large collections.

**Question: What is a collection?**
A **collection** is a named group of objects that share a schema: the stored properties, the vectorizer that produces each vector, and the index that searches it. Create it with `client.collections.create` and read it with `client.collections.use`.

**Question: How is an object turned into a vector?**
A **vectorizer** turns the chosen text properties into one embedding, either inside Weaviate through a model integration or at an external inference endpoint. Properties you leave out are still stored for filtering and display but do not affect the vector, so choose the fields a question should match. Note that the current client uses `vector_config` and `Configure.Vectors`; the older names are `vectorizer_config` and `Configure.NamedVectors`.

**Question: How do you load many objects efficiently?**
Add objects through a batch context manager, which groups writes into fewer network calls and tracks failed objects. Give each object a stable UUID so a repeated import updates the existing record instead of duplicating it.

**Question: Which searches does a vector database support?**
**Semantic search** with `near_text` ranks by embedding distance, **keyword search** with `bm25` ranks by query terms, and **hybrid search** with `hybrid` fuses the two. All three accept `limit` and a metadata `filters` argument, so an ineligible object is removed before results are returned.

**Question: How does hybrid search weight its two halves?**
`alpha` sets the balance: `alpha=1` is pure vector search and `alpha=0` is pure keyword search, with values between mixing the two. Weaviate fuses the two ranked lists with relative score fusion by default, and ranked fusion is the alternative. Do not rely on a default alpha, because the effective weighting depends on the client.

```python
import weaviate
from weaviate.classes.config import Configure, DataType, Property

client = weaviate.connect_to_local()

if not client.collections.exists("Article"):
    client.collections.create(
        name="Article",
        vector_config=Configure.Vectors.text2vec_transformers(
            inference_url="http://localhost:5000",  # local inference container
        ),
        properties=[
            Property(name="title", data_type=DataType.TEXT),
            Property(name="body", data_type=DataType.TEXT),
        ],
    )

articles = client.collections.use("Article")
with articles.batch.dynamic() as batch:
    for record in records:
        batch.add_object(properties=record)

hits = articles.query.near_text(query="refund policy", limit=5)
client.close()
```

**Question: What do named vectors and multi-vectors add?**
**Named vectors** store several embeddings per object, each from a different source property or model, and a search must name its target when more than one exists. **Multi-vectors** store a matrix per object, one vector per token, which is the representation late-interaction models such as ColBERT (Contextualized Late Interaction over BERT) need.

---

## Part 3 — Chunking

**Question: Why split documents into chunks?**
**Chunking** breaks a long document into pieces that are indexed and retrieved separately. It keeps each unit specific enough to match a narrow question, and it keeps the retrieved context within the model's context window. A whole-book vector averages every topic into one vector, so a specific question cannot match it sharply.

**Question: What happens when chunks are too large or too small?**
A chunk that is too large mixes several topics in one vector and can fill the context window with irrelevant text. A chunk that is too small loses the surrounding context needed to interpret it. The useful size is the smallest piece that still makes sense on its own.

**Question: What is fixed-size chunking?**
**Fixed-size chunking** cuts the text every fixed number of characters, words, or tokens. It is simple and fast, but it can split a sentence or an idea across two chunks because the boundary ignores structure.

**Question: Why add overlap between chunks?**
**Overlap** repeats the end of one chunk at the start of the next, so a word or sentence cut at a boundary still appears whole in one chunk. Overlap improves recall but stores and embeds more text, so keep it small.

**Question: What is recursive character splitting?**
**Recursive character splitting** tries a list of separators in order, such as paragraphs, then sentences, then words, and splits at a lower level only when a piece still exceeds the size limit. The chunk size becomes a result rather than a fixed cut, so boundaries follow document structure. The separator list can target HTML tags, Markdown headers, or code blocks when the source has that structure.

**Question: How do you keep source metadata with each chunk?**
Store the parent document's fields on every chunk, such as title, URL, and chunk index or position. That metadata lets you cite the source, filter by it, and reconstruct the surrounding text.

---

## Part 4 — Advanced chunking techniques

**Question: What is semantic chunking?**
**Semantic chunking** groups sentences by meaning instead of by a fixed length. It embeds the current chunk and the next sentence, and starts a new chunk when their cosine distance crosses a threshold. Boundaries then follow the author's train of thought, at the cost of repeated embedding calls.

**Question: What is language-based chunking?**
**Language-based chunking** prompts a language model to split a document into chunks, with instructions such as keeping one concept per chunk and breaking when the topic changes. It can produce cleaner topical units than a character rule, but it adds a model call per document.

**Question: What is context-aware chunking?**
**Context-aware chunking** adds a short model-generated description to each chunk that states what the chunk is about and where it sits in the document. The added context travels with the chunk, so both retrieval and the final answer see it. It costs a preprocessing pass over every chunk.

**Question: Which chunking approach should you start with?**
Start with fixed-size chunks with overlap or recursive character splitting, because both are simple and usually adequate. Try semantic or language-based chunking only when evaluation shows the simple split is losing relevant text, and add context-aware descriptions first because they improve any base strategy at a bounded preprocessing cost.

---

## Part 5 — Query parsing

**Question: What is query parsing?**
**Query parsing** transforms the user's raw question into a better retrieval input before the search runs. It can rewrite the wording, extract entities for filters, or generate a document-like query, and it targets the mismatch between how people ask and how the collection is written.

**Question: How does query rewriting help?**
**Query rewriting** uses a model to restate the question in the vocabulary of the collection, expanding abbreviations, adding synonyms, and removing conversational noise. It helps most when the user's phrasing is vague or far from the source wording. Keep the original question for the final answer so the rewrite does not change the user's intent.

**Question: What is named entity recognition used for?**
**Named entity recognition (NER)** labels spans in the query as people, places, dates, organizations, or other types, which lets you turn them into metadata filters or targeted search terms. Label only the entity types the collection actually stores, or the extra structure adds no constraint.

**Question: What are hypothetical document embeddings?**
**Hypothetical document embeddings (HyDE (hypothetical document embeddings))** ask a model to write a plausible answer document, embed that generated document, and search with its vector instead of the question's. The retriever then matches document to document rather than question to document. It can improve recall but adds a generation call and latency.

---

## Part 6 — Cross-encoders and ColBERT (Contextualized Late Interaction over BERT)

**Question: How does a bi-encoder rank documents?**
A **bi-encoder** embeds the query and each document separately, so document vectors can be computed ahead of time and searched with ANN. It is fast and compact, but it compares two summaries and cannot model the interaction between individual query and document terms.

**Question: How does a cross-encoder differ?**
A **cross-encoder** concatenates the query and one document and runs them through the model together, producing a relevance score. It captures term-level interaction and usually ranks better than a bi-encoder, but it must score every pair at query time, so it cannot precompute or scale to a large collection.

**Question: What is ColBERT's late interaction?**
**ColBERT (Contextualized Late Interaction over BERT)** embeds each token, not each document, and scores a document by summing, for each query token, its best match among the document's tokens. This **MaxSim** step keeps token-level interaction while allowing document vectors to be precomputed.

**Question: What does ColBERT (Contextualized Late Interaction over BERT) cost?**
It stores one vector per token instead of one per document, so index size grows with the number of tokens. In exchange it approaches cross-encoder quality at bi-encoder-like speed, and vector databases increasingly support multi-vector fields for it.

---

## Part 7 — Reranking

**Question: What is reranking?**
**Reranking** takes the top candidates from a fast first-stage retriever and reorders them with a slower, more accurate scorer. The first stage casts a wide net cheaply; the reranker concentrates the best few at the top before they reach the model.

**Question: Why not use the accurate scorer on the whole collection?**
A cross-encoder or model scorer must run on each query-document pair, so scoring a large collection per query is too slow and expensive. Running it on the candidates from ANN (approximate nearest neighbor)or hybrid search keeps the quality gain within a small latency budget.

**Question: How do you rerank in a vector database?**
Weaviate accepts a `rerank` argument on `near_text`, `bm25`, and `hybrid`, with the property to score and an optional separate query. It returns the same number of results in a better order, and the collection must have a reranker enabled.

```python
from weaviate.classes.query import Rerank

hits = articles.query.near_text(
    query="cancel my subscription",
    limit=20,
    rerank=Rerank(prop="body", query="cancel subscription"),
)
```

**Question: When is model-based scoring worth it?**
A fine-tuned model can score relevance more flexibly than a cross-encoder, but it is slower and costlier. Use it as a reranker over a short candidate list, not as the first-stage retriever.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| K-nearest neighbors | Exact search that compares the query with every stored vector |
| Approximate nearest neighbors | Index-based search that visits only part of the collection |
| Navigable small world | Proximity graph traversed toward closer vectors |
| HNSW (Hierarchical Navigable Small World) | Layered proximity graph with logarithmic search cost |
| `ef` | Search-time candidate list size that trades recall for latency |
| Vector database | Store for vectors, metadata, and ANN (approximate nearest neighbor)search |
| Collection | Named group of objects with one schema and vector setup |
| Vectorizer | Model that turns chosen properties into an embedding |
| Named vector | One of several embeddings stored per object |
| Multi-vector | Per-token embedding matrix stored for one object |
| Batch import | Grouped writes that reduce network calls and report failures |
| Semantic search | Rank by embedding distance from the query |
| BM25 | Keyword rank from the query's terms |
| Hybrid search | Fused vector and keyword results |
| Alpha | Balance between vector and keyword halves of hybrid search |
| Chunking | Splitting a document into retrievable pieces |
| Fixed-size chunking | Cut at a fixed character, word, or token count |
| Overlap | Repeated text shared by adjacent chunks |
| Recursive character splitting | Split by structure markers, then by size |
| Semantic chunking | Split where sentence meaning changes |
| Language-based chunking | Model-generated topical chunk boundaries |
| Context-aware chunking | Prepend a generated description to each chunk |
| Query parsing | Transform the raw question before retrieval |
| Query rewriting | Restate the question in the collection's vocabulary |
| Named entity recognition | Label query spans by type for filters or search |
| HyDE (hypothetical document embeddings) | Search with an embedding of a generated answer document |
| Bi-encoder | Embed query and document separately |
| Cross-encoder | Score query and document together |
| ColBERT (Contextualized Late Interaction over BERT) | Late-interaction model that embeds each token |
| MaxSim | Sum of each query token's best document-token match |
| Reranking | Reorder first-stage candidates with a stronger scorer |

---

## Formulas

- **Cosine distance:** `1 - (a · b) / (‖a‖ * ‖b‖)`
- **Semantic chunk boundary:** start a new chunk when `cosine_distance(chunk, next_sentence) > threshold`
- **ColBERT MaxSim:** `score(q, d) = Σ_{i ∈ q} max_{j ∈ d} (q_i · d_j)`
- **Search cost:** HNSW (Hierarchical Navigable Small World) is approximately `O(log N)` per query versus `O(N)` for exact KNN over `N` vectors

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
