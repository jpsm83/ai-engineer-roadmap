# Complete RAG Chunk Creation Pipeline

A production-oriented reference for preparing documents, creating
high-quality chunks, enriching them, validating them, and indexing them
for retrieval.

> **Scope:** This document focuses first on the offline chunk-creation
> pipeline. It also shows how the resulting chunks connect to online
> retrieval, because techniques such as query expansion and
> cross-encoder reranking happen at query time---not during chunk
> creation.

------------------------------------------------------------------------

## 1. End-to-end architecture

``` mermaid
flowchart TD
    A["Source documents<br/>PDF · DOCX · HTML · Markdown · TXT · APIs"] --> B["1. Ingestion and file detection"]
    B --> C["2. Format-aware extraction"]
    C --> D["3. Cleaning and normalization"]
    D --> E["4. Structure and layout analysis"]
    E --> F["5. Atomic content units<br/>headings · paragraphs · sentences · tables · code"]

    F --> G["6. Recursive / structural segmentation"]
    G --> H["Candidate segments"]
    H --> I["7. Semantic analysis<br/>embedding similarity / topic shifts"]
    H --> J["8. Lexical analysis<br/>keywords · entities · terminology · TF-IDF"]
    I --> K["9. Combine boundary signals"]
    J --> K
    G --> K
    K --> L["10. Boundary scoring and size constraints"]
    L --> M{"Valid chunk boundaries?"}
    M -->|No| G
    M -->|Yes| N["11. Context enrichment"]
    N --> O["12. Metadata extraction and attachment"]
    O --> P["13. Parent-child relationships"]
    P --> Q["14. Overlap and neighboring context"]
    Q --> R["15. Special-content validation"]
    R --> S["16. Chunk quality checks"]
    S --> T{"Pass quality checks?"}
    T -->|No| G
    T -->|Yes| U["17. Embedding preparation"]
    U --> V["18. Generate embeddings"]
    V --> W[("19. Vector index")]
    O --> X[("20. Keyword / BM25 index")]
    W --> Y["Chunks ready for retrieval"]
    X --> Y
```

## 2. Detailed offline pipeline

### Phase A --- Ingestion and extraction

1.  **Ingest source documents**
    -   Collect files and content from approved sources: PDFs, DOCX,
        HTML, Markdown, TXT, databases, APIs, and websites.
    -   Record source identifiers, permissions, timestamps, and version
        information.
2.  **Detect file type and choose a parser**
    -   PDF: PyMuPDF, Docling, or another layout-aware parser.
    -   DOCX: python-docx or a document extraction framework.
    -   HTML: BeautifulSoup or a readability-oriented parser.
    -   Markdown: Markdown parser.
    -   Scanned documents: OCR, with confidence tracking.
3.  **Extract content while preserving structure**
    -   Preserve headings, paragraphs, lists, page numbers, tables,
        captions, links, and code blocks.
    -   Extract tables as structured data where possible; retain their
        headers.
    -   Use OCR or vision models for scanned pages and meaningful image
        content.
    -   Keep source offsets or page references so chunks can be traced
        back to the original.
4.  **Clean and normalize**
    -   Remove repeated headers/footers, navigation, boilerplate,
        duplicate text, and extraction artifacts.
    -   Normalize whitespace and encoding.
    -   Repair hyphenation and broken line wraps where safe.
    -   Do not remove meaningful symbols, units, code formatting, or
        domain terminology.

### Phase B --- Structural, semantic, and lexical segmentation

5.  **Analyze document structure**
    -   Identify title, heading hierarchy (H1/H2/H3), sections,
        paragraphs, lists, tables, code, figures, and page boundaries.
    -   Build a document tree so every content unit retains its section
        path.
6.  **Create atomic content units**
    -   Break the extracted document into logical units such as
        sections, paragraphs, sentences, list items, table rows, and
        code blocks.
    -   Keep tightly coupled elements together---for example, a heading
        with its introductory paragraph, or a question with its answer.
7.  **Apply recursive / structural segmentation**
    -   Split oversized sections using a hierarchy of separators.
    -   A typical preference order is: section headings → paragraphs →
        sentences → words/tokens.
    -   Use character-level splitting only as a last resort.
    -   Respect a target token budget, but do not split a meaningful
        unit unnecessarily.
8.  **Analyze semantic similarity**
    -   Embed sentences or paragraphs (or use another semantic
        representation).
    -   Compare adjacent units to detect topic shifts.
    -   A sharp drop in similarity can indicate a candidate boundary.
    -   Use domain-appropriate thresholds and evaluate them on
        representative documents.
9.  **Analyze lexical and keyword relationships**
    -   Extract important terms, named entities, acronyms, and domain
        vocabulary.
    -   Compare adjacent units using lexical signals such as keyword
        overlap, TF-IDF/cosine similarity, BM25-style term relevance, or
        entity continuity.
    -   Consider synonym dictionaries and domain terminology where
        useful.
    -   Lexical matching is a segmentation signal; BM25 itself is more
        commonly used later for retrieval.
10. **Combine boundary signals**
    -   Combine structural, semantic, and lexical evidence rather than
        treating one signal as the sole decision-maker.

    -   Example conceptual score:

        `boundary_score = α × semantic_shift + β × lexical_shift + γ × structural_boundary`

    -   Define the signals consistently: a higher score should mean
        stronger evidence that a new chunk should begin.

    -   Structural boundaries can be strong hints; semantic and lexical
        signals help decide ambiguous cases.

    -   Tune weights and thresholds against retrieval evaluation, not
        intuition alone.
11. **Enforce chunk-size and boundary constraints**
    -   Set minimum and maximum token limits appropriate to the content
        and embedding model.
    -   If a candidate is too large, recursively split it at the best
        available structural or semantic boundary.
    -   If it is too small, merge it with a strongly related neighbor
        when doing so preserves meaning.
    -   Avoid merging unrelated topics merely to reach a target size.

    Typical starting ranges---not universal rules:
    -   Short factual material: 100--250 tokens.
    -   General documentation: 300--500 tokens.
    -   Technical explanations: 400--800 tokens.
    -   Complex material: 600--1,000 tokens.

### Phase C --- Context enrichment and relationships

12. **Enrich chunks with document context**

    -   Add useful context that may be missing when a chunk is viewed
        independently.
    -   Include document title, section path, topic, or a short
        contextual description.
    -   Contextual Retrieval-style enrichment may use an LLM to generate
        a concise explanation of where the chunk fits in the source
        document.
    -   Keep the original chunk text available separately from generated
        contextual text.

    Example:

    Original: \> It uses cosine similarity to compare vectors.

    Enriched representation: \> Document: RAG Architecture\
    \> Section: Vector Databases → Similarity Search\
    \> Context: This section explains how vector databases compare
    embedding representations.\
    \> Chunk: It uses cosine similarity to compare vectors.

13. **Extract and attach metadata**

    -   Useful fields include `document_id`, `chunk_id`, `parent_id`,
        `title`, `section_path`, `source`, `page`, `chunk_index`,
        `token_count`, `language`, `document_type`, `created_at`,
        `version`, and access-control attributes.
    -   Validate metadata types and required fields.
    -   Apply permission metadata so retrieval cannot expose content to
        unauthorized users.

14. **Create parent-child relationships**

    -   Create larger parent sections and smaller child chunks.
    -   Index child chunks for precise retrieval.
    -   Retain parent IDs so the system can fetch a larger section when
        a child is matched.
    -   This separates retrieval precision from the amount of context
        supplied to the LLM.

15. **Apply overlap selectively**

    -   Add a small overlap or carry forward a short contextual bridge
        when a boundary risks separating dependent information.
    -   A starting experiment might use roughly 10--15% overlap, but
        this is not a universal requirement.
    -   Prefer semantic continuity over fixed overlap.
    -   Avoid excessive overlap, which creates duplicates and wastes
        retrieval context.

16. **Handle special content explicitly**

    -   **Tables:** preserve headers, units, captions, and row/column
        relationships. Repeat headers when splitting a large table.
    -   **Code:** preserve complete logical blocks, language, file path,
        and relevant surrounding explanation.
    -   **FAQs:** keep each question with its answer.
    -   **Images:** use OCR, captions, alt text, or vision-generated
        descriptions when relevant; retain image references.
    -   **Legal/technical clauses:** preserve numbering, definitions,
        and cross-references.
    -   **Lists:** keep the list heading and enough list context to make
        items understandable.

### Phase D --- Validation, embeddings, and indexing

17. **Validate chunk quality**
    -   Is the chunk understandable when retrieved on its own?
    -   Does it contain one coherent topic or purpose?
    -   Is necessary context present?
    -   Are sentence, table, and code boundaries intact?
    -   Is it within the token budget?
    -   Is metadata complete and accurate?
    -   Is it duplicated or nearly duplicated?
    -   Does it retain source traceability and access permissions?
18. **Repair or reject weak chunks**
    -   Re-split chunks that mix unrelated topics.
    -   Merge fragments that are too dependent on neighboring text.
    -   Re-run extraction for corrupted content.
    -   Flag uncertain OCR or generated descriptions for review.
    -   Keep validation rules deterministic where possible; use an LLM
        evaluator for ambiguous cases rather than every chunk by
        default.
19. **Prepare embedding input**
    -   Decide whether to embed the original chunk, the context-enriched
        chunk, or a carefully designed combination.
    -   Keep the canonical source text separate from the embedding text.
    -   Ensure the embedding model's token limit is respected.
    -   Use the same compatible embedding model and preprocessing
        conventions for document and query vectors.
20. **Generate embeddings**
    -   Generate a vector for each indexable chunk.
    -   Store model name/version and relevant preprocessing version so
        embeddings can be reproduced.
    -   Consider domain adaptation or fine-tuning only when evaluation
        shows a need.
21. **Write indexes and records**
    -   Store vectors and chunk records in a vector database.
    -   Store searchable text in a lexical index such as BM25.
    -   Persist metadata, parent-child IDs, source references, and
        permissions.
    -   Make ingestion idempotent and support document updates/deletions
        so stale chunks do not remain searchable.
22. **Evaluate the indexing result**
    -   Test representative questions against known relevant source
        passages.
    -   Measure retrieval quality (for example Recall@K, MRR, and nDCG).
    -   Inspect failures: missing content, bad boundaries, poor
        metadata, embedding mismatch, or indexing bugs.
    -   Adjust chunking and enrichment based on evidence.

------------------------------------------------------------------------

## 3. How the three segmentation signals work together

The key idea is **multi-signal chunking**:

  -----------------------------------------------------------------------
  Signal                  What it examines        What it contributes
  ----------------------- ----------------------- -----------------------
  Structural / recursive  Headings, paragraphs,   Respects document
                          sentences, lists,       organization and safe
                          tables, code            boundaries

  Semantic                Meaning similarity      Detects topic changes
                          between adjacent units  even when vocabulary
                                                  changes

  Lexical / keyword       Shared terms, entities, Detects terminology
                          acronyms, domain        continuity and topic
                          vocabulary              changes
  -----------------------------------------------------------------------

A simplified conceptual scoring approach:

``` python
boundary_score = (
    alpha * semantic_shift
    + beta * lexical_shift
    + gamma * structural_boundary
)

if boundary_score >= boundary_threshold:
    start_new_chunk()
```

This is illustrative pseudocode, not a standard formula. In a real
implementation: - Normalize each signal to a comparable range. - Decide
whether each signal represents similarity or shift. - Give strong
structural boundaries appropriate priority. - Apply minimum/maximum
chunk-size constraints after scoring. - Tune thresholds on a labeled or
manually inspected evaluation set.

**Important distinction:** lexical matching during chunk creation is not
the same as BM25 retrieval. Keyword overlap can help decide whether
adjacent units belong together; BM25 later searches the indexed corpus
for terms relevant to a user's query.

------------------------------------------------------------------------

## 4. Advanced techniques: where they belong

Some techniques improve chunk creation; others improve retrieval after
the user asks a question. Keeping these stages separate makes the
architecture easier to reason about.

  -----------------------------------------------------------------------
  Technique               Stage                   Purpose
  ----------------------- ----------------------- -----------------------
  Recursive splitting     Chunk creation          Split at progressively
                                                  smaller structural
                                                  boundaries

  Semantic chunking       Chunk creation          Detect meaning/topic
                                                  boundaries

  Keyword/entity analysis Chunk creation          Add lexical continuity
                                                  signals

  Contextual enrichment   Chunk enrichment        Add missing
                                                  document/section
                                                  context

  Metadata enrichment     Chunk enrichment        Enable filtering,
                                                  traceability, and
                                                  routing

  Parent-child chunking   Chunk design/retrieval  Search small units but
                                                  recover larger context

  Overlap                 Chunk creation          Reduce information loss
                                                  at boundaries

  Late chunking           Embedding               Contextualize token
                                                  representations before
                                                  pooling into chunk
                                                  vectors

  Embedding               Embedding               Adapt representations
  fine-tuning/adapters                            to a domain or task

  Query expansion /       Query-time retrieval    Generate alternate
  multi-query                                     formulations of the
                                                  user's query

  HyDE                    Query-time retrieval    Generate a hypothetical
                                                  answer/document to
                                                  guide vector retrieval

  BM25                    Query-time retrieval    Retrieve by lexical
                                                  term matching

  Hybrid search           Query-time retrieval    Combine lexical and
                                                  vector retrieval

  MMR                     Query-time retrieval    Balance relevance and
                                                  diversity

  Cross-encoder reranking Query-time retrieval    Score query-candidate
                                                  pairs more precisely

  Context compression     After retrieval         Remove irrelevant
                                                  material while
                                                  retaining useful
                                                  evidence

  ColBERT / late          Retrieval               Match query and
  interaction                                     document at token-level
                                                  granularity
  -----------------------------------------------------------------------

**Cross-encoders and rerankers do not normally create chunks.** They
score candidate chunks after retrieval. Likewise, query expansion
happens after a user query exists, not during offline document chunking.

------------------------------------------------------------------------

## 5. Full RAG architecture: offline creation plus online retrieval

``` mermaid
flowchart TD
    subgraph OFFLINE["A. OFFLINE — DOCUMENT PROCESSING"]
        A["Documents"] --> B["Extract, clean, normalize"]
        B --> C["Analyze document structure"]
        C --> D["Create atomic units"]
        D --> E["Recursive / structural segmentation"]
        E --> F["Semantic similarity analysis"]
        E --> G["Keyword / entity analysis"]
        F --> H["Combine structural + semantic + lexical signals"]
        G --> H
        H --> I["Boundary scoring + size constraints"]
        I --> J["Contextual enrichment + metadata"]
        J --> K["Parent-child links + selective overlap"]
        K --> L["Quality validation"]
        L --> M["Embedding model / optional adapter"]
        M --> N[("Vector index")]
        J --> O[("BM25 / lexical index")]
    end

    subgraph ONLINE["B. ONLINE — QUERY AND RETRIEVAL"]
        Q["User query"] --> Q1["Normalize / classify query"]
        Q1 --> Q2["Query expansion / multi-query"]
        Q2 --> Q3["Optional HyDE / query transformation"]
        Q3 --> Q4["Query embedding"]
        Q4 --> V["Vector search"]
        Q2 --> BM["BM25 search"]
        N --> V
        O --> BM
        V --> FUSE["Fuse and deduplicate results"]
        BM --> FUSE
        FUSE --> MMR["Optional MMR diversity selection"]
        MMR --> CE["Cross-encoder reranking"]
        CE --> P["Fetch parent or neighboring context"]
        P --> COMP["Context compression / token-budget selection"]
        COMP --> CTX["Final evidence context"]
    end

    subgraph GENERATION["C. GENERATION"]
        Q --> PROMPT["Build prompt with query, instructions, evidence"]
        CTX --> PROMPT
        PROMPT --> LLM["LLM generation"]
        LLM --> ANSWER["Answer with source references"]
    end
```

### Online retrieval sequence explained

1.  **Normalize/classify the query:** resolve simple wording issues and
    identify filters or query type.
2.  **Query expansion:** generate alternate phrasings or sub-queries to
    improve recall.
3.  **Optional HyDE:** generate a hypothetical relevant passage and
    embed it as an additional retrieval signal.
4.  **Vector search:** retrieve semantically similar chunks.
5.  **BM25 search:** retrieve chunks with matching terms and
    terminology.
6.  **Fusion:** combine result lists, for example with Reciprocal Rank
    Fusion (RRF).
7.  **Deduplication/MMR:** remove duplicates and optionally improve
    topical diversity.
8.  **Cross-encoder reranking:** score each query--chunk pair and
    reorder candidates by relevance.
9.  **Parent/neighbor retrieval:** fetch broader context for selected
    child chunks when appropriate.
10. **Context compression:** remove irrelevant material and fit the
    evidence into the LLM context budget.
11. **Generation:** provide the query and selected evidence to the LLM,
    retaining source references for citations.

------------------------------------------------------------------------

## 6. Practical implementation order

For a technical-documentation RAG system, a sensible implementation
sequence is:

### First: reliable baseline

1.  Format-aware extraction and cleaning.
2.  Structure-aware recursive chunking.
3.  Token-size limits and boundary validation.
4.  Metadata and source traceability.
5.  Embeddings and vector indexing.
6.  A small retrieval evaluation set.

### Then: improve chunk quality

7.  Semantic boundary detection.
8.  Lexical/keyword/entity signals.
9.  Contextual enrichment.
10. Parent-child retrieval.
11. Special handling for tables, code, and FAQs.

### Then: improve retrieval

12. BM25 + vector hybrid search.
13. Query expansion where it improves recall.
14. Cross-encoder reranking.
15. MMR or other diversity controls.
16. Parent-context fetching and context compression.

### Finally: advanced optimization

17. Late chunking where the embedding model and pipeline support it.
18. Domain-specific embedding fine-tuning or adapters when evaluation
    justifies it.
19. Adaptive retrieval/routing for different query types.
20. Continuous evaluation and monitoring.

------------------------------------------------------------------------

## 7. Evaluation checklist

Use this checklist before calling the chunking pipeline
production-ready:

-   [ ] Extracted content is faithful to the source.
-   [ ] Document hierarchy and page/source references are preserved.
-   [ ] Structural, semantic, and lexical signals are considered.
-   [ ] Chunk boundaries respect logical units.
-   [ ] Chunk sizes fit the selected embedding model and retrieval task.
-   [ ] Tables, code, lists, and FAQs remain interpretable.
-   [ ] Context enrichment does not invent facts.
-   [ ] Metadata and access-control fields are correct.
-   [ ] Parent-child relationships resolve correctly.
-   [ ] Overlap is useful rather than redundant.
-   [ ] Duplicate and near-duplicate chunks are controlled.
-   [ ] Embeddings are generated from the intended text representation.
-   [ ] Vector and lexical indexes stay synchronized with source
    updates.
-   [ ] Retrieval is tested using representative questions and known
    relevant passages.
-   [ ] Failures are used to improve extraction, chunking, indexing, or
    retrieval.

## 8. The mental model

Think of the system as four separate problems:

1.  **Chunking:** decide where information should be divided.
2.  **Enrichment:** make each chunk understandable and traceable outside
    its original document.
3.  **Retrieval:** find candidate chunks relevant to a user's query.
4.  **Context assembly:** select, expand, rank, and compress evidence
    before giving it to the LLM.

The most important principle is that **chunk quality and retrieval
quality are related, but they are not the same thing**. A good chunking
strategy makes useful evidence retrievable; query-time retrieval and
reranking decide which evidence is actually passed to the model.
