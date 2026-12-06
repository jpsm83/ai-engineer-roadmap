# LangChain: Chat with Your Data — Q&A

Fast-reference notes for Harrison Chase's *LangChain: Chat with Your Data* (DeepLearning.AI).
**Document loading → splitting → embeddings and vector stores → retrieval → question answering → chat.**

---

## Part 1 — Retrieval augmented generation

**Question: Why can't a trained model answer from your files?**
It answers from its training data. Private documents, and anything it never saw, stay unknown until that text is placed in the prompt.

**Question: What is retrieval augmented generation?**
**Retrieval augmented generation (RAG)** retrieves passages from an external collection and sends them with the question, so the reply is grounded in those passages. The pipeline is (1) load sources into documents, (2) split them into chunks, (3) embed and store the vectors, (4) retrieve the chunks closest to the question, (5) generate an answer. A chatbot also keeps the conversation and rewrites a follow-up before step 4.

**Question: What does LangChain add beyond one model call?**
One interface each for documents, splitters, embeddings, vector stores, and retrievers, so changing the source or the store leaves the rest of the pipeline in place. Call the retriever and the model with `invoke`.

**Question: Where does the API key come from?**
`load_dotenv()` reads a `.env` file, and `init_chat_model` uses the provider variable, such as `OPENAI_API_KEY`. Do not hard-code the key.

---

## Part 2 — Document loading

### The Document

**Question: What does a loader return?**
A list of **Document** objects. Each has `page_content` (the text) and `metadata` (a dict, usually the source and, for a PDF, the page). You can also build one yourself: `Document(page_content=text, metadata={"source": path})`.

### Sources

**Question: How do you load a PDF?**
The loader index says community PDF loaders should no longer be used. A partner loader such as `DoclingLoader(file_path=path)` from `langchain_docling.loader` parses the file. The semantic-search guide also reads each page with `pypdf.PdfReader` and builds a `Document` whose metadata holds the path and the page number.

**Question: How do you load a web page or a folder of Markdown?**
`DoclingLoader` also parses HTML. For text you already have, including one Markdown file per path, build a `Document` per file and set `metadata["source"]` to that path.

**Question: How do you turn speech or video into documents?**
Transcribe the audio first. The transcript is the `page_content`, and the metadata names the source file. Splitting and retrieval then treat it like any other document.

---

## Part 3 — Document splitting

### Size and overlap

**Question: Why does the way you split change the answer?**
Retrieval returns a chunk, so a fact cut in half is whole in neither chunk. `chunk_size` is the target length, and `chunk_overlap` repeats the previous tail so a boundary fact still appears in one piece. The chunking guide's character example uses `1000` and `200` (about 10% to 20% overlap): raise the size when chunks lack context, and lower it when one chunk mixes topics.

**Question: How do `split_text` and `split_documents` differ?**
`split_documents` splits `Document`s, returns `Document`s, and copies each parent's metadata onto its chunks. `split_text` splits one string. `MarkdownHeaderTextSplitter.split_text` is the exception that returns section documents.

### Splitter types

**Question: When do you use one separator, and when the recursive splitter?**
A character splitter cuts on the single separator you pass. `RecursiveCharacterTextSplitter` is the start for ordinary prose: it tries paragraph breaks, then newlines, then spaces, and only then splits by character, from `langchain_text_splitters`. Set `add_start_index=True` when you need the chunk's character offset in metadata.

**Question: When should you split by tokens, or by Markdown headings?**
`RecursiveCharacterTextSplitter.from_tiktoken_encoder` measures `chunk_size` in tokens, which is what an embedding model limits and bills. `encoding_name="cl100k_base"` matches several OpenAI models, and other providers tokenize differently, so that count is approximate. `MarkdownHeaderTextSplitter(headers_to_split_on=[("#", "Header 1"), ("##", "Header 2"), ("###", "Header 3")])` stores the heading path in metadata; follow it with a size splitter when a section exceeds the target.

---

## Part 4 — Vector stores and embeddings

### Embeddings

**Question: What is an embedding?**
A numeric vector for a piece of text, so similar meanings sit near each other. `OpenAIEmbeddings` from `langchain_openai` embeds chunks and questions with `embed_query`; take the model id from that provider's current list, and use the same model for the query as for the index. Cosine similarity is the comparison the semantic-search guide names, and a store's score can be a distance, so a higher number is not always a closer match.

### The store

**Question: What is a vector store?**
A collection of those vectors plus the chunks and metadata. `InMemoryVectorStore(embeddings)` from `langchain_core.vectorstores` keeps them in the process. `Chroma` from `langchain_chroma` persists them when you pass `collection_name`, `embedding_function`, and `persist_directory`, then call `add_documents` and open that directory again instead of re-embedding.

**Question: How do you search the index?**
`similarity_search(question, k=n)` returns the `k` nearest documents. `similarity_search_with_score` also returns each score. `as_retriever(search_kwargs={"k": n})` wraps the same search as a runnable.

**Question: Where does plain similarity search fall short?**
It can return near-duplicate chunks and crowd out a second passage. It also does not apply metadata by itself: naming a file in the question still searches the whole index unless you pass a filter that store supports.

---

## Part 5 — Retrieval

### Retrievers

**Question: What is a retriever?**
The object that, at query time, returns the documents to pass onward. A vector store is not itself a runnable. `as_retriever()` is, and `invoke(question)` runs it. `search_type` is `"similarity"` (the default), `"mmr"`, or `"similarity_score_threshold"`.

**Question: What is maximum marginal relevance?**
A search that keeps hits relevant and different from each other. `max_marginal_relevance_search` takes a larger `fetch_k` candidate set, then returns `k` chunks that add new information. `lambda_mult` closer to `1` favors relevance, and closer to `0` favors diversity. The retriever form is `as_retriever(search_type="mmr")`.

**Question: How do you limit retrieval to one source?**
Pass the metadata filter that store's search accepts, on fields the loader wrote, such as source or page. Only matching chunks are eligible.

**Question: What is a self-query retriever?**
A retriever that asks the model to split the question into a search string and a metadata filter, then runs that search. `SelfQueryRetriever.from_llm` in `langchain_classic.retrievers.self_query.base` takes the model, the store, a content description, and one `AttributeInfo` (`name`, `description`, `type`) from `langchain_classic.chains.query_constructor.schema` per metadata field. When you already know the constraint, pass that store's metadata filter on the search yourself.

**Question: What is contextual compression, and what does it cost?**
After a broad retrieval, a reranker keeps the passages that bear on the question, which costs an extra scoring pass. `ContextualCompressionRetriever` in `langchain-classic` takes a `base_retriever` and a `base_compressor` such as a cross-encoder reranker; pair it with MMR when the short hits are still near-duplicates. The older compressor was an LLM extractor.

**Question: Does every retriever have to be a vector store?**
A retriever only has to accept a query and return documents. Keyword search and other external sources fit the same `invoke` shape.

---

## Part 6 — Question answering

### One pass

**Question: How do you answer from the retrieved chunks?**
Build a `ChatPromptTemplate` with `{context}` and `{question}`, tell the model to answer from the context and to say when it is silent, and run `prompt | model | StrOutputParser()` with `init_chat_model(..., temperature=0)`. Join the retrieved `page_content` into `context`, and keep each document's `metadata` when you need the source. The older helper was `RetrievalQA`, which read `query` and returned `result`.

**Question: What do stuff, map-reduce, and refine change?**
**Stuff** puts every chunk in one prompt: one call, and it fails past the context window. **Map-reduce** answers per chunk with `batch`, then merges, so a long retrieval can still run; a fact that exists only across two chunks can be missed. **Refine** answers from the first chunk, then updates that answer with each next chunk. Those were `chain_type` values on the older QA chain.

---

## Part 7 — Chat

### Follow-up questions

**Question: Why does a follow-up search the wrong chunks?**
The vector store has no memory. A follow-up that says "those" and never restates the topic is embedded as written.

**Question: How do you make a follow-up stand alone?**
Rewrite the prior turns plus the new question into one standalone question with a prompt and `init_chat_model`, retrieve with that question, then answer. `create_agent` with `checkpointer=InMemorySaver()` and a stable `thread_id` stores the turns. The older chain was `ConversationalRetrievalChain`.

**Question: How do you keep history outside the agent?**
Pass the prior messages in yourself and append the new user message and the answer after the reply. Keep the retrieved documents when you want to show sources, and keep the rewritten question when you want to show what was searched. You can swap in an MMR, filtered, or compression retriever without changing the answer prompt.

**Question: When should you use a one-pass chain, and when a conversational one?**
Use one retrieve-then-answer call when the question stands alone. Rewrite, then retrieve, then answer when the next question depends on earlier turns. Add MMR, a metadata filter, or a reranker when similarity search returns duplicates or the wrong source.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| RAG | Retrieve passages and generate an answer from them |
| Document | `page_content` plus `metadata` |
| `DoclingLoader` | Partner loader for PDF and HTML; `file_path` is the source |
| `chunk_size` | Target chunk length, in characters or tokens |
| `chunk_overlap` | Repeated tail so a boundary fact stays in one chunk |
| `split_documents` | Splits documents and copies parent metadata |
| `RecursiveCharacterTextSplitter` | Default splitter; paragraphs, then newlines, then spaces |
| `from_tiktoken_encoder` | Same splitter, measured in tokens |
| `MarkdownHeaderTextSplitter` | Splits on headings and stores the heading path |
| Embedding | Vector of meaning; the query uses the same model as the index |
| `embed_query` | Embeds one string |
| `InMemoryVectorStore` | In-process store |
| Chroma | Persistent store; `embedding_function` and `persist_directory` |
| `similarity_search` | Returns the `k` nearest documents |
| Retriever | `as_retriever()` then `invoke` |
| MMR | From `fetch_k` candidates, keep `k` that add new information |
| Metadata filter | Limits search to chunks whose metadata matches |
| Self-query | Model writes the search string and the metadata filter |
| Contextual compression | Reranks a broad retrieval down to the relevant passages |
| Stuff | All chunks in one prompt |
| Map-reduce | An answer per chunk, then a merge |
| Refine | Updates one running answer with each next chunk |
| Standalone question | History plus the follow-up, rewritten before retrieval |
| `thread_id` | Identifies one conversation on the checkpointer |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
