# LangChain: Chat with Your Data — Q&A

---

## Part 1 — Introduction

### Retrieval augmented generation

**Question: Why can't a trained LLM answer from your own files?**
It answers from its training data. Private documents, and anything published after the cutoff, stay unknown until that text is placed in the prompt.

**Question: What is retrieval augmented generation (RAG)?**
An application that **retrieves** passages from an external dataset and sends them to the LLM with the question, so the reply is grounded in those passages. The pipeline is (1) **load** sources into documents, (2) **split** them into chunks, (3) **embed** and store the vectors, (4) **retrieve** the chunks closest to the question, (5) **generate** an answer. A chatbot adds memory and rewrites follow-ups before step 4.

**Question: What does LangChain add beyond one model call?**
One interface each for documents, splitters, embeddings, vector stores, retrievers, and chains, so changing the source or the store leaves the rest of the pipeline in place. These scripts split that interface across `langchain_core` (`Document`, `PromptTemplate`, `BaseRetriever`, `InMemoryVectorStore`), `langchain_text_splitters`, `langchain_openai` (`ChatOpenAI`, `OpenAIEmbeddings`), `langchain_chroma` (`Chroma`), `langchain_classic` (the QA and chat chains, self-query, compression, `BaseMemory`), and `langchain_pymupdf4llm` (`PyMuPDF4LLMLoader`). Every chain and retriever is called with `invoke`.

**Question: Where do the scripts read the API key?**
`load_dotenv(find_dotenv())` walks up to the repository-root `.env` and loads `OPENAI_API_KEY`. `01` and `02` construct `OpenAI()`, which reads that key. `03` through `06` also set `openai.api_key` from the environment. Chat and embedding calls go through `ChatOpenAI` and `OpenAIEmbeddings`.

---

## Part 2 — Document loading

### The Document

**Question: What does a document loader return?**
A list of **Document** objects from `langchain_core.documents`. Each has `page_content` (the text) and `metadata` (a dict, usually `source` and, for a PDF, the page). Later lessons split and retrieve that same object. You can also build one by hand: `Document(page_content=text, metadata={"source": path})`.

### Loaders

**Question: How do you load a PDF?**
`PyMuPDF4LLMLoader(path).load()` from `langchain_pymupdf4llm` returns one Markdown Document per page. `page_content` is that page's text. `metadata` holds the file path and the page number.

**Question: How do you load a web page or a Notion Markdown export?**
A page is fetched with `requests.get(url)`. `BeautifulSoup(response.text, "html.parser").get_text()` drops the tags, and that string becomes `page_content` with `metadata={"source": url}`. A Notion export is every `*.md` under the folder: `Path(directory).glob("**/*.md")`, then one Document per file whose `page_content` is `path.read_text(encoding="utf-8")` and whose `source` is `str(path)`.

**Question: How do you turn a YouTube video into documents?**
`yt_dlp.YoutubeDL` downloads the audio as `.m4a` (`format` `"bestaudio[ext=m4a]/bestaudio"`, `outtmpl` under a save directory). Each file is sent to `client.audio.transcriptions.create(model="whisper-1", file=audio_file)`, and `transcript.text` becomes a Document whose `metadata["source"]` is the audio path.

---

## Part 3 — Document splitting

### Chunk size and overlap

**Question: Why does the way you split change the answer?**
Retrieval returns a chunk, so a fact cut in half is whole in neither chunk. Split after loading and before the vector store, on boundaries that keep one idea together. `chunk_size` is the target length and `chunk_overlap` repeats that many characters at the start of the next chunk, so a fact on the cut survives. The lecture index uses `1500` / `150`. The page demo and the chatbot use `1000` / `150`.

**Question: How do `split_text` and `split_documents` differ?**
On the character, recursive, and token splitters, `split_text` splits one string and returns a list of strings. `split_documents` splits Documents, returns Documents, and copies each parent's metadata onto its chunks. `length_function=len` is the character count those splitters measure against.

### Splitter types

**Question: How does `CharacterTextSplitter` decide where to cut?**
It splits on one `separator`, imported with the other splitters from `langchain_text_splitters`. With none passed, that separator is a blank line (`"\n\n"`). Pieces stay near `chunk_size` when that separator occurs often enough. If it never occurs, the string stays one chunk even past `chunk_size`. `separator=" "` cuts on spaces, and the lecture-page splitter uses `separator="\n"`.

**Question: How does `RecursiveCharacterTextSplitter` split?**
It tries separators in order and uses the next only while a piece is still too long. With no `separators` argument the order is `["\n\n", "\n", " ", ""]`. `""` splits character by character last, so a paragraph break wins over a mid-sentence cut. A regex separator needs `is_separator_regex=True`: `r"\. "` keeps the period on the next chunk, and the lookbehind `r"(?<=\. )"` leaves the period on the sentence it ended. This is the splitter that builds the lecture index.

**Question: When should you split by tokens, or by Markdown headings?**
`TokenTextSplitter(chunk_size, chunk_overlap)` counts **tokens** (via `tiktoken`), which is how a context window is measured. `chunk_size=1` is one token per piece. `MarkdownHeaderTextSplitter(headers_to_split_on=[("#", "Header 1"), ("##", "Header 2"), ("###", "Header 3")])` cuts on those headings. Its `split_text` returns Documents, one per section, with the heading path in metadata under those keys. Omit a level (only H1 and H2) and a `###` heading stays inside its parent section.

---

## Part 4 — Vector stores and embeddings

### Embeddings and Chroma

**Question: What is an embedding?**
A numeric vector for a piece of text, so similar meanings sit near each other. `OpenAIEmbeddings()` from `langchain_openai` embeds both chunks and questions. `embed_query(text)` embeds one string. Compare two vectors with `np.dot`. A higher **dot product** means more similar. The query must use the same model as the index, or the distances are meaningless.

**Question: What is a vector store, and why does this folder use Chroma?**
A database of those vectors plus the chunks and metadata. Embed the question and take the nearest chunks. **Chroma** (`langchain_chroma`) is the local store on disk. `shutil.rmtree` deletes `docs/chroma` before a rebuild so the new index does not mix with an old one. Later lessons open that folder and skip embedding the lectures again.

**Question: How do you build, reload, and search a Chroma index?**
`Chroma.from_documents(documents=splits, embedding=embedding, persist_directory=directory)` embeds the chunks and writes the index. Passing `persist_directory` is the write. Reload with `Chroma(persist_directory=directory, embedding_function=embedding)`. `similarity_search(question, k=n)` returns the `k` nearest Documents. The index splitter is `RecursiveCharacterTextSplitter(chunk_size=1500, chunk_overlap=150)`.

### Failure modes

**Question: Where does plain similarity search fall short?**
It has no **diversity** term, so duplicate chunks — the same file indexed twice — come back side by side and crowd out a second passage. It has no **metadata** term. Naming one file in the question still returns other files, because one embedding of the whole question tracks the topic and never applies the `source` or `page` the loader stored.

---

## Part 5 — Retrieval

### Maximum marginal relevance

**Question: What is a retriever?**
The object that, at query time, returns the splits to pass onward. `vectordb.as_retriever()` wraps the store, and `invoke(question)` runs it. `search_type` is `"similarity"` or `"mmr"`. `search_kwargs` such as `{"k": 4}` sets how many chunks return.

**Question: What is maximum marginal relevance (MMR)?**
A search that keeps hits relevant and different from each other. `max_marginal_relevance_search(question, k, fetch_k)` (1) queries the store, (2) takes the `fetch_k` nearest chunks by similarity, (3) returns `k` of them that add new information. The retriever form is `as_retriever(search_type="mmr")`.

### Metadata, self-query, and compression

**Question: How do you limit retrieval to one source by hand?**
Pass a metadata `filter`, for example `similarity_search(question, k=3, filter={"source": path})`. Only matching chunks are eligible. `source` and `page` are the fields the PDF loader wrote.

**Question: What is a self-query retriever?**
An LLM splits the question into a **query string** (what gets embedded) and a **metadata filter** (a constraint such as which file). `SelfQueryRetriever.from_llm(llm, store, document_content_description, metadata_field_info, structured_query_translator=ChromaTranslator(), verbose=True)` from `langchain_classic` then runs with `invoke(question)`. Each field is an `AttributeInfo(name, description, type)`. The model reads those strings, so the description should list the allowed values, and `verbose=True` prints the inferred query and filter. `lark` parses that filter. This lesson uses `ChatOpenAI(model="gpt-5-nano")`.

**Question: What does `ChromaTranslator` do?**
It is a local `Visitor` the retriever calls after the model answers. The model never sees it. `AND` / `OR` become `{"$and": [...]}` / `{"$or": [...]}`, and a comparison becomes `{field: {"$eq": value}}` (same shape for `ne`, `gt`, `gte`, `lt`, `lte`). `visit_structured_query` returns the text to embed plus `{"filter": ...}`, or an empty dict when there is no filter, so the search is similarity only.

**Question: What is contextual compression, and what does it cost?**
After retrieval, an LLM keeps only the sentences that bear on the question. `LLMChainExtractor.from_llm(llm)` extracts. `ContextualCompressionRetriever(base_compressor=compressor, base_retriever=retriever)` retrieves, then extracts, and you run it with `invoke(question)`. Extra model calls are the cost. Pair it with MMR (`as_retriever(search_type="mmr")`), or the short hits can still be near-duplicates.

**Question: Which retrievers skip the vector store?**
Both are local `BaseRetriever` subclasses called with `invoke`. `SVMRetriever.from_texts(texts, embeddings)` embeds the corpus once, fits a linear SVM that treats the query as class `1` and every chunk as class `0`, and returns the `k` rows (default `4`) that `decision_function` ranks highest. `TFIDFRetriever.from_texts(texts)` fits a `TfidfVectorizer` on the chunks and ranks the query by cosine similarity, with no embedding model.

---

## Part 6 — Question answering

### RetrievalQA

**Question: Which chat model do the QA and chat scripts use?**
Before 2028-01-01, `llm_model` is `gpt-5-nano`. On or after that date it is `gpt-6-luna`. `ChatOpenAI(model_name=llm_model)` from `langchain_openai` is the model `RetrievalQA` calls. The retrieval lesson hardcodes `ChatOpenAI(model="gpt-5-nano")`. `gpt-5-nano` accepts only the default temperature, `1`.

**Question: How do you answer from the retrieved chunks?**
`RetrievalQA.from_chain_type(llm, retriever=vectordb.as_retriever())` from `langchain_classic.chains` retrieves, then sends the chunks and the question to the model in one shot. `chain_type` is omitted, so this is the default `"stuff"` chain. Invoke with `{"query": question}` and read `result["result"]`. With no stored history, a follow-up that says "those prerequisites" and never restates the topic is searched as written and answers a different topic.

**Question: How do you fix the answer format and keep the evidence?**
Pass a `PromptTemplate` whose slots are `{context}` and `{question}`. Build it with `PromptTemplate.from_template(template)`, or with `PromptTemplate(input_variables=["context", "question"], template=template)`, and pass it as `chain_type_kwargs={"prompt": prompt}`. Tell the model to use the context, to say it does not know when the context is silent, to stay within three sentences, and to end with a phrase you specify (`"thanks for asking!"`). `return_source_documents=True` puts the chunks at `result["source_documents"]`.

### Chain types

**Question: What do `stuff`, `map_reduce`, and `refine` change?**
`stuff` (the default) puts every chunk in one prompt: one call, and it fails past the context window. `map_reduce` answers per chunk, then merges, so a long retrieval can still run. It is slower and misses a fact that exists only across two chunks. `refine` answers from the first chunk, then updates that answer with each next chunk, carrying information across chunks in sequential calls. Set `chain_type` to `"map_reduce"` or `"refine"` on `from_chain_type`.

---

## Part 7 — Chat

### Memory and conversational retrieval

**Question: What does `ConversationalRetrievalChain` add for follow-up questions?**
It condenses chat history plus the new question into a **standalone question**, searches that question, and asks it in the answer prompt. The vector store has no memory, so a bare follow-up matches the wrong chunks. A local `ConversationBufferMemory(BaseMemory)` with `memory_key="chat_history"` and `return_messages=True` stores turns as `HumanMessage` and `AIMessage` under `chat_history`. Build with `ConversationalRetrievalChain.from_llm(llm, retriever=retriever, memory=memory)`, call `invoke({"question": question})`, and read `result["answer"]`.

**Question: How does that memory class save and load a turn?**
`load_memory_variables` returns `{memory_key: buffer}` before the prompt is built. With `return_messages=True`, `buffer` is the message list. Otherwise `get_buffer_string` flattens it with the human and AI prefixes. `save_context` takes the new question (the input that is not a memory variable) and the single output, and appends one `HumanMessage` and one `AIMessage`. `clear` drops the list.

**Question: How do you keep memory outside the chain, and what else can you swap?**
Leave `memory` off the chain and pass `chat_history` as a list of `(question, answer)` pairs on each `invoke`, then append the new pair after the reply. `return_source_documents=True` adds the chunks. `return_generated_question=True` exposes the standalone question at `result["generated_question"]`. You can replace the condense prompt, and pass an MMR, self-query, or compression retriever. The pieces stay independent.

**Question: How is the end-to-end chatbot assembled?**
`load_db(file, chain_type, k)` loads the PDF with `PyMuPDF4LLMLoader`, splits with `RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)`, embeds into `InMemoryVectorStore.from_documents`, and retrieves with `as_retriever(search_type="similarity", search_kwargs={"k": k})`. It returns a `ConversationalRetrievalChain` for that `chain_type` (`"stuff"`, `"map_reduce"`, or `"refine"`). The caller passes `chat_history` on each `invoke`. `InMemoryVectorStore` holds this file's vectors in the process. The lecture Chroma index stays a separate store.

**Question: What does the chat UI keep outside the chain?**
The Panel app `ChatWithYourData_Bot` holds `chat_history` as `(question, answer)` pairs and sends that list on every `invoke`. It shows `generated_question` and `source_documents` on their own panes, and loading another PDF rebuilds the in-memory store and clears that history. `dashboard.show()` starts the local server. `load_db` builds its model with `temperature=0`, and `gpt-5-nano` accepts only `1`, so a question in that UI fails until the argument is `1` or omitted.

---

## Part 8 — Conclusion

### Choosing the chain

**Question: When should you use a one-pass chain, and when a conversational one?**
Use `RetrievalQA` for a single question: retrieve, then generate. The input key is `query` and the answer is `result`. Use `ConversationalRetrievalChain` when the next question depends on earlier turns: condense, retrieve, then generate. The input key is `question` and the answer is `answer`. Add MMR, a metadata filter, self-query, or compression when similarity search returns duplicates or the wrong source.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| RAG | Retrieve external passages and generate an answer from them |
| Document | `page_content` plus `metadata`; the unit every loader returns |
| `PyMuPDF4LLMLoader` | One Markdown Document per PDF page; metadata is the path and page |
| `requests` + BeautifulSoup | Fetch a URL and take `get_text()` as `page_content` |
| `Path.glob` | One Document per Markdown file; `source` is the file path |
| `yt_dlp` + `whisper-1` | Download audio, transcribe it, one Document per file |
| `chunk_size` | Target length, via `length_function` (default `len`) |
| `chunk_overlap` | Characters repeated at the start of the next chunk |
| `split_text` | Character, recursive, and token splitters return a list of strings |
| `split_documents` | Splits Documents and copies parent metadata onto each chunk |
| `CharacterTextSplitter` | One separator, default `"\n\n"`; no match leaves one chunk |
| `RecursiveCharacterTextSplitter` | Tries `["\n\n", "\n", " ", ""]` in order; used for the lecture index |
| `TokenTextSplitter` | Splits on token count (`tiktoken`) to fit a context window |
| `MarkdownHeaderTextSplitter` | Splits on headings; `split_text` returns section Documents |
| Embedding | Vector of meaning; a higher dot product means closer text |
| `OpenAIEmbeddings` | `embed_query` for one string; same model for chunks and queries |
| Vector store | Vectors plus chunks and metadata, searched by nearest neighbor |
| Chroma | Local store; `from_documents` writes `persist_directory` |
| `similarity_search` | Returns the `k` nearest Documents |
| Retriever | Query in, documents out; `as_retriever()` then `invoke` |
| MMR | From the `fetch_k` nearest chunks, return `k` that add new information |
| Metadata filter | `similarity_search(..., filter={"source": path})` |
| `SelfQueryRetriever` | LLM writes the vector query and the metadata filter |
| `AttributeInfo` | Name, description, and type of one metadata field; the LLM reads it |
| `ChromaTranslator` | Local visitor; turns the self-query filter into a Chroma `where` dict |
| Contextual compression | Keeps query-relevant sentences; costs extra model calls |
| `LLMChainExtractor` | Compressor inside `ContextualCompressionRetriever` |
| `SVMRetriever` | Local retriever; linear SVM of the query against chunk embeddings |
| `TFIDFRetriever` | Local retriever; TF-IDF cosine similarity, no embedding call |
| `RetrievalQA` | One-pass retrieve-then-answer; input `query`, output `result` |
| Stuff | Default `chain_type`; all chunks go into one prompt |
| Map-reduce | Answer per chunk, then merge; misses facts split across chunks |
| Refine | Updates one running answer with each next chunk |
| `ConversationBufferMemory` | Local `BaseMemory`; messages under `chat_history` |
| `ConversationalRetrievalChain` | Condenses a follow-up, retrieves, answers; input `question` |
| Standalone question | History plus the follow-up; stored at `generated_question` |
| `InMemoryVectorStore` | In-process store `load_db` builds for one PDF |
| `gpt-5-nano` | Chat model before 2028-01-01; temperature must be `1` |
