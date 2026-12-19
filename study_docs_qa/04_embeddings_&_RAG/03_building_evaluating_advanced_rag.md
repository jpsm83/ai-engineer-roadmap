# Building and Evaluating Advanced RAG — Q&A

Fast-reference notes for Jerry Liu and Anupam Datta's *Building and Evaluating Advanced RAG* (DeepLearning.AI).
**Baseline RAG pipeline → RAG triad evaluation → sentence-window retrieval → auto-merging retrieval → iterative experiment tracking.**

---

## Part 1 — Baseline RAG pipeline

### Basic RAG with LlamaIndex

**Question: What is the baseline RAG pipeline?**
A **retrieval-augmented generation (RAG)** pipeline indexes a corpus as embedded chunks, retrieves the chunks nearest a user query, and places them in the LLM prompt so the answer is synthesized from retrieved context. The baseline uses one chunking configuration for both embedding and synthesis.

**Question: Why merge loaded pages into a single document before parsing?**
Document loaders often emit one document per page, but chunking and advanced retrieval work better when text is parsed as one continuous document. Merging preserves sentence and chunk continuity across page boundaries.

**Question: How do you build and query a baseline index with current LlamaIndex?**
Configure the LLM and embedding model on `Settings`, load documents, and call `VectorStoreIndex.from_documents`; `index.as_query_engine(similarity_top_k=k)` retrieves `k` nodes and sends them to the LLM. The course notebooks use the older `ServiceContext`; current LlamaIndex configures models through `Settings` and imports core objects from `llama_index.core`. Install `llama-index` plus the integrations you import, such as `llama-index-embeddings-huggingface` and `llama-index-llms-openai`; take model ids from each provider's current model list.

```python
from llama_index.core import Settings, SimpleDirectoryReader, VectorStoreIndex
from llama_index.llms.openai import OpenAI
from llama_index.embeddings.huggingface import HuggingFaceEmbedding

Settings.llm = OpenAI(model="<model-id>")
Settings.embed_model = HuggingFaceEmbedding(model_name="<embedding-model-id>")

documents = SimpleDirectoryReader(input_files=["..."]).load_data()
index = VectorStoreIndex.from_documents(documents)
query_engine = index.as_query_engine(similarity_top_k=3)
response = query_engine.query("...")
```

### Evaluation setup and experiment tracking

**Question: Why evaluate a RAG pipeline before and after retrieval changes?**
A fluent answer can hide whether retrieval found the right evidence or the LLM invented or misused it. Evaluating each version on a fixed question set separates retrieval failures from synthesis failures and shows whether an advanced retrieval change actually helps.

**Question: How does TruLens record and evaluate a LlamaIndex app?**
**TruLens** logs application traces and runs evaluation metrics; install `trulens`, `trulens-apps-llamaindex`, and `trulens-providers-openai`, whose predecessor package was `trulens_eval`. Wrap the query engine in `TruLlama` with an app name, version, and metrics, then use the recorder as a context manager around `query_engine.query(...)`.

```python
from trulens.core import TruSession
from trulens.apps.llamaindex import TruLlama

session = TruSession()
session.reset_database()
recorder = TruLlama(
    query_engine, app_name="<app>", app_version="<version>", feedbacks=[...]
)

with recorder as recording:
    response = query_engine.query("...")
```

**Question: How do you inspect evaluation results and compare app versions?**
`session.get_records_and_feedback()` returns inputs, outputs, trace details, and per-metric scores; `session.get_leaderboard()` aggregates scores by app version; `run_dashboard(session)` from `trulens.dashboard` opens Leaderboard, Trends, Records, and Compare views. Give each pipeline variant a distinct `app_name` or `app_version` so comparisons stay grouped.

---

## Part 2 — RAG triad of metrics

### Metrics for retrieval and synthesis

**Question: What is the RAG triad?**
The **RAG triad** is three LLM-judged metrics covering the edges of a RAG execution: **context relevance** (query to retrieved context), **groundedness** (context to response), and **answer relevance** (response to query). Strong scores on all three make hallucination unlikely beyond the knowledge base, assuming the knowledge base is accurate.

**Question: What does context relevance measure?**
**Context relevance** scores how relevant each retrieved chunk is to the user query. It is computed per chunk and averaged, so a low score points to retrieval, chunking, or query formulation rather than to the LLM's synthesis.

**Question: What does groundedness measure?**
**Groundedness** scores whether the response is supported by the retrieved context, typically by breaking the response into statements and checking each against the context. A low score means the model added claims the evidence does not support.

**Question: What does answer relevance measure?**
**Answer relevance** scores whether the final response addresses the user's question helpfully. A response can be fully grounded in the context yet still be evasive or miss the point, which answer relevance detects.

**Question: How do you define the RAG triad metrics in current TruLens?**
Current TruLens uses `Metric` with a provider implementation and `Selector` objects that bind the record input, output, and retrieved context; the older `Feedback(...).on_input().on_output()` builder is the predecessor. Set `agg=np.mean` on context relevance so chunk-level scores roll up to one score per query.

```python
import numpy as np
from trulens.core import Metric, Selector
from trulens.providers.openai import OpenAI as Judge

judge = Judge(model_engine="<judge-model-id>")

answer_relevance = Metric(
    implementation=judge.relevance_with_cot_reasons,
    name="Answer Relevance",
    selectors={
        "prompt": Selector.select_record_input(),
        "response": Selector.select_record_output(),
    },
)
context_relevance = Metric(
    implementation=judge.context_relevance_with_cot_reasons,
    name="Context Relevance",
    selectors={
        "question": Selector.select_record_input(),
        "context": Selector.select_context(collect_list=False),
    },
    agg=np.mean,
)
groundedness = Metric(
    implementation=judge.groundedness_measure_with_cot_reasons,
    name="Groundedness",
    selectors={
        "source": Selector.select_context(collect_list=True),
        "statement": Selector.select_record_output(),
    },
)
```

### Evaluation workflow

**Question: How should you design an evaluation set for a RAG app?**
Use representative questions covering real use cases, including difficult or ambiguous ones, and keep the same set for every pipeline version. About 20 questions is a practical start for a personal project; a business application may need 100 or more, run in batches so API failures do not leave gaps.

**Question: How do you iterate on a RAG pipeline with the triad?**
(1) Evaluate the baseline and read per-record scores and reasons, not just the average. (2) Identify the weakest metric and its likely cause. (3) Change one retrieval or synthesis component. (4) Re-run the same evaluation set under a new app version and compare triad scores, latency, and cost.

**Question: When is an LLM judge trustworthy?**
LLM judges scale subjective evaluation but are approximate: they have biases and add token cost and latency. Inspect the reasons and failing records, and periodically compare scores with human labels on a small sample.

---

## Part 3 — Sentence-window retrieval

### Decoupling embedding from synthesis

**Question: What problem does sentence-window retrieval solve?**
A baseline RAG pipeline embeds and synthesizes from the same chunk, but embedding models retrieve more accurately on small text while the LLM needs surrounding context. **Sentence-window retrieval** embeds individual sentences and expands a retrieved sentence to a window of neighbors before synthesis.

**Question: How does `SentenceWindowNodeParser` create window nodes?**
It splits a document into single-sentence nodes, keeps each sentence as the node text, and writes the surrounding sentences into metadata. `window_size` is the number of sentences on each side (default 3), and the metadata keys default to `window` and `original_text`; both metadata fields are excluded from embeddings and LLM input until postprocessing expands them.

**Question: How do you build a sentence-window query engine in current LlamaIndex?**
Parse documents with `SentenceWindowNodeParser.from_defaults`, index them with `VectorStoreIndex.from_documents(..., transformations=[node_parser])`, and pass `MetadataReplacementPostProcessor(target_metadata_key="window")` in `node_postprocessors`. The postprocessor replaces each retrieved sentence's text with its stored window after retrieval; a cross-encoder reranker then trims the expanded candidates to `top_n`.

```python
from llama_index.core import VectorStoreIndex
from llama_index.core.node_parser import SentenceWindowNodeParser
from llama_index.core.postprocessor import (
    MetadataReplacementPostProcessor,
    SentenceTransformerRerank,
)

node_parser = SentenceWindowNodeParser.from_defaults(window_size=3)
index = VectorStoreIndex.from_documents(documents, transformations=[node_parser])
engine = index.as_query_engine(
    similarity_top_k=6,
    node_postprocessors=[
        MetadataReplacementPostProcessor(target_metadata_key="window"),
        SentenceTransformerRerank(top_n=2, model="<reranker-model-id>"),
    ],
)
```

**Question: Why add a reranker after window replacement?**
`MetadataReplacementPostProcessor` expands each candidate sentence into several sentences, increasing token cost and potentially adding noise. `SentenceTransformerRerank` is a **cross-encoder** that scores each query-document pair jointly and keeps only the best `top_n`, restoring precision; `similarity_top_k` controls recall before reranking.

**Question: Which reranker model should you pass?**
The `SentenceTransformerRerank` default is an STS-trained model rather than a passage reranker; current LlamaIndex docs recommend an MS MARCO-trained cross-encoder such as `cross-encoder/ms-marco-MiniLM-L6-v2`, or a stronger modern option such as `Qwen/Qwen3-Reranker-0.6B`.

**Question: How do you choose the sentence window size?**
Evaluate candidate `window_size` values on the same question set with the RAG triad: too small a window omits needed context, while an oversized window adds tokens and irrelevant passages and can lower groundedness if the LLM blends in outside knowledge. Start from the parser default of 3 and compare alternatives on your own corpus, latency budget, and cost.

---

## Part 4 — Auto-merging retrieval

### Hierarchical chunks and merging

**Question: What problem does auto-merging retrieval solve?**
Retrieving many small chunks can return fragmented, unordered pieces of one section, while larger chunks embed less precisely. **Auto-merging retrieval** indexes small leaf chunks but keeps larger parent chunks, swapping a parent in when enough of its children are retrieved.

**Question: How does `HierarchicalNodeParser` build the hierarchy?**
It splits documents recursively into multiple chunk sizes in one pass and links each child node to its parent. The default sizes are `[2048, 512, 128]` tokens, and `get_leaf_nodes(nodes)` returns the smallest nodes for vector indexing; every parent and child must stay in the docstore so the retriever can fetch a parent by ID.

**Question: How does `AutoMergingRetriever` decide to merge nodes?**
It retrieves leaf nodes, groups them by parent, and computes `retrieved_children / total_children` for each parent. When the ratio exceeds `simple_ratio_thresh` (default `0.5`, compared with strict greater-than), it deletes those retrieved children and inserts the parent with the average child score, repeating so merges can propagate up multiple levels.

**Question: How do you wire auto-merging retrieval into a LlamaIndex query engine?**
Build all hierarchy nodes with `HierarchicalNodeParser.from_defaults(chunk_sizes=...)`, index only `get_leaf_nodes(nodes)`, add all nodes to `storage_context.docstore`, wrap a wide leaf retriever in `AutoMergingRetriever(retriever, storage_context)`, and pass that retriever to `RetrieverQueryEngine.from_args` with a reranker. Retrieve more leaves than final chunks because merging needs sibling evidence, then rerank the merged set down.

```python
from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.core.node_parser import HierarchicalNodeParser, get_leaf_nodes
from llama_index.core.retrievers import AutoMergingRetriever
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.core.postprocessor import SentenceTransformerRerank

parser = HierarchicalNodeParser.from_defaults(chunk_sizes=[2048, 512, 128])
nodes = parser.get_nodes_from_documents(documents)
leaves = get_leaf_nodes(nodes)
storage_context = StorageContext.from_defaults()
storage_context.docstore.add_documents(nodes)
index = VectorStoreIndex(leaves, storage_context=storage_context)
base_retriever = index.as_retriever(similarity_top_k=12)
retriever = AutoMergingRetriever(base_retriever, storage_context, verbose=True)
engine = RetrieverQueryEngine.from_args(
    retriever,
    node_postprocessors=[
        SentenceTransformerRerank(top_n=6, model="<reranker-model-id>")
    ],
)
```

**Question: How do you tune an auto-merging pipeline?**
Treat the hierarchy as hyperparameters: evaluate two-level versus three-level chunk trees, different chunk sizes and child counts, `similarity_top_k`, reranker `top_n`, and `simple_ratio_thresh` against the same RAG triad evaluation set. The useful hierarchy depends on the document type, so compare versions in TruLens and inspect record-level failures rather than assuming one structure generalizes.

**Question: Is auto-merging retrieval complementary to sentence-window retrieval?**
Yes: sentence-window retrieval expands locally around one retrieved sentence, while auto-merging can replace several retrieved children from the same parent even when they were not retrieved contiguously. Evaluate both separately and combine them only when the corpus and evaluation results support it.

**Question: What are the costs and limits of auto-merging?**
It stores the full node hierarchy in a docstore and can expand small hits into large parent chunks, increasing prompt tokens. If `similarity_top_k` retrieves too few children of a parent, the merge threshold is never met, so tune width, threshold, hierarchy sizes, and cost together.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| RAG | Retrieval-augmented generation: answering with retrieved context. |
| Baseline RAG pipeline | Simple index, retrieve, synthesize loop with one chunking setup. |
| Query engine | LlamaIndex object running retrieval, postprocessing, and synthesis. |
| Node | Parsed chunk of a document with text, metadata, and relationships. |
| RAG triad | Context relevance, groundedness, and answer relevance evaluated together. |
| Context relevance | Relevance of each retrieved chunk to the query. |
| Groundedness | Degree to which response statements are supported by context. |
| Answer relevance | Degree to which the answer addresses the user's question. |
| LLM judge | LLM used to score outputs or retrieval results. |
| TruLens | Observability library that logs traces and runs metrics. |
| TruLlama | TruLens wrapper instrumenting LlamaIndex query engines. |
| Metric | TruLens evaluation binding a provider implementation to selected fields. |
| Evaluation set | Fixed representative questions used to compare app versions. |
| Experiment tracking | Logging app versions and scores for comparison. |
| Sentence-window retrieval | Embedding sentences while expanding retrieved ones to neighbors. |
| SentenceWindowNodeParser | Parser storing sentence windows in node metadata. |
| MetadataReplacementPostProcessor | Postprocessor replacing node text with a metadata field. |
| Window size | Neighboring sentences included on each side of a retrieved sentence. |
| Cross-encoder reranker | Model jointly scoring query-document pairs to reorder candidates. |
| Auto-merging retrieval | Replacing retrieved leaves with a shared parent past a threshold. |
| HierarchicalNodeParser | Parser splitting documents into parent and child chunks. |
| Leaf node | Deepest chunk in a hierarchy; indexed in the vector store. |
| Parent node | Larger chunk in a hierarchy split among child nodes. |
| AutoMergingRetriever | Retriever merging children into parents based on child ratio. |
| Merge threshold | Retrieved-child ratio needed to merge; default `0.5`. |
| Docstore | Storage holding all nodes, including unindexed parents. |

---

## Formulas

- **Context relevance:** `C = mean(score(q, c_i))` over retrieved chunks `c_i`
- **Groundedness:** `G = supported statements / total statements`
- **Answer relevance:** `A = score(q, response)`
- **Sentence window:** sentences in `[i - window_size, i + window_size]`, clipped to the document
- **Auto-merge condition:** `retrieved_children / total_children > simple_ratio_thresh` (default `0.5`)

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
