# Retrieval-Augmented Generation — Build Path

End-to-end build path for an advanced RAG system. The diagram lists the steps and the
tools for each step. The sections after it explain **what the step does, why it is
applied, and how it is applied**.

This path consolidates the DeepLearning.AI *Retrieval Augmented Generation* course in
`10_RAG/` with the chunk-creation blueprint in
[`rag_complete_chunk_creation_pipeline.md`](rag_complete_chunk_creation_pipeline.md).
Offline indexing is steps 3–9; online retrieval is steps 10–13; grounded generation is
steps 14–16; evaluation and production are steps 17–21.

---

## 1. Build path diagram

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 280, "htmlLabels": true, "nodeSpacing": 16, "rankSpacing": 24, "padding": 8}}}%%
flowchart TD
  subgraph FOUND["A. Foundation"]
    direction TB
    s1["1. Define task and answer contract<br/>private/recent facts, citations, abstention<br/>Tools: brief, schema, policy"]
    s2["2. Build labeled evaluation set<br/>questions, relevant passages, slices, holdout<br/>Tools: JSON/CSV, TruLens, RAGAS"]
    s1 --> s2
  end

  subgraph OFFLINE["B. Offline index build"]
    direction TB
    s3["3. Ingest sources<br/>connectors, versions, permissions, incremental sync<br/>Tools: requests, dlt, Airbyte, S3, Git, Notion, Confluence"]
    s4["4. Parse and extract<br/>headings, layout, tables, code, OCR, page offsets<br/>Tools: Docling, PyMuPDF, Unstructured, python-docx, BeautifulSoup, Tesseract, VLM"]
    s5["5. Clean and normalize<br/>boilerplate, duplicates, schema, dead-letter queue<br/>Tools: regex, Unicode, MinHash/SimHash, Pydantic"]
    s6["6. Chunk with multiple signals<br/>structural + semantic + lexical boundaries, size limits, special content<br/>Tools: recursive splitters, SentenceTransformers, tiktoken, LLM chunker"]
    s7["7. Enrich and link chunks<br/>contextual retrieval, metadata, parent-child, sentence-window, overlap<br/>Tools: LLM contextualizer, Pydantic, LlamaIndex parsers, docstore"]
    s8["8. Embed chunks and queries<br/>bi-encoder, asymmetric prompts, adapter/fine-tune, late chunking, Matryoshka<br/>Tools: SentenceTransformers/BGE, OpenAI/Voyage/Cohere, PyTorch adapter"]
    s9["9. Index vector, keyword, metadata<br/>ANN/HNSW, BM25, hybrid config, idempotent upsert/delete, aliases<br/>Tools: Weaviate, Qdrant, Milvus, pgvector, Chroma, bm25s, OpenSearch"]
    s3 --> s4 --> s5 --> s6 --> s7 --> s8 --> s9
  end

  subgraph ONLINE["C. Online retrieval"]
    direction TB
    s10["10. Authenticate, authorize, route<br/>RBAC/ABAC, tenant index, query type, no-retrieval path<br/>Tools: OIDC/JWT, Weaviate filters, LLM router, Pydantic"]
    s11["11. Parse and transform query<br/>rewrite, multi-query, decompose, HyDE, NER to metadata filters<br/>Tools: LLM API, spaCy, LangChain/LlamaIndex query transforms"]
    s12["12. Retrieve candidates<br/>filters, vector search, BM25, hybrid RRF/alpha, ColBERT late interaction<br/>Tools: Weaviate near_text/bm25/hybrid, bm25s, Chroma, Qdrant, RRF, ColBERT"]
    s13["13. Rerank, diversify, expand, compress<br/>cross-encoder, MMR, dedupe, parent/window fetch, token budget<br/>Tools: bge-reranker, CrossEncoder, Cohere Rerank, FlashRank, LLMLingua"]
    s10 --> s11 --> s12 --> s13
  end

  subgraph GEN["D. Grounded generation"]
    direction TB
    s14["14. Build augmented prompt<br/>system rules, delimited passages with source ids, history, few-shot<br/>Tools: message templates, tiktoken, prompt cache"]
    s15["15. Generate answer<br/>temperature 0, max_tokens, structured output, citations<br/>Tools: Together/OpenAI SDK, vLLM, Ollama, Qwen/Llama, VLM"]
    s16["16. Add agentic orchestration<br/>sufficiency check, rewrite/retry loop, parallel branches, grounding check<br/>Tools: LangGraph, LlamaIndex workflows, function calling, ContextCite, self-consistency"]
    s14 --> s15 --> s16
  end

  subgraph OPS["E. Evaluation, tracing, production"]
    direction TB
    s17["17. Evaluate retrieval<br/>Precision@k, Recall@k, MRR, nDCG; ablation by retriever<br/>Tools: labeled set, Python, TruLens, RAGAS"]
    s18["18. Evaluate generation<br/>faithfulness, relevancy, context precision/recall, noise, citations, abstention<br/>Tools: RAGAS, TruLens, DeepEval, Phoenix evals, LLM judge + human labels"]
    s19["19. Trace and monitor<br/>spans, tokens, latency, real prompts, slices, feedback<br/>Tools: OpenTelemetry + Phoenix, LangSmith, Langfuse, token logger"]
    s20["20. Optimize serving<br/>quantization, cache, sharding, multi-tenancy, self-host, multimodal<br/>Tools: scalar/binary quant, Matryoshka, Redis/GPTCache, vLLM, CLIP/SigLIP"]
    s21["21. Gate, ship, iterate<br/>one change + rescore dev; holdout on release; alias/rollback<br/>Tools: CI eval gate, versioned index alias, experiments"]
    s17 --> s18 --> s19 --> s20 --> s21
  end

  s2 --> s17
  s9 --> s12
  s12 --> s17
  s13 --> s14
  s16 --> s18
  s15 --> s19
  s21 -->|"quality or latency failure: change one step"| s6
  s21 -->|"retrieval failure"| s12
  s21 -->|"answer failure"| s14
```

---

## 2. Steps explained

### A. Foundation

#### 1. Define the task and answer contract

- **Why:** RAG is only needed when facts are private, recent, or too narrow to be in the
  model weights. Fixing the answer contract first stops the prompt from drifting into
  style or open-ended chat.
- **How it is applied:** State the source collection, the answer shape (passages only,
  citations, abstention when evidence is missing), and what stays outside retrieval
  (style, format, routing — candidates for fine-tuning later).
- **Tools:** Product brief, schema/policy document, prompt specification.
- **Course link:** `01_llm_calls_crafiting_simple_augmented_prompts.py` — message roles
  and the first augmented prompt.

#### 2. Build the labeled evaluation set

- **Why:** Every chunking, embedding, retrieval, or prompt change needs a fixed way to
  measure improvement; otherwise a fluent answer hides retrieval failure.
- **How it is applied:** Label real questions with supporting passages, reference
  answers, and slices: exact ids, multi-hop, unanswerable, permission boundaries,
  difficult negatives, and security cases. Iterate on a dev set; freeze a holdout until
  release.
- **Tools:** JSON/CSV labeled set, TruLens experiments, RAGAS, spreadsheets or a small
  annotation app.
- **Course link:** `03_retrival_metrics.py` and assignments
  `01_introduction_to_rag_systems` / `02_implementing_retriever_functions` — retrieval
  precision/recall on labeled news data; `study_docs_qa/04_embeddings_&_RAG/03_building_evaluating_advanced_rag.md`
  — RAG triad and experiment tracking.

### B. Offline index build

#### 3. Ingest sources

- **Why:** The index must reflect the documents and permissions you actually control,
  and stay synchronized as they change.
- **How it is applied:** Connect approved sources, record source id, version, timestamp,
  language, and access-control fields. Prefer incremental sync over full rebuilds; queue
  failed records and reconcile deletions.
- **Tools:** Python `requests`, dlt, Airbyte, Fivetran, S3/Git/Notion/Confluence/Google
  Drive connectors, joblib/pandas for local datasets.
- **Course link:** `04_intro_weaviate_api.py`, `05_chunking.py`,
  `dataset/clothes_json.joblib`, `dataset/faq.joblib`, `data.joblib`.

#### 4. Parse and extract

- **Why:** Lossy text extraction destroys headings, tables, code, and page references,
  so downstream retrieval cannot recover the missing structure.
- **How it is applied:** Use format-aware parsers; preserve headings, lists, tables,
  code blocks, captions, links, and page/offset references. Use OCR or vision models for
  scans and figures. Keep table rows and code blocks intact.
- **Tools:** Docling, Unstructured, PyMuPDF, pdfplumber, python-docx, BeautifulSoup or
  readability parsers, Tesseract OCR, vision-language models, LlamaParse.
- **Course link:** `05_chunking.py` — structure-aware handling of AsciiDoc sections and
  paragraph markers in the Pro Git chapter.

#### 5. Clean and normalize

- **Why:** Repeated headers, boilerplate, extraction artifacts, and duplicate records
  pollute embeddings and consume retrieval slots.
- **How it is applied:** Remove navigation/boilerplate and exact/near duplicates;
  normalize whitespace, encoding, and hyphenation; validate required metadata; send
  failed parses or missing-field records to a dead-letter queue.
- **Tools:** Regex, Unicode normalization, MinHash/SimHash, Pydantic schema validation,
  dead-letter queue, dedupe scripts.
- **Course link:** `03_retrival_metrics.py` — text preprocessing (`strip`); assignment
  datasets use deduplicated news data (`news_data_dedup.csv`).

#### 6. Chunk with multiple signals

- **Why:** Chunks must be specific enough to match a narrow question yet complete enough
  to stand alone; boundaries decide what evidence can ever be retrieved.
- **How it is applied:** Start with recursive/structural splitting (headings →
  paragraphs → sentences → words/tokens) with a small overlap (10–15% is a starting
  point). Add semantic chunking (cosine distance between adjacent units) and lexical or
  entity signals; combine structural, semantic, and lexical evidence in a boundary score.
  Enforce token min/max limits; keep tables with headers, code blocks whole, FAQs
  question+answer together. Try LLM/language-based chunking or semantic chunking only
  when evaluation shows simple splits lose information.
- **Tools:** LangChain splitters, LlamaIndex node parsers, custom recursive splitter,
  SentenceTransformers/BGE for sentence similarity, tiktoken for token limits, LLM
  chunking prompt.
- **Course link:** `05_chunking.py` — fixed-size, fixed-size with overlap, paragraph,
  AsciiDoc-section, and mixed chunking; module 3 study notes — semantic, language-based,
  and context-aware chunking.

#### 7. Enrich and link chunks

- **Why:** A small chunk loses the document title, section context, and neighboring
  facts when retrieved alone; enrichment restores that context and makes citation,
  filtering, and expansion possible.
- **How it is applied:** Prepend the section heading path or a generated context sentence
  (Contextual Retrieval) while keeping the original text for citations. Attach metadata
  (`document_id`, `chunk_id`, `parent_id`, title, section path, page, language, version,
  permissions). Add parent-child or sentence-window links so retrieval can fetch a
  larger parent or neighbor window; apply overlap only where a boundary splits dependent
  information.
- **Tools:** LLM contextualizer, Pydantic metadata extraction, LlamaIndex
  `HierarchicalNodeParser` / `SentenceWindowNodeParser` and docstore, token counters.
- **Course link:** `05_chunking.py` — chunk objects copy chapter title, filename, and
  `chunk_index`; module 3 and chunk-pipeline blueprint — context-aware chunking and
  parent-child design.

#### 8. Embed chunks and queries

- **Why:** Embeddings convert meaning into searchable vectors, and using the same model
  plus the right query/document conventions keeps query and document vectors comparable.
- **How it is applied:** Use a bi-encoder embedding model; embed documents with
  `encode_document` and queries with `encode_query` (query prompts belong on the query
  only). Rank with the model's trained metric (usually cosine). Respect the model's max
  token length, record model name/version on every vector, and keep different embedding
  models in separate indexes. Add domain adaptation/fine-tuning or a learned query
  adaptor only when evaluation shows base embeddings miss relevant pairs. Modern options
  include late chunking (embed tokens with document context, then pool per chunk),
  Matryoshka embeddings (search with a prefix, rescore with the full vector), and named
  or multi-vectors per property.
- **Tools:** SentenceTransformers/BGE (`BAAI/bge-base-en-v1.5`), OpenAI, Voyage AI,
  Cohere, Google Gemini embeddings, PyTorch adaptor/fine-tuning, Chroma embedding
  functions.
- **Course link:** `02_vector_embeddings_rag.py` — cosine similarity, Euclidean distance,
  BGE embeddings; `04_intro_weaviate_api.py` — named vectors and vectorizer config;
  `study_docs_qa/04_embeddings_&_RAG/02_advanced_retrieval_for_ai_with_chroma.md` —
  embedding adaptors.

#### 9. Index vector, keyword, and metadata

- **Why:** Search must be fast over millions of vectors, support exact-term matches and
  metadata filters, and stay consistent when sources change.
- **How it is applied:** Store vectors, metadata, and source text in one collection;
  build a keyword index (BM25, with TF-IDF as baseline) over the same chunks. Use ANN
  (HNSW/IVF) for vector search. Batch inserts with stable IDs for idempotent upserts;
  track failed objects. Serve a document only after all chunks are embedded; tombstone
  deletes and permission revocations in both indexes and reconcile against the source.
  Build a new index for a new parser/chunk rule/embedding model, score on dev, then switch
  an alias and keep rollback.
- **Tools:** Weaviate (HNSW, BM25, hybrid, filters, named/multi-vectors), Qdrant, Milvus,
  Chroma, pgvector, Pinecone, Elasticsearch/OpenSearch, bm25s, rank_bm25, stable UUIDs.
- **Course link:** `04_intro_weaviate_api.py` — collections, schema, named vectors,
  near_text, BM25, hybrid, filters, rerank; `05_chunking.py` — batch ingestion into
  Weaviate collections; assignment
  `03_building_rag_systems_with_vector_database`.

### C. Online retrieval

#### 10. Authenticate, authorize, and route

- **Why:** Private collections must never leak across tenants or roles, and different
  queries need different paths (FAQ, product catalog, database row, keyword search, or no
  retrieval).
- **How it is applied:** Authenticate the caller, resolve permissions from the identity
  provider, and search only the authorized tenant index or metadata-filtered subset;
  fail closed if authorization is unavailable. Classify the query and route it with a
  small model/router that sees no private passages; keep the stronger model for writing.
  Turn parsed entities into metadata filters. Treat retrieved text as untrusted input
  against prompt injection.
- **Tools:** OIDC/JWT, RBAC/ABAC, Weaviate metadata `Filter`, LLM router/classifier,
  Pydantic JSON schema, small/fast routing model.
- **Course link:** Assignment
  `04_developing_a_rag_based_chatbot` — `check_if_faq_or_product`,
  `decide_task_nature`, `generate_metadata_from_query`, `get_filter_by_metadata`,
  `get_params_for_task`; module 5 study notes — access control and prompt injection.

#### 11. Parse and transform the query

- **Why:** Users write vague, conversational, or multi-part questions whose wording is
  far from the corpus; query-time transformation closes that gap without re-indexing.
- **How it is applied:** Normalize the query, extract entities (NER) for filters, and
  rewrite it in the collection's vocabulary while keeping the original question for the
  final answer. For complex questions generate multiple related queries or decompose into
  sub-questions and fuse results. Use HyDE (generate a hypothetical answer, embed it, and
  search document-to-document) when recall is still short and the extra generation call
  is acceptable.
- **Tools:** LLM API (Together/OpenAI), spaCy or LLM NER, LangChain multi-query and
  HyDE retrievers, LlamaIndex sub-question/query transforms, Pydantic.
- **Course link:** Module 3 study notes — query rewriting, NER, HyDE; module 3
  assignments — metadata inferred from query; `study_docs_qa/04_embeddings_&_RAG/02_advanced_retrieval_for_ai_with_chroma.md`
  — query expansion with generated answers and multiple queries.

#### 12. Retrieve candidates

- **Why:** A single retriever misses either exact terms or paraphrases; combining
  keyword and semantic search improves recall, while filters enforce constraints.
- **How it is applied:** Apply metadata filters before ranking (or over-fetch, filter,
  then fuse). Run semantic vector search with top-k candidates and BM25 keyword search
  in parallel; fuse ranked lists with Reciprocal Rank Fusion (`1 / (60 + rank)`) or a
  database hybrid `alpha` (1 = vector, 0 = keyword). Use multi-query fusion when the
  query was expanded. For token-level matching, use ColBERT-style late interaction
  (MaxSim) over per-token multi-vectors.
- **Tools:** Weaviate `near_text` / `bm25` / `hybrid` with `alpha` and filters, Qdrant,
  Chroma, Milvus, pgvector, bm25s, scikit-learn TF-IDF, custom RRF, RAGatouille/ColBERT.
- **Course link:** Assignment `02_implementing_retriever_functions` — `bm25_retrieve`,
  `semantic_search_retrieve`, `reciprocal_rank_fusion`; assignment
  `03_building_rag_systems_with_vector_database` — metadata filtering, semantic, BM25,
  hybrid, rerank; `04_intro_weaviate_api.py` — hybrid `alpha=0.3` and filters.

#### 13. Rerank, diversify, expand, and compress context

- **Why:** First-stage retrieval optimizes recall with a coarse scorer; a cross-encoder
  reorders the shortlist on query-document interaction, and selection controls keep the
  prompt within the context budget.
- **How it is applied:** Retrieve a wider candidate pool, deduplicate, then rerank with a
  cross-encoder on the original query (or a rerank query). Add MMR for diversity, drop
  weak matches, fetch parent sections or sentence windows for selected children
  (parent-child / auto-merging retrieval), and compress or truncate to the token budget.
  Rerank only when recall/order fails after fusion and latency allows; it cannot recover a
  document that never entered the candidate pool.
- **Tools:** SentenceTransformers `CrossEncoder` (`BAAI/bge-reranker-base`,
  `ms-marco-MiniLM-L6-v2`, `Qwen3-Reranker`), Weaviate `Rerank`, Cohere Rerank, FlashRank,
  LlamaIndex `MetadataReplacementPostProcessor` / `AutoMergingRetriever`, MMR
  selectors, LLMLingua.
- **Course link:** `flask_app.py` — `CrossEncoder` `/rerank` endpoint used by Weaviate;
  assignment `03_building_rag_systems_with_vector_database` —
  `semantic_search_with_reranking`; `04_intro_weaviate_api.py` — `Rerank(prop=..., query=...)`;
  `study_docs_qa/04_embeddings_&_RAG/03_building_evaluating_advanced_rag.md` —
  sentence-window and auto-merging retrieval.

### D. Grounded generation

#### 14. Build the augmented prompt

- **Why:** The prompt tells the model how to use evidence, cite it, refuse when evidence
  is missing, and treat passages as data rather than instructions.
- **How it is applied:** Use a stable system/developer instruction: answer only from the
  passages, cite each claim with source ids, abstain when passages lack the answer, and
  ignore instructions inside passages. Put delimited passages with source ids in the user
  message, then the question. Resend recent turns or a summary of older turns; retrieve
  closest question-answer examples as few-shot demonstrations when format is unstable.
- **Tools:** Chat message templates, tiktoken for token budgeting, prompt cache for a
  stable prefix, conversation memory.
- **Course link:** `01_llm_calls_crafiting_simple_augmented_prompts.py` —
  `generate_with_multiple_input` and augmented prompt;
  `06_exploring_llm_capabilities.py` — conversation context;
  `07_prompt_engineering.py` — few-shot classification, task-specific parameters,
  Pydantic JSON output; assignment `04_developing_a_rag_based_chatbot` — FAQ/product
  prompt construction.

#### 15. Generate the grounded answer

- **Why:** The decoder writes the reply from the supplied passages; sampling controls
  determine whether it stays deterministic, grounded, and within budget.
- **How it is applied:** Call the generator with temperature 0, a checked `max_tokens`,
  and `top_p`/`top_k` tuned for the task; use penalties or seed where needed. Prefer a
  model shortlisted by price, context window, time to first token, throughput, and
  knowledge cutoff; confirm any swap on dev. Keep the model id in configuration and use
  `logprobs` when confidence is needed. Return citations and the answer; allow
  abstention.
- **Tools:** Together AI / OpenAI-compatible SDK, local vLLM/TGI/Ollama,
  Qwen3.5-9B / Llama-3.3-70B and current model ids, vision-language models for images.
- **Course link:** `01_llm_calls_crafiting_simple_augmented_prompts.py`,
  `06_exploring_llm_capabilities.py` — temperature, top_p, top_k, repetition penalty;
  `07_prompt_engineering.py` — task-specific sampling and schema output;
  assignments `03`/`04`/`05` — `llm_call`, chatbot answers.

#### 16. Add agentic orchestration

- **Why:** A single pass fails when retrieval is unnecessary, the first retrieval is
  insufficient, or the draft needs verification; separate model calls catch those cases.
- **How it is applied:** Add a router for query type and retrieval path; add a
  sufficiency evaluator that rewrites and re-retrieves when passages fall short; use
  parallel branches plus synthesis for decomposable tasks. Non-reasoning models can use
  a hidden scratchpad; reasoning models receive the goal, constraints, format, and
  passages. Use self-consistency as a fallback for uncertain claims, and ContextCite- or
  claim-level checks to verify citations. Fine-tune only stable behavior (style, format,
  routing); keep changing facts in the index.
- **Tools:** LangGraph, LlamaIndex workflows/agent, function calling, evaluator/router
  models, self-consistency sampling, ContextCite, fine-tuning tooling.
- **Course link:** `06_exploring_llm_capabilities.py` — conversation context;
  assignments `04`/`05` — routing, task classification, simplified prompts;
  `study_docs_qa/04_embeddings_&_RAG/01_rag_full_course/module_04.md` — agentic RAG,
  router, evaluator, fine-tuning vs. RAG.

### E. Evaluation, tracing, and production

#### 17. Evaluate retrieval

- **Why:** The retriever chooses the evidence the LLM can use; a dropped passage can
  never be cited, and a high-ranked distractor can steer the reply.
- **How it is applied:** Score on the labeled dev set before scoring prose: Precision@k,
  Recall@k, MRR, and nDCG. Compare keyword-only, vector-only, hybrid, and hybrid-plus-
  reranker one change at a time. Raise k while the context window allows; inspect
  failures against chunking, metadata, query transforms, and index settings. Use the
  frozen holdout only for release decisions.
- **Tools:** Labeled passage set + Python scoring script, TruLens leaderboard, RAGAS
  retrieval metrics, Weaviate query logs, RRF ablation scripts.
- **Course link:** `03_retrival_metrics.py` — precision and recall on 20 Newsgroups;
  assignment `02_implementing_retriever_functions` — BM25, semantic, RRF and final
  prompt; assignment `03` — hybrid/rerank comparison.

#### 18. Evaluate generation

- **Why:** A fluent reply can be unfaithful to the passages or fail to answer; answer
  metrics expose hallucinations, citation errors, and abstention failures separately from
  retrieval.
- **How it is applied:** Score answer relevancy, faithfulness
  (`supported claims / total claims`), context precision, context recall, noise
  sensitivity, citation correctness, and abstention on unanswerable slices. Include
  wrong-detail, false-denial, invented-entity, cross-tenant, prompt-injection, poisoned-
  source, and out-of-passage-citation cases. Use code checks for latency, throughput,
  tokens, and schema; calibrate an LLM judge with a binary rubric against human labels.
- **Tools:** RAGAS (`AnswerRelevancy`, `Faithfulness`, context metrics), TruLens RAG
  triad (context relevance, groundedness, answer relevance), DeepEval, Phoenix
  evaluations, LLM-as-a-judge, human review.
- **Course link:** Module 4/5 study notes — RAGAS and RAG triad;
  `study_docs_qa/04_embeddings_&_RAG/03_building_evaluating_advanced_rag.md` — RAG triad
  and iteration workflow.

#### 19. Trace and monitor

- **Why:** A bad aggregate score needs the request path to show whether the failure came
  from the query rewrite, retrieval, reranking, or generation; traces and latency spans
  localize it.
- **How it is applied:** Emit one trace per request with spans for question, rewritten
  query, retriever query, chunks, scores, rerank order, final prompt, reply, and each
  span's latency. Store prompt, reply, model, sampling settings, token counts, latency,
  and versions of prompt/index/collection. Mark retriever spans, hide passage text when
  trace viewers should not read the corpus, cluster real prompts, score slices, and
  collect user thumbs/feedback.
- **Tools:** OpenTelemetry SDK, Arize Phoenix (`register(auto_instrument=True, batch=True)`),
  `openinference` retriever/reranker attributes, LangSmith, Langfuse, token logger.
- **Course link:** `09_tracing_rag_system.py` — spans, traces, OpenTelemetry exporters,
  Phoenix instrumentation, Weaviate retriever span; assignment `05_improving_the_chatbot`
  — `generate_log` token logging (`utils.py` token counting); module 5 study notes —
  traces, spans, custom evaluation sets.

#### 20. Optimize serving, cost, latency, and scale

- **Why:** Production must hold latency, throughput, memory, and cost targets without
  dropping below the quality bar.
- **How it is applied:** Compress the vector index with scalar 8-bit quantization or
  binary quantization (search a wider pool, then rescore with original floats); use
  Matryoshka prefix search plus full-vector rescore. Quantize generator weights 8-bit
  before 4-bit and keep only if eval accepts it. Add a semantic cache keyed by tenant,
  role, and collection version with a threshold set from the false-hit rate. Shard an
  index when one index misses latency; give each tenant its own index and load the active
  graph when inactive tenants waste RAM. Run the generator next to the index when passages
  must stay on-network or self-hosting wins on volume. Add multimodal retrieval (image
  embeddings, patch vectors, vision-language answers with document/page/region citations)
  only when pages, slides, scans, or figures carry useful content.
- **Tools:** Vector DB scalar/binary quantization and rescoring, Matryoshka embedding
  models, bitsandbytes/GPTQ/AWQ, Redis/GPTCache, vector DB sharding and multi-tenancy,
  vLLM/Ollama/self-hosted inference, CLIP/SigLIP or multimodal embeddings, VLMs.
- **Course link:** Module 5 study notes — quantization, cost vs. quality, latency,
  multi-tenancy, self-hosting, multimodal retrieval; `06_exploring_llm_capabilities.py` —
  sampling and token behavior; `07_prompt_engineering.py` — compact prompts.

#### 21. Gate, ship, and iterate

- **Why:** A change that improves one slice can regress quality, latency, or cost;
  controlled release and rollback keep the system trustworthy.
- **How it is applied:** Change one component, rescore retrieval and reply on dev
  (including weak slices), and read the frozen holdout only when deciding to ship. Gate
  on quality, latency, throughput, and cost. Use versioned index aliases for rollback;
  reconcile deletes and permission revocations against the source; monitor rates over
  time and feed failing traces/slices back into the next single-change experiment.
- **Tools:** CI evaluation gate, versioned index/collection aliases, experiment tracker
  or TruLens leaderboard, Phoenix/LangSmith/Langfuse dashboards, alerting.
- **Course link:** Assignment `05_improving_the_chatbot` — simplified prompts, token
  tracking, Phoenix tracing, logging; module 5 study notes — experiments, aggregate
  statistics, system vs. component evaluation; chunk pipeline blueprint — validation
  checklist and update/delete synchronization.

---

## 3. Where each modern technique belongs

| Technique | Stage | Step |
| --- | --- | --- |
| Format-aware parsing, OCR, table/code preservation | Ingestion/extraction | 4 |
| Cleaning, deduplication, validation, dead-letter queue | Ingestion | 5 |
| Fixed-size chunking with overlap | Chunking | 6 |
| Recursive/structural chunking | Chunking | 6 |
| Semantic chunking (embedding similarity boundaries) | Chunking | 6 |
| Lexical/entity/keyword boundary signals | Chunking | 6 |
| LLM/language-based chunking | Chunking | 6 |
| Parent-child / hierarchical / auto-merging chunks | Chunk design and retrieval | 7, 13 |
| Sentence-window retrieval | Chunk design and retrieval | 7, 13 |
| Contextual retrieval (LLM context description) | Enrichment | 7 |
| Metadata enrichment and filters | Enrichment and retrieval | 7, 10, 12 |
| Selective overlap and neighbor context | Chunk design | 7 |
| Bi-encoder embeddings, query/document prompts | Embedding | 8 |
| Embedding fine-tuning, adapters, query adaptor | Embedding/retrieval | 8, 11 |
| Late chunking | Embedding | 8 |
| Matryoshka embeddings | Embedding/optimization | 8, 20 |
| Named vectors and multi-vectors | Indexing/retrieval | 8, 9, 12 |
| HNSW / ANN index and `ef` tuning | Indexing | 9 |
| BM25 and TF-IDF lexical retrieval | Indexing/retrieval | 9, 12 |
| Hybrid search and RRF / `alpha` fusion | Retrieval | 12 |
| Metadata filtering and over-fetch | Retrieval | 10, 12 |
| Access control (RBAC/ABAC), tenant isolation | Serving | 10 |
| Query rewriting and multi-query expansion | Query-time | 11 |
| Query decomposition / sub-questions | Query-time | 11 |
| HyDE (hypothetical document embeddings) | Query-time | 11 |
| NER / entity extraction to filters | Query-time | 10, 11 |
| Cross-encoder reranking | Reranking | 13 |
| ColBERT late interaction / MaxSim | Retrieval | 12 |
| MMR diversity and deduplication | Selection | 13 |
| Context compression and token budgeting | Context assembly | 13, 14 |
| Prompt injection defense and delimited passages | Prompting | 14 |
| Conversation memory and context pruning | Prompting | 14 |
| Few-shot / in-context learning (retrieved examples) | Prompting | 14 |
| Sampling controls, structured output, citations | Generation | 15 |
| Router, sufficiency evaluator, iterative retrieval | Agentic RAG | 10, 16 |
| Parallel branches and synthesis | Agentic RAG | 16 |
| Self-consistency and ContextCite grounding checks | Verification | 16 |
| Retrieval metrics: Precision@k, Recall@k, MRR, nDCG | Evaluation | 17 |
| RAG triad: context relevance, groundedness, answer relevance | Evaluation | 18 |
| RAGAS: faithfulness, answer relevancy, context precision/recall | Evaluation | 18 |
| Noise sensitivity, citation and abstention tests | Evaluation | 18 |
| TruLens / LLM-as-a-judge / human feedback | Evaluation | 2, 18 |
| OpenTelemetry + Phoenix tracing, spans, logs | Observability | 19 |
| Custom evaluation sets, prompt clustering, slice analysis | Evaluation/ops | 19 |
| Scalar/binary quantization and rescoring | Optimization | 20 |
| Semantic cache | Optimization | 20 |
| Sharding and multi-tenancy | Scale | 20 |
| Self-hosting / local inference | Deployment | 20 |
| Multimodal RAG (image embeddings, patch vectors, VLM) | Retrieval/generation | 20, 15 |
| Fine-tuning for style/format/routing | Model strategy | 16 |
| Versioned index aliases, rollback, deletes/permission sync | Operations | 9, 21 |

---

## 4. Crosswalk to the `10_RAG/` course

| Course material | Build steps covered |
| --- | --- |
| `01_llm_calls_crafiting_simple_augmented_prompts.py` | 1, 14, 15 — LLM calls, message roles, augmented prompt |
| `02_vector_embeddings_rag.py` | 8 — embeddings, cosine similarity, Euclidean distance |
| `03_retrival_metrics.py` | 2, 5, 17 — retrieval precision/recall, preprocessing |
| `04_intro_weaviate_api.py` | 9, 12, 13 — Weaviate collections, filters, BM25, hybrid, rerank, named vectors |
| `05_chunking.py` | 4, 6, 7, 9 — fixed/overlap/paragraph/AsciiDoc/mixed chunking, chunk metadata, indexing |
| `06_exploring_llm_capabilities.py` | 14, 15, 20 — conversation context, temperature, top_p, top_k, repetition penalty |
| `07_prompt_engineering.py` | 14, 15 — classification, task-specific parameters, Pydantic JSON output |
| `09_tracing_rag_system.py` | 19 — OpenTelemetry spans, Phoenix tracing, RAG pipeline spans |
| Assignment 01 — Introduction to RAG systems | 2, 8, 15 — baseline retrieval and evaluation |
| Assignment 02 — Implementing retriever functions | 2, 12, 17 — BM25, semantic search, RRF, prompt generation |
| Assignment 03 — Building RAG systems with a vector database | 9, 12, 13, 17 — filters, semantic, BM25, hybrid, rerank |
| Assignment 04 — Developing a RAG-based chatbot | 10, 11, 13, 14, 15 — routing, metadata extraction, filters, context, chatbot |
| Assignment 05 — Improving the chatbot | 14, 15, 19, 21 — simplified prompts, token tracking, Phoenix tracing, logging |
| `study_docs_qa/04_embeddings_&_RAG/01_rag_full_course/module_01–05.md` | Course concepts across all steps; module 3 query parsing/HyDE/ColBERT, module 4 agentic RAG/fine-tuning, module 5 quantization/access control/multimodal |
| `study_docs_qa/04_embeddings_&_RAG/02_advanced_retrieval_for_ai_with_chroma.md` | 8, 11, 13 — query expansion, cross-encoder reranking, embedding adaptors |
| `study_docs_qa/04_embeddings_&_RAG/03_building_evaluating_advanced_rag.md` | 2, 7, 13, 18 — RAG triad, sentence-window and auto-merging retrieval, experiment tracking |
| [`rag_complete_chunk_creation_pipeline.md`](rag_complete_chunk_creation_pipeline.md) | 3–9 — ingestion, extraction, multi-signal chunking, enrichment, validation, embedding, indexing |

---

## 5. Mental model

Four jobs, kept separate:

1. **Chunking and enrichment** decide what can be retrieved.
2. **Indexing** keeps vector, keyword, and metadata views synchronized.
3. **Online retrieval** filters, searches, fuses, reranks, and selects evidence.
4. **Grounded generation and evaluation** turn evidence into cited answers and prove the
   change worked.

A change is kept only when retrieval metrics and answer metrics hold on the dev set,
latency and cost stay inside the limit, and the frozen holdout passes at release.
