# Embeddings & Vector Databases: The Foundation of Modern AI Search

Study notes on embeddings and vector databases. The store examples follow the Qdrant documentation: https://qdrant.tech/documentation/. Take embedding model ids from the provider's current list. Number lists in the examples are illustrations, not real `encode()` outputs.

How do AI applications understand meaning, find relevant information, and retrieve the right context? With embeddings and vector databases.

Embeddings turn text, images, and other data into numeric vectors that capture meaning. A vector database stores, indexes, and retrieves those vectors. Together they power semantic search, recommendations, and Retrieval-Augmented Generation (RAG).

**Path:** what an embedding is → how to choose a model → similarity, indexes, and filters → chunking, hybrid search, and reranking → Qdrant → production.

**Useful for:** AI engineers, GenAI developers, RAG engineers, and Python developers learning modern retrieval.

---

## 1. What is Embedding?

### 1.1 Definition

Embedding is a technique that converts real-world data (such as text, image, audio, etc.) into a numerical vector (a list of numbers) that captures its meaning and features.

### 1.2 Key Points

- Transforms complex data into fixed-size vectors.
- Vectors represent the semantic (meaning) of the data.
- Similar data have vectors that are close in the vector space.
- Used in NLP, computer vision, recommendation, and search.

### 1.3 How Does It Work?

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    input["Input data<br/>for example, text"] --> model["Embedding model<br/>BGE, E5, or OpenAI"]
    model --> vector["Vector, the embedding<br/>0.12, 0.85, ..., 0.31"]
```

### 1.4 Example

- Text: "Machine Learning"
- Embedding (vector): [0.23, 0.91, 0.56, ..., 0.27]
- Text: "Deep Learning"
- Embedding (vector): [0.25, 0.89, 0.53, ..., 0.30]

Vectors are similar because the meanings are related.

### 1.5 Types of Embeddings

| Type | Description | Examples |
| --- | --- | --- |
| Text Embedding | Convert text into vectors. | Current: an id from the provider's embeddings list, or BGE, E5, Jina. Classic: Word2Vec, Sentence-BERT. |
| Image Embedding | Convert images into vectors. | CLIP, SigLIP, DINOv2. ResNet is an older feature extractor. |
| Audio Embedding | Convert audio into vectors. | CLAP, wav2vec 2. Whisper transcribes speech. It is not the embedding you store for search. |
| Multimodal Embedding | Put several data types in one vector space (text + image, and so on). | CLIP, SigLIP. A generative model such as LLaVA answers in text. It does not fill that shared space. |

---

## 2. How Does Embedding Work?

### 2.1 Overview

Embedding works by converting input data (text, image, audio, etc.) into a dense numerical vector that captures its meaning, context and important features using a trained model.

### 2.2 Step by Step Process

1. **Pass the text through as written.** A transformer embedding model tokenizes for you. Lowercasing or stripping punctuation usually hurts these models. Clean only real noise, such as boilerplate and broken extraction, not the words themselves.
2. **Call a sentence-embedding model,** not a raw BERT checkpoint. BERT is an encoder. The vector you search with comes from a model trained to embed sentences: `BAAI/bge-small-en-v1.5`, `intfloat/multilingual-e5-small`, or an id from the provider's current embeddings list. CLIP and SigLIP do this for images and text together.
3. **Read the vector.** One model, one dimension, for every item in that index. Common sizes are 384, 768, 1024, 1536, and 3072. Some models can be shortened and still rank well. The collection dimension must match the vector you store.
4. **Use the vector.** Store it, compare it, or search it in a vector database. Embed documents and queries with the same model.

### 2.3 Working Diagram

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    text["Text<br/>I love AI"] --> model["Embedding model<br/>BGE or E5"]
    model --> vector["Vector, fixed dimension<br/>0.12, 0.85, ..., 0.31"]
    vector --> uses["Use cases"]
    uses --> similarity["Similarity"]
    uses --> search["Search"]
    uses --> retrieval["Retrieval"]
```

### 2.4 Example

- Input: "Python programming"
- Embedding (e.g., 768-dim vector): [0.21, 0.73, 0.56, ..., 0.09]
- Another input: "Learn Python"
- Embedding: [0.20, 0.71, 0.59, ..., 0.10]
- These two vectors are close → meaning is similar.

### 2.5 Similarity Calculation

- We often use Cosine Similarity to check how similar two embeddings are.

$$
\text{Cosine Similarity} = \frac{A \cdot B}{\|A\| \times \|B\|}
$$

A and B are two vectors. A · B is the dot product. \|A\| and \|B\| are their magnitudes.

- Full range: -1 to 1 (1 = same direction, 0 = unrelated, -1 = opposite).
- Use L2-normalized vectors for text search. On those vectors cosine sits between 0 and 1 and ranks the same way as the dot product. Qdrant cosine normalizes vectors on upload. Set the collection distance to cosine or to dot product, and stay with that choice.

---

## 3. Types of Embeddings

### 3.1 Overview

Embeddings can be of different types based on the data (text, image, audio, etc.) and the model used. Each type captures the meaning and features of data in a numerical vector form.

### 3.2 Major Types of Embeddings

| Type | Input Data | Description | Examples |
| --- | --- | --- | --- |
| Text Embedding | Text (sentence, doc) | Convert text into vectors that capture its meaning. | An id from the current embeddings list, BGE, E5 |
| Image Embedding | Image (photo, object) | Extract visual features from images. | SigLIP, CLIP, DINOv2 |
| Audio Embedding | Audio (speech, sound) | Convert audio into meaningful vectors. | CLAP, wav2vec 2 |
| Multimodal Embedding | Multiple (text + image, etc.) | Map different data types into one shared vector space. | CLIP, SigLIP |

### 3.3 Text Embeddings in Detail

- This is the usual input for RAG and semantic search.
- Current choices: an id from the provider's embeddings list, plus open models such as `BAAI/bge-m3`, `BAAI/bge-small-en-v1.5`, E5, Jina, Cohere, and Voyage. `text-embedding-ada-002` is a previous OpenAI generation.
- Sentence-BERT and `all-MiniLM-L6-v2` remain fine for a local demo. They are not the quality bar for a new retriever.
- Used for: search, recommendation, clustering, and RAG.

### 3.4 Example – Text vs Image Embedding

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    text["Text input<br/>A cat on the sofa"] --> textVec["Text embedding<br/>0.21, 0.81, 0.34, ..., 0.12"]
    image["Image input<br/>a picture of a cat"] --> imageVec["Image embedding<br/>0.27, 0.76, 0.49, ..., 0.10"]
    textVec -.->|"separate vectors, same idea"| image
```

### 3.5 Key Takeaways

- Embeddings can be created for text, image, audio, or multiple data types.
- They convert complex data into numerical vectors.
- Similar items have vectors that are close to each other in the vector space.

---

## 4. Text Embedding in NLP

### 4.1 Definition

Text embedding is the process of converting text (words, sentences, or documents) into numerical vectors that capture the meaning, context and semantic relationships between texts.

### 4.2 Key Points

- Converts text into dense numerical vectors (fixed size).
- Captures semantic meaning and context of the text.
- Similar texts have vectors that are close in the vector space.
- Used in search, recommendation, classification, and RAG systems.

### 4.3 How It Works?

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    text["Text input<br/>for example, a sentence"] --> tokens["Tokenization<br/>inside the model"]
    tokens --> model["Embedding model<br/>BGE, MiniLM, or OpenAI"]
    model --> vector["Vector representation<br/>0.23, 0.81, ..., 0.14"]
```

### 4.4 Example

- Using a small local model in Python. `all-MiniLM-L6-v2` is still a valid demo: 384 dimensions, no API key. For a retriever you will keep, use `BAAI/bge-small-en-v1.5`, `BAAI/bge-m3`, or an id from the current embeddings list, and use that same model for every document and every query.

```python
from sentence_transformers import SentenceTransformer
model = SentenceTransformer("all-MiniLM-L6-v2")
text = "Machine Learning is amazing"
embedding = model.encode(text, normalize_embeddings=True)
print(embedding.shape)  # (384,)
print(embedding[:5])    # first 5 values
```

`normalize_embeddings=True` makes the vector length 1, which is what cosine search expects. The sample numbers in the older notes are not a real run of this call. A single string returns shape `(384,)`. A list of strings returns shape `(n, 384)`.

### 4.5 Use Cases

- Semantic Search: Find similar documents or answers.
- Text Classification: e.g., spam detection, sentiment analysis.
- Recommendation: Suggest relevant articles, products, or videos.
- RAG (Retrieval Augmented Generation): Retrieve relevant context for LLMs (e.g., ChatGPT, Llama).

---

## 5. Image & Multimodal Embedding

### 5.1 Definition

Image embedding converts an image into a numerical vector that captures its visual features. Multimodal embedding represents multiple data types (e.g., text, image, audio) in a shared vector space.

### 5.2 Key Points

- Image embeddings capture visual patterns like shape, color, and objects.
- Multimodal embeddings combine information from multiple modalities.
- They help in tasks like image search, captioning, and cross-modal retrieval.
- Popular embedding models: CLIP and SigLIP. BLIP and LLaVA generate text about images. They are the wrong tool when the goal is a vector you can cosine-search.

### 5.3 How It Works?

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    image["Input image"] --> features["Feature extractor<br/>CNN or ViT"]
    features --> vector["Image embedding<br/>0.12, 0.76, ..."]
    vector --> uses["Use cases"]
    uses --> search["Image search"]
    uses --> similarity["Similarity"]
    uses --> multi["Multimodal tasks"]
```

### 5.4 Example

- Using CLIP (Text + Image) to find a matching image.

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    text["Text<br/>A dog on the beach"] --> clip["CLIP<br/>multimodal model"]
    clip --> match["Top matching image"]
```

- Text embedding: [0.21, 0.67, ..., 0.14]
- Image embedding: [0.20, 0.69, ..., 0.15] → High similarity (e.g., 0.91)

### 5.5 Common Multimodal Models

| Model | Role | Key Use Case |
| --- | --- | --- |
| CLIP | Shared text and image embedding | Image-text matching, zero-shot classification |
| SigLIP | Shared text and image embedding | Same tasks. The stronger current default in this family. |
| BLIP / BLIP-2 | Captioning and visual question answering | Generates text. Do not store its decoder output as the search vector. |
| LLaVA | Conversational vision-language model | Answers in text. It does not put the image and the question in one index. |

---

## 6. What is a Vector Database?

### 6.1 Definition

A vector database is a specialized database designed to store, index, and search high-dimensional numerical vectors (embeddings) efficiently using similarity search (e.g., cosine similarity, dot product).

### 6.2 Key Points

- Stores vector embeddings instead of traditional text/relational data.
- Enables fast similarity search (nearest neighbor search).
- Optimized for high-dimensional data (384, 768, 1024, 1536, 3072, or a shortened Matryoshka size).
- Widely used in RAG, semantic search, recommendation, and AI apps.

### 6.3 How It Works?

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    data["Data<br/>text, image, or audio"] --> model["Embedding model<br/>BGE, CLIP, or OpenAI"]
    model --> vector["Vector, the embedding<br/>0.12, 0.76, ..."]
    vector --> db["Vector database<br/>store and search"]
```

### 6.4 Example

- Store document embeddings in a vector database and search for similar documents.
- Example: search "healthy diet plan" → find related articles even if the exact words are different (e.g., "nutrition plan", "balanced diet").

### 6.5 Popular Vector Databases

| Database | Type | Key Features | Use Cases |
| --- | --- | --- | --- |
| pgvector | Postgres extension | Vectors beside the rows you already store | App data that already lives in Postgres |
| Qdrant | Open source, also Qdrant Cloud | Filterable HNSW (Hierarchical Navigable Small World), quantization, payload filters | RAG and real-time filtered search |
| Weaviate | Open source, also cloud | Vector plus keyword (hybrid) search | AI apps that want hybrid retrieval in one service |
| Milvus | Open source | Large scale, several index types | Enterprise search |
| Pinecone | Managed, serverless | Hosted index, no cluster to run | Teams that do not want to operate the database |
| Chroma | Open source | Simple local API | Prototypes and small apps |
| LanceDB | Open source, embedded | Local files and object storage | Lightweight apps and multimodal data |
| FAISS | Library (Meta), not a database | In-process similarity search | Research and services that run the index inside the app |

### 6.6 Key Takeaways

- Vector database stores embeddings and enables fast similarity search.
- It is a core component for modern AI applications like RAG and semantic search.
- Popular options include pgvector, Qdrant, Weaviate, Milvus, Pinecone, Chroma, LanceDB, and FAISS. FAISS is a library. The others are databases or a Postgres extension.

---

## 7. Similarity Search in Vector Database

### 7.1 Definition

Similarity search is the process of finding the most similar vectors (embeddings) to a given query vector in a vector database, usually based on a similarity metric like cosine similarity, dot product or Euclidean distance.

### 7.2 Key Points

- Used to find semantically related data (e.g., similar text or images).
- Works on numerical vectors (embeddings), not raw text or images.
- Common metrics: Cosine Similarity, Dot Product, Euclidean Distance.
- Vector databases are optimized for fast and scalable similarity search.

### 7.3 Similarity Metrics

| Metric | Formula | Meaning |
| --- | --- | --- |
| Cosine Similarity | $\cos(\theta) = \dfrac{A \cdot B}{\|A\| \times \|B\|}$ | Measures the angle between two vectors (range: -1 to 1). |
| Dot Product | $A \cdot B = \sum_{i=1}^{n} A_i \times B_i$ | Higher value = more similar (depends on vector magnitude). |
| Euclidean Distance | $d(A, B) = \sqrt{\sum_{i=1}^{n} (A_i - B_i)^2}$ | Measures straight-line distance (lower value = more similar). |

### 7.4 How It Works?

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    query["Query<br/>text or image"] --> embed["Convert to an embedding<br/>the query vector"]
    embed --> search["Similarity search<br/>inside the vector database"]
    search --> topk["Top-k similar results<br/>the most relevant"]
```

### 7.5 Example

- Query: "healthy breakfast ideas"
- Vector DB returns top similar documents:
  - "High protein breakfast recipes"
  - "Quick and healthy breakfast options"
  - "Nutritious breakfast for weight loss"

### 7.6 Use Cases

- Semantic search (e.g., search in documents, FAQs, knowledge base).
- Recommendation (e.g., similar products, movies, or articles).
- RAG systems (retrieve relevant context for LLMs like ChatGPT).

---

## 8. Indexing in Vector Database

### 8.1 Definition

Indexing is the process of organizing and structuring embeddings in a vector database so that similarity search can be performed quickly and efficiently, even on large datasets.

### 8.2 Key Points

- Indexing speeds up the nearest neighbor search (similarity search).
- It reduces search time from O(N) to near real-time.
- Different indexing algorithms exist (e.g., HNSW (Hierarchical Navigable Small World), IVF, PQ).
- It balances search speed, memory usage, and accuracy.

### 8.3 Popular Indexing Methods

| Indexing Method | Idea | Pros | Cons |
| --- | --- | --- | --- |
| HNSW (Hierarchical Navigable Small World) | Graph-based index (Hierarchical Navigable Small World) | High accuracy, very fast search | Higher memory usage |
| IVF | Divide vectors into multiple clusters (buckets) | Scalable, works well for large data | Slightly lower accuracy |
| PQ | Compress vectors into smaller codes (quantization) | Low memory, faster search | Some loss in accuracy |
| IVF-PQ | Combination of IVF + PQ | Scalable and memory efficient | More complex to tune |

Production systems usually keep HNSW (Hierarchical Navigable Small World) and then compress the vectors. Scalar quantization stores int8 instead of float32. Product quantization and binary quantization shrink the index further. Qdrant, Weaviate, and Milvus all do this. Recall drops a little. A second pass that rescores the top candidates with the full vector brings most of it back.

Query-time HNSW (Hierarchical Navigable Small World) effort is `hnsw_ef` in Qdrant and `ef_search` in FAISS. Higher values visit more of the graph: better recall, slower search. `M` is how many links each node keeps. Build-time effort in Qdrant is `ef_construct`.

### 8.4 How It Works?

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    vectors["Embeddings, the stored vectors<br/>0.21, 0.67, ..."] --> index["Build the index<br/>HNSW (Hierarchical Navigable Small World), IVF, or PQ"]
    index --> search["Search with the query vector<br/>0.20, 0.65, ..."]
    search --> topk["Top-k similar results<br/>k = 5"]
```

### 8.5 Example

- Store 1 million document embeddings in a vector DB.
- Without index: search time ≈ O(N) → slow (e.g., few seconds).
- With HNSW (Hierarchical Navigable Small World) index: search time ≈ milliseconds with high accuracy.

### 8.6 Key Takeaways

- Indexing is essential for fast and scalable similarity search.
- Common methods: HNSW (Hierarchical Navigable Small World), IVF, PQ, and IVF-PQ, plus quantization on top of HNSW (Hierarchical Navigable Small World).
- Choose the index based on data size, speed, memory, and accuracy needs. Tune `M` and `hnsw_ef` (Qdrant) or `ef_search` (FAISS) on your own queries.

---

## 9. Vector Database Architecture

### 9.1 Overview

A vector database is a specialized database to store, index and search high-dimensional embeddings (vectors) efficiently. It is designed for real-time, large-scale AI applications like RAG, semantic search, recommendation systems and multimodal search.

### 9.2 Key Components

- Data Ingestion: Collects and preprocesses data (text, image, audio, PDF, etc.).
- Embedding Model: Converts input data into numerical vectors (e.g., BGE, CLIP, OpenAI).
- Vector Storage: Stores vectors along with metadata (id, text, tags, source, etc.).
- Indexing Engine: Builds a searchable index (e.g., HNSW (Hierarchical Navigable Small World), IVF, PQ) for fast search.
- Query Engine: Converts user query to a vector and finds top-k similar results.

### 9.3 Architecture Diagram

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    source["Data source<br/>text, image, audio, or PDF"] --> model["Embedding model<br/>BGE, CLIP, or OpenAI"]
    model --> db
    subgraph db["Vector database"]
        direction TB
        storage["Vector storage"]
        indexing["Indexing<br/>HNSW (Hierarchical Navigable Small World), IVF, or PQ"]
        metadata["Metadata<br/>id, tags, and more"]
    end
    db --> search
    subgraph search["Query and search"]
        direction TB
        qvec["Query vector"]
        sim["Similarity search"]
        topk["Top-k results"]
    end
```

### 9.4 Indexing Methods (in Detail)

| Method | Idea | Advantages | Disadvantages |
| --- | --- | --- | --- |
| HNSW (Hierarchical Navigable Small World) | Graph-based index (Hierarchical Navigable Small World) | Very fast search, high accuracy. | Higher memory usage |
| IVF | Divide vectors into multiple clusters (buckets) | Scalable, works well for large data | Slightly lower accuracy |
| PQ | Compress vectors into smaller codes (quantization) | Low memory, faster search | Some loss in accuracy |
| IVF-PQ | Combination of IVF + PQ | Scalable and memory efficient | More complex to tune |

### 9.5 Similarity Search Algorithms

| Algorithm | Formula / Idea | Use Case |
| --- | --- | --- |
| Cosine Similarity | $\cos(\theta) = \dfrac{A \cdot B}{\|A\| \times \|B\|}$ | Most common for text & embedding search (range: -1 to 1). |
| Dot Product | $A \cdot B = \sum_{i=1}^{n} A_i \times B_i$ | Simple and fast, used in many vector DBs. |
| Euclidean Distance | $d(A, B) = \sqrt{\sum_{i=1}^{n} (A_i - B_i)^2}$ | Measures straight-line distance (lower value = more similar). |

### 9.6 Key Takeaways

- Vector database combines vector storage, indexing and similarity search.
- Common indexing methods: HNSW (Hierarchical Navigable Small World), IVF, PQ, and IVF-PQ.
- Similarity is typically measured using cosine similarity, dot product or Euclidean distance. On normalized text embeddings, cosine and dot product produce the same ranking.

---

## 10. Choosing an Embedding Model

### 10.1 Match the model to the job

| Need | A solid current choice | Dimension |
| --- | --- | --- |
| Local demo, no API key | `sentence-transformers/all-MiniLM-L6-v2` | 384 |
| Strong small English retriever | `BAAI/bge-small-en-v1.5` | 384 |
| Multilingual, or dense plus sparse in one model | `BAAI/bge-m3` | 1024 dense, plus sparse weights |
| Hosted API | An id from the provider's current embeddings list | The dimension that model documents |
| Text and images in one index | SigLIP or CLIP | Model-specific. Text and image vectors must share it. |

Other current hosted families are Cohere, Voyage, and Jina. Pick one family and keep it. Mixing vectors from two models in one collection makes nearest-neighbor scores meaningless.

### 10.2 Rules that decide quality

- Embed passages and queries with the same model, the same dimension, and the same normalization.
- For short-query retrieval, BGE English v1.5 recommends a prefix on the query only: `Represent this sentence for searching relevant passages: `. Passages stay plain text. E5 uses `query: ` and `passage: ` for retrieval. `bge-m3` does not use a query prefix. Cohere and Voyage set an input type (`search_query` versus `search_document`, or `query` versus `document`) instead of a prefix you type. Skipping a prefix or input type the model was trained with lowers retrieval quality.
- Check the model's maximum tokens. Text past that limit is truncated, so long documents have to be chunked first.
- Take the id from the current embeddings list. `text-embedding-ada-002` is a previous generation.
- Judge the model on your own questions: recall at k, and whether the right chunk is in the top 5. A leaderboard score is only a starting hint.

### 10.3 Approximate nearest neighbor

Exact search compares the query with every vector. That is correct and too slow once the collection is large. ANN (approximate nearest neighbor)(HNSW (Hierarchical Navigable Small World), IVF, and their quantized forms) checks a small part of the index and returns almost the same neighbors. You trade a little recall for a large drop in latency. Section 8 is the index catalog. Section 11 is how the distance itself is scored.

---

## 11. Similarity Search in Vector Database

### 11.1 Overview

Similarity search is the process of finding the most similar vectors to a query vector in a vector database using a similarity (or distance) metric. It is the core operation that enables applications like semantic search, recommendation, and RAG.

### 11.2 Similarity vs Distance

| Term | Meaning | Example |
| --- | --- | --- |
| Similarity | Higher value means vectors are more similar. | Cosine Similarity: 0.92 (highly similar) |
| Distance | Lower value means vectors are more similar. | Euclidean Distance: 0.20 (close vectors) |

### 11.3 Common Similarity / Distance Metrics

| Metric | Formula | Range | Use Case |
| --- | --- | --- | --- |
| Cosine Similarity | $\cos(\theta) = \dfrac{A \cdot B}{\|A\| \times \|B\|}$ | -1 to 1 | Most common for text embeddings. |
| Dot Product | $A \cdot B = \sum_{i=1}^{n} A_i \times B_i$ | (−∞ to +∞) | Simple and fast, used in many vector DBs. |
| Euclidean Distance | $d(A, B) = \sqrt{\sum_{i=1}^{n} (A_i - B_i)^2}$ | 0 to ∞ | Measures straight-line distance. |
| Manhattan Distance | $d(A, B) = \sum_{i=1}^{n} \lvert A_i - B_i \rvert$ | 0 to ∞ | Robust and easy to compute. |

### 11.4 Similarity Search Flow

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    query["Query<br/>text, image, or audio"] --> embed["Convert to an embedding<br/>0.21, 0.67, ..."]
    embed --> search["Search in the vector database<br/>metric such as cosine"]
    search --> topk["Top-k most similar results<br/>returned with scores"]
```

### 11.5 Types of Similarity Search

- k-NN Search: Find top-k most similar vectors (exact or approximate).
- Exact Search: Compares with all vectors (high accuracy, slower).
- Approximate Search (ANN - approximate nearest neighbor): Uses indexing (e.g., HNSW (Hierarchical Navigable Small World), IVF) for faster search with slight loss in accuracy.

### 11.6 Applications

| | |
| --- | --- |
| Semantic Search (search by meaning). | Image/Video Search (find similar media). |
| Recommendation Systems (similar items). | Duplicate Detection (find similar content). |
| RAG (retrieve relevant documents for LLMs). | Clustering (group similar data). |

### 11.7 Key Takeaways

- Similarity search finds the nearest vectors using similarity or distance metrics.
- Cosine similarity is the most widely used metric for embeddings.
- Approximate search (ANN - approximate nearest neighbor) makes it scalable for large datasets.
- It powers many real-world AI applications like RAG, search and recommendations.

---

## 12. Metadata in Vector Database

### 12.1 Overview

Metadata is additional information (data about data) stored along with vectors in a vector database. It provides context, helps in filtering, organizing, and retrieving the most relevant results during similarity search.

### 12.2 What is Metadata?

- Descriptive attributes associated with each vector (e.g., title, category, author).
- Stored along with the embedding in the vector database.
- Used for filtering, access control, and more accurate search results.

### 12.3 Example

| ID | Vector (Embedding) | Metadata (Context) |
| --- | --- | --- |
| 1 | [0.12, 0.67, 0.34, ...] | `{"title": "Healthy Diet", "category": "Health", "lang": "EN"}` |
| 2 | [0.92, 0.15, 0.41, ...] | `{"title": "Yoga Benefits", "category": "Fitness", "lang": "EN"}` |
| 3 | [0.78, 0.31, 0.20, ...] | `{"title": "Weight Loss Tips", "category": "Health", "lang": "EN"}` |

### 12.4 How Metadata Helps?

- ✓ Filtering: Search only within a category (e.g., category = "Health").
- ✓ Context: Adds meaningful information to the vector (e.g., title, source, date).
- ✓ Better Results: Combination of similarity + metadata filter gives more relevant results.
- ✓ Organization: Helps in managing and grouping data (e.g., by user, tag, type, date).

### 12.5 Common Metadata Fields

| Field | Description | Example |
| --- | --- | --- |
| id | Unique identifier of the document | 101 |
| title | Title or name of the document | "Diet Plan for Weight Loss" |
| category | Type or group of content | "Health", "Fitness", "Tech" |
| source | Origin of the document (URL, file, etc.) | "blog.com/diet" |
| created_at | Date and time of storage | "2024-11-02" |
| tags | Keywords for filtering | ["diet", "weight loss", "health"] |

### 12.6 Search with Metadata (Example Flow)

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    query["Query<br/>weight loss"] --> embed["Convert to an embedding<br/>0.89, 0.21, ..."]
    embed --> search["Search with a metadata filter<br/>category = Health"]
    search --> results["Relevant results<br/>vectors plus metadata"]
```

### 12.7 Key Takeaways

- Metadata adds context and improves search quality.
- Helps in filtering, organizing, and managing vectors.
- Common fields include title, category, source, tags, and date.
- Combining similarity search with metadata filtering gives more accurate and relevant results.

---

## 13. Filtering and Querying Vectors

### 13.1 Overview

Filtering and querying allow us to search for similar vectors with additional conditions (filters) based on metadata. This helps to get more accurate, relevant and domain-specific results from a vector database.

### 13.2 Types of Queries

- Similarity Query: Find top-k most similar vectors to a query vector.
- Filtered Query: Similarity search with metadata conditions (e.g., category = "Health").
- Hybrid Query: Combination of vector similarity and keyword/text search.

### 13.3 Query with Filters – Qdrant

Create a payload index on every field you filter before the collection is large. Then pass the filter into the same query that runs HNSW (Hierarchical Navigable Small World). That is filterable search: the index walks only points that match, and you still get `k` hits when enough points match. Filtering after the search can return fewer than `k`, because some of the nearest neighbors get thrown away.

```python
from qdrant_client import QdrantClient, models

client = QdrantClient(url="http://localhost:6333")
client.create_payload_index(
    collection_name="docs",
    field_name="category",
    field_schema=models.PayloadSchemaType.KEYWORD,
)

hits = client.query_points(
    collection_name="docs",
    query=query_vector,  # encoded with the same model as the stored passages
    query_filter=models.Filter(
        must=[
            models.FieldCondition(
                key="category",
                match=models.MatchValue(value="Health"),
            ),
            models.FieldCondition(
                key="lang",
                match=models.MatchValue(value="EN"),
            ),
        ]
    ),
    limit=5,
).points
```

| Call | Meaning |
| --- | --- |
| `query_points(..., limit=5)` | Top 5 by similarity only. |
| `must` one `FieldCondition` on `category` | Top 5 whose category is `"Health"`. |
| `must` on `category` and `lang` | Top 5 whose category is `"Health"` and language is `"EN"`. |

### 13.4 Query Processing Flow

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    query["Input query<br/>text, image, or audio"] --> embed["Convert to an embedding"]
    embed --> filter["Apply the filter inside the index<br/>category, date, language"]
    filter --> search["Similarity search<br/>for example, cosine"]
    search --> topk["Top-k relevant results"]
```

### 13.5 Example Use Cases

| Use Case | Query Example | Filter (Metadata) |
| --- | --- | --- |
| Health Articles | "weight loss tips" | category = "Health" |
| Fitness Videos | "home workout" | category = "Fitness", type = "Video" |
| Product Search | "wireless earbuds" | category = "Electronics", price < 5000 |
| Multilingual Search | "yoga benefits" | lang = "EN" |

### 13.6 Best Practices

- ✓ Create a payload index on fields you filter (`category`, `lang`, dates) before the collection is large.
- ✓ Run the filter inside the vector search so the result count can still reach k.
- ✓ Use top-k results (e.g., k = 5 or 10) for better and faster responses.
- ✓ For large datasets, combine dense search with keyword or hybrid search, then rerank. Section 15 covers that path.
- ✓ Keep metadata consistent and well-structured for efficient querying.

### 13.7 Key Takeaways

- Querying finds the most similar vectors for a given input.
- Filtering uses metadata during the search. Index the field first. A filter applied only after top-k can return fewer hits than you asked for.
- Hybrid queries combine vector similarity and keyword search. A reranker then reorders those candidates.
- This makes vector databases powerful for real-world AI applications like RAG, recommendation and semantic search.

---

## 14. Vector Database Use Cases

### 14.1 Overview

Vector databases are used in a wide range of real-world applications where understanding the meaning (semantic similarity) of data is important. They are especially useful for large-scale, unstructured and multimodal data.

### 14.2 Major Use Cases

| Use Case | Description | Example |
| --- | --- | --- |
| Semantic Search | Finds relevant results based on meaning instead of exact keywords. | Search "healthy diet plan" → gets diet, nutrition articles. |
| Recommendation System | Suggests similar items based on user interest and content similarity. | Recommend similar movies, products or courses. |
| RAG (Retrieval Augmented Generation) | Retrieves relevant documents and provides them to an LLM for better answers. | Chatbot with company document knowledge. |
| Image/Video Search | Searches for similar images or videos using visual embeddings. | Find similar product images or video scenes. |
| Duplicate Detection | Identifies similar or near-duplicate content. | Detect duplicate articles, images or user content. |
| Clustering & Analysis | Groups similar data points automatically using vector similarity. | Group customer reviews by topic (e.g., price, quality). |

### 14.3 How products actually choose a database

Public posts often assign ChatGPT to Pinecone, Notion to Weaviate, or Amazon to Milvus. Those lines are not a current architecture. Use this instead:

- FAISS and Annoy are libraries that run inside an application. Spotify published Annoy. FAISS comes from Meta's research group. Neither one is a hosted database.
- ChatGPT retrieval and Amazon product search are proprietary. A 2023 blog post is not their design.
- When the vectors belong on rows you already store, pgvector (or the vector index in that same database) is the usual fit.
- Pinecone, Qdrant Cloud, and Weaviate Cloud are what teams pick when they do not want to operate the index.
- A document or clinical search system can run on Qdrant, Weaviate, Milvus, or pgvector. Filters, operations, and where the data already lives decide it.

### 14.4 Example – RAG Use Case

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    docs["Documents"] --> chunks["Chunks"]
    chunks --> embeddings["Embeddings"]
    embeddings --> db["Vector database"]
    db -->|"index is ready"| query["User query<br/>Company leave policy"]
    query --> qemb["Embed the query<br/>with the same model"]
    qemb --> search["Search that database<br/>dense, or dense plus keyword"]
    search --> rerank["Optional rerank"]
    rerank --> retrieved["Retrieved chunks<br/>leave policy, HR guidelines"]
    retrieved --> llm["LLM answers<br/>from that context"]
    llm --> answer["Final answer<br/>15 days of annual leave"]
```

### 14.5 Benefits in Real Applications

- Understand meaning and context of data.
- Work well with text, images, audio and video.
- Scale to millions or billions of vectors.
- Improve accuracy of search, recommendation and AI assistants.

### 14.6 Key Takeaways

- Vector databases are used in search, recommendation, RAG, and multimodal applications.
- They solve real-world problems where semantic understanding is important.
- Popularly adopted in AI products, e-commerce, media and healthcare.
- They enable building smarter, context-aware applications.

---

## 15. Chunking, Hybrid Search, and Reranking

A vector search that returns "something similar" is not yet RAG. The retrieval path that holds up in production has three extra steps.

### 15.1 Chunk the documents

Embedding models truncate text past their token limit. Split documents before you embed them.

- Fixed or recursive character chunks are the simple start. About 400 to 800 tokens, with some overlap, is a workable default. Measure it on your questions.
- Keep metadata on every chunk: document id, title, source, and position. The filter in section 13 uses those fields.
- Store the chunk text in the payload. The vector alone cannot be shown to the model.

### 15.2 Hybrid search

Dense search finds meaning and misses exact codes, names, and error strings. Keyword search (BM25) does the opposite. Hybrid runs both and fuses the lists. Reciprocal rank fusion is the usual merge. Weaviate, Qdrant (dense plus sparse in one query), Milvus, and Postgres (`pgvector` plus full text) can all do this. `BAAI/bge-m3` can emit the dense vector and the sparse weights from one model.

### 15.3 Rerank

Take the top 20 to 50 candidates from hybrid search and pass the query plus each chunk text through a cross-encoder reranker (BGE reranker, Cohere Rerank, or a similar model). The reranker reads the pair. It is slower than cosine and much more accurate on the short list. Send the top 3 to 8 reranked chunks to the LLM, not the raw top 50.

### 15.4 Order of the call

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    query["Query"] --> embed["Embed<br/>same model as the chunks<br/>plus the query prefix when the model requires one"]
    embed --> hybrid["Hybrid retrieve<br/>dense plus keyword<br/>metadata filter applied in the index"]
    hybrid --> rerank["Rerank"]
    rerank --> llm["LLM<br/>answer only from the retrieved chunks"]
```

If the right chunk is missing before the reranker, the reranker cannot invent it. Fix chunking and the first-stage recall first.

---

## 16. Qdrant Architecture

### 16.1 Overview

Qdrant is an open-source, high-performance vector database used to store, search and manage vector embeddings along with associated metadata. It is designed for scalable, real-time and production-ready AI applications such as RAG, semantic search and recommendation.

### 16.2 Core Components

| Component | Description |
| --- | --- |
| Collection | A logical group of vectors with same configuration (e.g., dimension, distance metric). |
| Vector Storage | Stores vector embeddings (e.g., [0.21, 0.67, ...]) efficiently. |
| Metadata | Additional information stored with vectors (e.g., title, category). |
| Index | Builds a searchable structure (e.g., HNSW (Hierarchical Navigable Small World)) for fast similarity search. |
| API / Service | REST/gRPC interface to perform CRUD, search and management. |
| Storage Layer | Persists vectors, metadata and index data on disk. |

### 16.3 Collections in Qdrant

- A collection is similar to a table in a database.
- It defines the vector size (dimension) and distance metric (Cosine, Dot, Euclid, or Manhattan).
- All vectors in a collection must have the same dimension.

### 16.4 Qdrant Architecture Diagram

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    client["Client<br/>app, LLM, or API"] --> api["REST / gRPC API"]
    api --> server
    subgraph server["Qdrant server"]
        direction TB
        cm["Collection manager"]
        vs["Vector storage"]
        ix["Index<br/>HNSW (Hierarchical Navigable Small World)"]
        ms["Metadata store"]
        cm --- vs
        vs --- ix
        ix --- ms
    end
    server --> disk["Storage layer<br/>disk, persistent storage"]
```

### 16.5 Search Workflow

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    query["Query<br/>text or image"] --> embed["Convert to an embedding<br/>0.21, 0.67, ..."]
    embed --> search["Search in Qdrant<br/>HNSW (Hierarchical Navigable Small World) index"]
    search --> topk["Top-k results<br/>vectors plus metadata"]
```

### 16.6 Key Features

- ✓ High-speed vector search using HNSW (Hierarchical Navigable Small World) index.
- ✓ Supports metadata filtering (e.g., category, date, tags).
- ✓ Scalable and production-ready (single or distributed setup).
- ✓ Simple APIs (REST / gRPC) for integration.
- ✓ Widely used in RAG, semantic search and AI applications.

### 16.7 Key Takeaways

- Qdrant stores vectors and metadata in collections.
- Uses HNSW (Hierarchical Navigable Small World) for fast and scalable similarity search.
- Provides easy APIs, filtering and production-grade performance.
- A popular choice for building RAG and real-world AI systems.

---

## 17. Practical Qdrant Project

### 17.1 Objective

Build a small document search you can grow into RAG: chunk text, embed it, store it in Qdrant, filter it, and return the top chunks. Answer generation stays a separate call that receives those chunks.

### 17.2 Tech Stack

- Python, with FastAPI or Streamlit when you want an interface.
- `sentence-transformers` and `BAAI/bge-small-en-v1.5` (384 dimensions).
- Qdrant, local Docker or Qdrant Cloud.
- An LLM only after retrieval works. The retriever is the part that decides whether the answer can be right.

### 17.3 Project Workflow

1. Load documents (PDF, text, or CSV) and split them into chunks with source metadata.
2. Embed passages with `BAAI/bge-small-en-v1.5` and no query prefix. Normalize the vectors.
3. Create the collection with `VectorParams(size=384, distance=COSINE)`. Create payload indexes for fields you will filter.
4. Upsert points. The payload holds the chunk text and the metadata.
5. Embed the question with the BGE query prefix, then `query_points`.
6. Optional: rerank those chunks, then ask an LLM to answer from them.

### 17.4 Example Code (Python)

Call `query_points` and `create_collection`. The older names are `search` and `recreate_collection`.

```python
from qdrant_client import QdrantClient, models
from sentence_transformers import SentenceTransformer

client = QdrantClient(url="http://localhost:6333")
model = SentenceTransformer("BAAI/bge-small-en-v1.5")
COLLECTION = "docs"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

if client.collection_exists(COLLECTION):
    client.delete_collection(COLLECTION)
client.create_collection(
    collection_name=COLLECTION,
    vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE),
)
client.create_payload_index(
    collection_name=COLLECTION,
    field_name="category",
    field_schema=models.PayloadSchemaType.KEYWORD,
)

passage = "Qdrant is a vector database."
vector = model.encode(passage, normalize_embeddings=True).tolist()
client.upsert(
    collection_name=COLLECTION,
    points=[
        models.PointStruct(
            id=1,
            vector=vector,
            payload={"title": "Qdrant Intro", "source": "note.txt", "text": passage, "category": "database"},
        )
    ],
)

query = QUERY_PREFIX + "What is Qdrant?"
query_vec = model.encode(query, normalize_embeddings=True).tolist()
results = client.query_points(
    collection_name=COLLECTION,
    query=query_vec,
    query_filter=models.Filter(
        must=[
            models.FieldCondition(key="category", match=models.MatchValue(value="database"))
        ]
    ),
    limit=3,
)
for hit in results.points:
    print(hit.score, hit.payload["text"])
```

`delete_collection` in this sample is for a fresh demo. Do not point it at a collection you need to keep. Passages do not get the query prefix. Questions do.

### 17.5 Key Takeaways

- ✓ The flow is: chunk → embed → store → filter inside the search → read the payload text.
- ✓ `query_points` is the search call. `create_collection` plus `VectorParams` replaces `recreate_collection`.
- ✓ BGE v1.5 needs the query prefix and normalized vectors. The collection size must be 384 for this model.
- ✓ Add a UI or an LLM only after the right chunk shows up in `results.points`.

---

## 18. Performance, Scaling and Deployment

### 18.1 Overview

To use Embeddings and Vector DB in real applications, we must ensure good performance, scalability and a reliable deployment setup.

### 18.2 Performance Optimization

| Area | Optimization Techniques |
| --- | --- |
| Indexing | HNSW (Hierarchical Navigable Small World) with `M` and query-time `hnsw_ef`. Quantize (int8 or binary) when memory is the limit, then rescore the top hits. |
| Embedding Model | A smaller current model (for example `bge-small-en-v1.5`) when latency and cost matter more than the last point of recall. |
| Batch Processing | Embed documents in batches. Encode queries one at a time on the request path. |
| Caching | Cache repeated query vectors and repeated search results. |
| Vector Size | Use the model's native size, or a documented Matryoshka size. Do not invent a dimension. |

### 18.3 Scaling Strategies

- Vertical Scaling: Increase resources (CPU, RAM, Disk) of a single node.
- Horizontal Scaling: Add more nodes and distribute data (sharding).
- Replication: Keep copies of data for high availability and fault tolerance.
- Load Balancing: Distribute search and write requests across multiple instances.

### 18.4 Deployment Options

| Deployment | Description |
| --- | --- |
| Local Setup | Run Qdrant on your local machine (Docker or binary). |
| Docker | Easiest way to run Qdrant with a single command. |
| Kubernetes (K8s) | For production, scalable and highly available setup. |
| Cloud / Managed | Use managed Qdrant (e.g., Qdrant Cloud) for zero maintenance. |

### 18.5 Example – Docker Deployment

```bash
# 6333 is the REST API. 6334 is gRPC.
docker run -d --name qdrant \
  -p 6333:6333 \
  -p 6334:6334 \
  -v qdrant_storage:/qdrant/storage \
  qdrant/qdrant
```

### 18.6 Production Best Practices

- ✓ Use HNSW (Hierarchical Navigable Small World) and tune `M` and `hnsw_ef`. Add quantization when the index no longer fits in memory.
- ✓ Monitor latency, throughput and resource usage.
- ✓ Enable backups and data persistence.
- ✓ Use authentication and access control for security.
- ✓ Plan for scaling (replication, sharding) as data grows.

### 18.7 Key Takeaways

- Performance depends on indexing, model choice and proper configuration.
- Scaling ensures high availability and handles large data and traffic.
- Qdrant can be deployed locally, with Docker, Kubernetes or as a managed cloud service.
- Following best practices makes the system reliable and production-ready.

---

## 19. Security, Monitoring and Best Practices

### 19.1 Overview

To run a vector database like Qdrant in production, we must ensure security, proper monitoring and follow best practices for reliability, performance and cost efficiency.

### 19.2 Security Considerations

| Aspect | Details |
| --- | --- |
| Authentication | Use API key or token to protect Qdrant endpoints. |
| Authorization | Control access to collections and operations (create, read, delete). |
| Data in Transit | Use HTTPS (TLS/SSL) to encrypt network communication. |
| Data at Rest | Encrypt storage (disk encryption or cloud managed options). |
| Network Access | Restrict access using firewall, VPC or private network. |

### 19.3 Monitoring and Observability

- Monitor key metrics: latency, throughput, CPU, memory and disk usage.
- Use health endpoints (`/healthz`, `/readyz`) for service availability.
- Collect logs and alerts (e.g., with Prometheus + Grafana).
- Track collection size, indexing time and query performance.

### 19.4 Best Practices

| Best Practice | Description |
| --- | --- |
| Choose Right Index | HNSW (Hierarchical Navigable Small World) is the default. Tune `M` and `hnsw_ef`. Quantize when memory is tight. |
| Optimize Vector Size | Keep the model dimension (`384`, `1024`, `1536`, `3072`) or a size the model documents for truncation. |
| Use Metadata Wisely | Payload-index the fields you filter (category, date, source) before the data is large. |
| Batch Ingestion | Insert vectors in batches for higher throughput. |
| Backup & Recovery | Enable backups or snapshots for data safety. |
| Use containers | Deploy with Docker/Kubernetes for scalability and HA. |

### 19.5 Production Architecture (Example)

```mermaid
%%{init: {"flowchart": {"htmlLabels": true, "nodeSpacing": 12, "rankSpacing": 18, "padding": 6}}}%%
flowchart TD
    client["Client<br/>app or LLM"] --> api["API layer<br/>FastAPI or another backend"]
    api --> cluster
    subgraph cluster["Qdrant cluster"]
        direction TB
        n1["Node 1<br/>primary"]
        n2["Node 2<br/>replica"]
        n3["Node 3<br/>replica"]
        n1 --- n2
        n2 --- n3
    end
    cluster --> mon["Monitoring and observability<br/>Prometheus and Grafana"]
    mon --> backup["Backup and storage<br/>S3 or disk"]
```

### 19.6 Key Takeaways

- ✓ Secure the Qdrant instance with auth, encryption and network control.
- ✓ Continuously monitor performance and resource usage.
- ✓ Follow best practices for indexing, ingestion, backup and scaling.
- ✓ A well-secured and monitored setup ensures a reliable, scalable and production-ready vector search system.

---

## 20. Key Takeaways and Interview Questions

### 20.1 Key Takeaways

- Embeddings convert data into numeric vectors. Search quality depends on using one current model the same way for passages and queries.
- Vector databases store those vectors with metadata and run approximate nearest-neighbor search (HNSW (Hierarchical Navigable Small World), often quantized).
- Qdrant is a production open-source option: collections, payload filters, HNSW (Hierarchical Navigable Small World), quantization, and `query_points`.
- RAG is chunk → embed → hybrid retrieve → rerank → answer from the retrieved text. The LLM cannot repair a missed chunk.

### 20.2 Interview Questions and Answers

| Question | Answer (Short) |
| --- | --- |
| 1. What is an Embedding? | A numeric vector of data (text, image, audio) that captures meaning, produced by a model trained for that job. |
| 2. What is a Vector Database? | A store that indexes vectors and returns the nearest ones, with metadata filters. |
| 3. Why use Qdrant? | Open source, filterable HNSW (Hierarchical Navigable Small World), quantization, payload indexes, and a managed cloud when you do not want to run it. |
| 4. What is HNSW (Hierarchical Navigable Small World)? | Hierarchical Navigable Small World, a graph index for fast approximate nearest neighbor. `M` sets the links. `hnsw_ef` sets query-time effort. |
| 5. What is a Collection in Qdrant? | A group of vectors that share a dimension and a distance. |
| 6. Which distance metrics does Qdrant support? | Cosine, Dot, Euclid, and Manhattan. Normalized text embeddings are usually cosine or dot. |
| 7. How does filtering work in Qdrant? | A payload index plus `query_filter` on `query_points`, applied while the graph is searched. Filtering only after top-k can return fewer than k. |
| 8. How can Qdrant be deployed? | Docker (REST `6333`, gRPC `6334`), Kubernetes, or Qdrant Cloud. Put an API key in front of it. |
| 9. What are common use cases? | Semantic search, RAG, recommendations, deduplication, and multimodal search. |
| 10. How do you keep retrieval fast and accurate? | Right model and dimension, HNSW (Hierarchical Navigable Small World) plus quantization, `hnsw_ef` tuned on real queries, payload indexes, then replicas or shards. |
| 11. Why not embed with raw BERT, or lowercase the text first? | BERT is not a sentence embedding. Modern embedding models tokenize raw text. Lowercasing and stripping characters throws away signal they were trained on. |
| 12. What sits between search and the LLM in RAG? | Chunking, the same embedding model on the query (with its query prefix), hybrid dense plus keyword retrieval, then a cross-encoder reranker. |

### 20.3 Final Notes

- ✓ Know cosine, dot product, and Euclidean distance, and when normalization makes the first two agree.
- ✓ Be able to create a Qdrant collection, upsert a payload, and call `query_points` with a filter.
- ✓ Be able to say why hybrid search and a reranker exist, and why a vendor name in a social post is not an architecture.
- ✓ These are the retrieval questions that show up in AI, RAG, and system-design interviews.
