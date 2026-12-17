# Retrieval Augmented Generation (RAG) — Information Retrieval and Search Foundations — Q&A

Fast-reference notes for Zain Hasan's *Retrieval Augmented Generation (RAG)* (DeepLearning.AI).
**Retriever architecture → metadata filtering → keyword search → semantic search → hybrid search → retrieval evaluation.**

---

## Part 1 — Retriever architecture

**Question: What does the retriever return?**
The **retriever** turns the question into a ranked list of passages from the knowledge base. It may rank by keywords, by embedding similarity, or by both, and it drops any passage that fails a metadata constraint. Those passages are what the augmented prompt is built from.

**Question: Why measure retrieval before the written answer?**
The retriever chooses the text the model will see. A passage it drops never reaches the model, and a weak passage it ranks highly can still steer the reply. Score the ranked list on its own, then score the reply.

---

## Part 2 — Metadata filtering

**Question: What is a metadata filter?**
A **metadata filter** keeps a document only when its stored fields match the constraint: a date range, a source, a language, a category, or who may read it. A failed filter removes the document even when its text score is high.

**Question: When do you apply the filter?**
Apply it so an ineligible document cannot occupy a slot in the result. A keyword index can intersect the filter with its matches during lookup. An approximate vector search often ranks first and filters second, so ask for more candidates than you will keep, or the filter can return a short list.

---

## Part 3 — Keyword search

**Question: What is keyword search?**
**Keyword search** ranks documents from the query's own tokens. A document scores only from tokens it contains, so a paraphrase that shares none of them scores nothing. It is how you find an exact name, code, or rare term.

### Term frequency and inverse document frequency

**Question: How does term frequency differ from a binary match?**
A binary match scores 1 when the term occurs and 0 when it does not. **Term frequency (TF)** counts the occurrences in that document, so a repeat adds score. Divide by the document length when a long document should not win merely by having more words.

**Question: What does inverse document frequency add?**
**Inverse document frequency (IDF)** is high for a term that appears in few documents and low for a term that appears in most of them, so common tokens stop dominating the rank. Build the query vector with the document frequencies learned from the corpus.

**Question: How do you rank with TF-IDF?**
**TF-IDF** is term frequency times inverse document frequency, one weight per vocabulary term, so the document and the query are vectors ranked by cosine similarity. Fit `TfidfVectorizer` on the documents and `transform` the query: the defaults `smooth_idf=True` and `norm="l2"` use idf `log((1 + n) / (1 + df(t))) + 1` and make that cosine a dot product. The form without smoothing is `log(n / df(t))`.

```python
from sklearn.feature_extraction.text import TfidfVectorizer

vectorizer = TfidfVectorizer()  # smooth_idf=True, norm="l2"
doc_matrix = vectorizer.fit_transform(documents)
query_vec = vectorizer.transform([query])
scores = (doc_matrix @ query_vec.T).toarray().ravel()
```

### BM25

**Question: How does BM25 change term frequency?**
**BM25** multiplies a saturated term frequency by an inverse-document-frequency weight. Further repeats of a term add less and less, and document length is scaled against the average length. In `bm25s` the defaults are `k1=1.5`, `b=0.75`, and `method="lucene"`.

**Question: How do you retrieve with BM25?**
Tokenize the corpus with `bm25s.tokenize`, build `bm25s.BM25`, and `index` those corpus tokens once, then tokenize the query and call `retrieve` with `k`. An `index` call on the query tokens replaces the collection.

---

## Part 4 — Semantic search

**Question: What is semantic search?**
**Semantic search** embeds the query and each document with the same model and ranks by vector distance, so a paraphrase can match with no shared tokens. The vectors follow contexts that co-occurred in training, so a factually closer document can still rank below one that shares more of that training context. A rare exact string can also be missed when the vectors never placed it nearby.

### Cosine similarity and Euclidean distance

**Question: When do cosine similarity and Euclidean distance disagree?**
**Cosine similarity** scores the angle, so a larger value is closer and magnitude does not matter. **Euclidean distance** is the straight-line gap, so a smaller raw distance is closer, and the two metrics can choose different neighbors. `model.similarity` defaults to cosine, and its euclidean setting returns the negative distance, so a higher score is still the closer vector.

### The embedding model

**Question: How do you embed the query and the passages?**
Load `SentenceTransformer` with an id from the current embedding model list, encode passages with `encode_document` and the query with `encode_query`, then rank with `model.similarity`. `encode_query` applies the model's query prompt when one is defined, and that prompt belongs on the query alone. The older call encodes both sides with `encode`.

**Question: What happens to text past the model's maximum length?**
Tokens past the maximum length are dropped, so that tail is absent from the vector and cannot be matched. Read the maximum on the model card. For the BGE English v1.5 models it is 512 tokens.

---

## Part 5 — Hybrid search

**Question: What is hybrid search?**
**Hybrid search** runs keyword search and semantic search, then merges the two ranked lists. Keyword search supplies the exact tokens and semantic search supplies the paraphrases, which is what a query needs when it contains a rare string and also describes a situation.

**Question: Why fuse ranks instead of adding the raw scores?**
A BM25 score and a cosine sit on different scales, so adding them favors whichever scale is larger. **Reciprocal rank fusion** adds `1 / (k + rank)` from each list, with rank starting at 1 and the usual `k` at 60. A document near the top of both lists beats a document that wins only one.

**Question: Where does the metadata filter sit relative to the merge?**
Drop failures before the merge when each index can apply the filter. When a search can filter only after it ranks, over-fetch, drop the failures, and then fuse, so a rejected document does not consume a slot.

```python
import bm25s
from sentence_transformers import SentenceTransformer

embedder = SentenceTransformer(embedding_model)  # id from the current embedding model list
keyword = bm25s.BM25()  # k1=1.5, b=0.75, method="lucene"
keyword.index(bm25s.tokenize(corpus))
doc_vectors = embedder.encode_document(corpus)

def keyword_ids(query: str, k: int) -> list[int]:
    ids, _scores = keyword.retrieve(bm25s.tokenize(query), k=k)
    return [int(i) for i in ids[0]]

def semantic_ids(query: str, k: int) -> list[int]:
    scores = embedder.similarity(embedder.encode_query(query), doc_vectors).flatten()
    return [int(i) for i in scores.argsort(descending=True)[:k]]

def reciprocal_rank_fusion(rankings: list[list[int]], k: int = 60) -> list[int]:
    fused = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (k + rank)
    return sorted(fused, key=fused.get, reverse=True)
```

---

## Part 6 — Evaluating retrieval

**Question: What do precision at k and recall at k measure?**
You need questions whose relevant documents are labeled. **Precision at k** is the share of the top k that are relevant, `(relevant in top k) / k`. **Recall at k** is the share of the relevant set that the top k captured, `(relevant in top k) / (relevant in the collection)`.

**Question: What happens when you raise k?**
Precision usually falls, because later ranks are weaker, and recall rises, because more of the relevant set can appear. For the prompt, k is also a context-window budget. A larger k that no longer fits does not make a better prompt.

**Question: What does a topic label measure?**
When the only label is a topic, a hit counts as relevant because it shares that topic. That count is a proxy. Passage-level labels are what tell you the retrieved text can support the reply.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Retriever | Component that turns a question into ranked passages |
| Metadata filter | Constraint on stored fields that removes ineligible documents |
| Keyword search | Rank documents by the query's own tokens |
| Term frequency | How often a term occurs in one document |
| Inverse document frequency | Weight that rises as a term appears in fewer documents |
| TF-IDF | Term frequency times inverse document frequency, ranked by cosine |
| BM25 | Keyword rank with saturated term frequency and a length scaling |
| k1 | BM25 parameter for how fast extra term repeats stop helping |
| b | BM25 parameter for how strongly document length is scaled |
| Semantic search | Rank documents by embedding distance from the query |
| Cosine similarity | Angle between two vectors; larger means closer |
| Euclidean distance | Straight-line gap between two vectors; smaller means closer |
| Hybrid search | Keyword search and semantic search merged into one list |
| Reciprocal rank fusion | Sum of `1 / (k + rank)` across ranked lists |
| Precision at k | Share of the top k results that are relevant |
| Recall at k | Share of all relevant documents that appear in the top k |

---

## Formulas

- **Smoothed IDF** (`TfidfVectorizer` default, natural log): `log((1 + n) / (1 + df(t))) + 1`
- **Cosine similarity:** `np.dot(q, d) / (np.linalg.norm(q) * np.linalg.norm(d))`
- **Euclidean distance:** `np.sqrt(np.sum((q - d) ** 2))`
- **BM25, one query term:** `idf(t) * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * |d| / avgdl))`. The `bm25s` lucene term-frequency term divides that fraction by `(k1 + 1)`, which leaves the ranking unchanged.
- **Lucene IDF** (`bm25s` default): `log(1 + (N - df + 0.5) / (df + 0.5))`
- **Reciprocal rank fusion:** `sum over lists of 1 / (k + rank)`, rank starting at 1, usual `k = 60`
- **Precision at k:** `(relevant in top k) / k`
- **Recall at k:** `(relevant in top k) / (relevant in the collection)`

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
