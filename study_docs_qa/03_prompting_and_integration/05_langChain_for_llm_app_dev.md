# LangChain for LLM Application Development — Q&A

---

## Part 1 — Introduction

### LangChain

**Question: What is LangChain?**
An open-source framework for building **LLM applications** in Python and JavaScript/TypeScript. It is built for **composition**: small pieces you combine into an app.

**Question: What two values does LangChain provide?**
**Modular components** you can use alone (models, prompts, indexes, memory), and **use cases** — prebuilt ways to combine those pieces into chains and agents.

**Question: Which components does the course cover?**
**Models** (LLMs, chat models, embeddings), **prompts** (templates and parsers), **indexes** (load your data), **memory**, **chains** (fixed sequences of calls), and **agents** (the model chooses tools).

---

## Part 2 — Models, prompts and parsers

### Models

**Question: Why wrap an LLM in LangChain instead of calling the provider API directly?**
Direct calls work for one prompt. LangChain adds reusable **prompt templates**, a common model interface so you can switch providers, and **output parsers** so code receives structured data instead of a raw string.

**Question: How do you call a chat model in LangChain?**
`ChatOpenAI(model="gpt-5-nano", temperature=1)` from `langchain_openai` builds a chat model. Pass a list of messages with `chat.invoke(messages)` and read `response.content`. Load `OPENAI_API_KEY` from the environment (`python-dotenv`); do not hard-code it. The model object is not callable — `chat(...)` raises `TypeError`. The same file's direct call is `client.chat.completions.create`. `gpt-5-nano` only accepts temperature `1`. `06_agents.py` uses `gpt-4o-mini` at `temperature=1`.

**Question: What does `temperature` control?**
Sampling randomness. On models that allow it, `0` is the stable setting for extraction, routing, and eval, and a higher value varies the wording. These scripts pass `temperature=1` because `gpt-5-nano` rejects any other value. `03_chains.py` sets `temperature=0.9` on the review chain.

### Prompt templates

**Question: What is a prompt template?**
A reusable string with `{variables}` that you fill at run time. `ChatPromptTemplate.from_template(template)` builds one; `format_messages(...)` substitutes the variables and returns chat messages.

**Question: Why use a template instead of an f-string?**
The same instructions can run on many inputs and models without rewriting the prompt. Templates also pair with parsers: you inject format instructions as another variable rather than editing the text by hand.

**Question: What is the order of creation and execution for a LangChain prompt?**
Create objects first, then run them: (1) `chat = ChatOpenAI(model=..., temperature=...)`, (2) write a template string with `{placeholders}`, (3) `ChatPromptTemplate.from_template(template)`, (4) `messages = prompt.format_messages(...)` to fill placeholders, (5) `response = chat.invoke(messages)`, (6) read `response.content` (a string). For structured output, also (7) define `ResponseSchema(name, description)` fields, (8) `StructuredOutputParser.from_response_schemas(...)`, (9) put `parser.get_format_instructions()` into the template as `{format_instructions}`, (10) `parser.parse(response.content)` to get a `dict`.

### Output parsers

**Question: What is an output parser?**
A component that turns the model's **text** into a Python object. Language models emit strings; parsers let the rest of the program use a `dict` (or other type) instead of scraping the reply.

**Question: How do you parse a structured JSON reply?**
(1) Define one `ResponseSchema(name, description)` per field. (2) `StructuredOutputParser.from_response_schemas(...)`. (3) Put `parser.get_format_instructions()` into the prompt. (4) Call the model, then `parser.parse(response.content)` to get a `dict`.

**Question: Why can you not treat the raw completion as a dictionary?**
The completion is a string. Indexing it as `response.content["field"]` fails until you parse it.

---

## Part 3 — Memory

### Why memory exists

**Question: Are LLM API calls stateful?**
No. Each call sees only the messages you send. **Memory** stores prior turns and injects them into the next prompt so a chatbot can refer to earlier facts.

### Save and load pattern

**Question: What is the shared save-and-load pattern for LangChain memory?**
Every memory type uses the same two methods. `save_context({"input": user_text}, {"output": model_text})` appends one Human/AI turn. `load_memory_variables({})` returns a dict (usually `{"history": "..."}`) that the next prompt can insert.

**Question: What does `save_context` store internally?**
It extracts the user string from `inputs["input"]` and the model string from `outputs["output"]`, then appends a `HumanMessage` and an `AIMessage` to `chat_memory`. Classes that prune or summarize do that extra work *after* this append.

**Question: What is the difference between `memory.buffer` and `load_memory_variables({})`?**
`buffer` is the current history as a string (or as messages if `return_messages=True`). `load_memory_variables({})` wraps that value in the dict the chain expects, keyed by `memory_key` (default `"history"`). They show the same content; the dict is what the prompt template consumes.

**Question: How does `ConversationChain` use this pattern on each turn?**
(1) `load_memory_variables({})` fills `{history}` in the default prompt. (2) The chain calls the model with `{history}` plus the new `{input}`. (3) It then `save_context`s that input and the model's reply. You do not call `save_context` yourself when the chain owns the memory.

**Question: How do you write a turn by hand without calling the model?**
Call `memory.save_context({"input": "Hi"}, {"output": "What's up"})` as many times as you need, then inspect with `print(memory.buffer)` or `memory.load_memory_variables({})`. This is how you seed or test memory without an API call.

**Question: How do you attach memory to a conversation?**
`conversation = ConversationChain(llm=llm, memory=memory, verbose=True)` from `langchain_classic`. The memory classes live in `langchain_classic.memory`. Swap the memory object to change how history is kept; the chain API stays the same. The scripts advance a turn with `conversation.predict(input=...)`. `verbose=True` prints the filled prompt (including current `history`) — it does not print `predict()`'s return value.

**Question: Where does stored history appear in the prompt?**
In the default template: `Current conversation:\n{history}\nHuman: {input}\nAI:`. Empty memory leaves `{history}` blank; after `save_context` or a `predict` turn, `{history}` is the formatted `Human:` / `AI:` transcript (or a summary, depending on the memory class).

### ConversationBufferMemory

**Question: What does `ConversationBufferMemory` store?**
The **full** transcript, untrimmed. `memory = ConversationBufferMemory()`; after each save, `memory.buffer` grows by one `Human:` / `AI:` pair. It is simple and accurate, but it grows until it hits the model's **context window**.

**Question: When should you use `ConversationBufferMemory`?**
Short chats where every prior fact must stay available (names, earlier answers). Do not use it for long sessions: token cost and context overflow grow with every turn.

**Question: How do you inspect a buffer memory?**
`print(memory.buffer)` for the raw string, or `memory.load_memory_variables({})` for `{"history": "..."}`. Both include every saved turn in order.

### ConversationBufferWindowMemory

**Question: What does `ConversationBufferWindowMemory` keep?**
Only the last **`k` exchanges** (one exchange = one Human plus one AI message). `ConversationBufferWindowMemory(k=1)` keeps a single turn; older turns are dropped from what `load_memory_variables` returns.

**Question: When should you use `ConversationBufferWindowMemory`?**
When only recent context matters (follow-up questions, the last instruction). A small `k` caps prompt size, but the model forgets facts that slid out of the window (e.g., a name said two turns ago if `k=1`).

**Question: How does `k` map onto stored messages?**
The window is `k * 2` messages (human and AI per turn). `k=1` after two saves keeps only the second pair; `load_memory_variables({})["history"]` no longer contains the first `Hi` / `What's up`.

### ConversationTokenBufferMemory

**Question: What does `ConversationTokenBufferMemory` keep?**
Recent messages whose total **token count** stays at or under `max_token_limit`. Construct it as `ConversationTokenBufferMemory(llm=llm, max_token_limit=50)`. It needs `llm` so it can count tokens with that model's tokenizer (`tiktoken` for OpenAI chat models).

**Question: When should you use `ConversationTokenBufferMemory`?**
When the limit you care about is the **context window in tokens**, not the number of turns. Long turns get dropped sooner than short ones; unlike a window of `k`, two brief exchanges may fit where one long exchange does not.

**Question: How does token pruning work?**
`save_context` appends the new turn, then while `llm.get_num_tokens_from_messages(buffer)` exceeds `max_token_limit` it `pop(0)`s the oldest message. `load_memory_variables({})` then returns only what still fits.

### ConversationSummaryMemory

**Question: What does `ConversationSummaryMemory` store?**
A running **summary string**, not the raw transcript. `ConversationSummaryMemory(llm=llm)` calls the LLM after every `save_context` to fold the latest Human/AI pair into `buffer`. `load_memory_variables({})` returns `{"history": "<summary>"}`.

**Question: When should you use `ConversationSummaryMemory`?**
Long conversations where you need the gist of everything said but cannot afford the full transcript. You pay an extra LLM call per turn, and fine detail (exact wording, a name said once) can be lost in the summary.

**Question: How does `ConversationSummaryBufferMemory` differ from `ConversationSummaryMemory`?**
**Summary buffer** keeps recent raw turns until `max_token_limit`, then summarizes only the pruned prefix into `moving_summary_buffer` and prepends that summary to the remaining messages. **Summary memory** summarizes every turn and never injects the raw transcript. Use `ConversationSummaryBufferMemory(llm=llm, max_token_limit=n)` when you need both a compressed past and the latest wording.

**Question: What other memory backends does the course mention?**
**Vector-store memory** retrieves the most relevant past spans by embedding similarity. **Entity memory** uses an LLM to track facts about named entities. You can also persist conversation state in a key-value store or SQL.

---

## Part 4 — Chains

### LLMChain and sequential chains

**Question: What is a chain?**
A sequence of calls to components (LLMs, prompts, other chains). The basic unit is `LLMChain(llm=..., prompt=...)` from `langchain_classic.chains`: fill the template, call the model, return the text. The scripts execute it with `chain.run(...)`.

**Question: What is `SimpleSequentialChain`?**
A pipeline where each step has **one** input and **one** output, and the output of step `n` is the input of step `n+1`. `SimpleSequentialChain(chains=[chain_one, chain_two], verbose=True)` runs them in order.

**Question: What is `SequentialChain`?**
A pipeline with **named** inputs and outputs. Each `LLMChain` sets `output_key`; later steps read those keys. `SequentialChain(..., input_variables=[...], output_variables=[...])` can fan one input into several chains and keep every intermediate field.

**Question: When do you use `verbose=True`?**
When you need to see the formatted prompt and intermediate outputs. It is the first debugging switch for chains.

### Router chains

**Question: What is a router chain?**
A chain that **selects** which specialist chain should handle the input. `MultiPromptChain` holds `destination_chains` (one `LLMChain` per prompt), a `default_chain` for unmatched input, and an `LLMRouterChain` that picks the destination.

**Question: How does the router decide?**
`LLMRouterChain` uses a prompt (`MULTI_PROMPT_ROUTER_TEMPLATE`) that lists each destination **name** and **description**. The model returns JSON `{"destination": ..., "next_inputs": ...}`; `RouterOutputParser` reads it. `destination` must be a known name or `"DEFAULT"`.

---

## Part 5 — Question answering over documents

### Embeddings and retrieval

**Question: How do you answer questions over your own data?**
Combine retrieval with an LLM: load documents, embed them, store vectors, retrieve the chunks most similar to the question, then ask the model to answer using those chunks.

**Question: What is an embedding?**
A numeric **vector** that captures meaning. Texts with similar content have similar vectors, so you can rank documents by similarity to a query vector instead of by keyword overlap.

**Question: What is the retrieval pipeline in this course?**
(1) Load files with the local `CSVLoader`. (2) Embed each document (`OpenAIEmbeddings`). (3) Store vectors (`InMemoryVectorStore.from_documents`). (4) Embed the query. (5) `similarity_search(query)` (or `as_retriever()`). (6) Pass the hits plus the question to the LLM.

**Question: What does `VectorstoreIndexCreator` do?**
A shortcut that builds the vector store from loaders: `VectorstoreIndexCreator(vectorstore_cls=InMemoryVectorStore).from_loaders([loader])`, then `index.query(query)`.

**Question: What is `RetrievalQA`?**
A chain from `langchain_classic.chains` that runs retriever then LLM: `RetrievalQA.from_chain_type(llm=..., chain_type="stuff", retriever=..., verbose=True)`. The retriever supplies documents; the chain type decides how they are packed into prompts. The scripts call it with `qa_stuff.run(query)`.

### Chain types

**Question: What does `chain_type="stuff"` do?**
It **stuffs** every retrieved document into one prompt. One LLM call sees all the evidence together. It fails when the combined text exceeds the context window.

**Question: What is map-reduce over documents?**
Call the LLM on **each** chunk with the question, then call it again to combine those answers. It scales to many documents at the cost of more calls.

**Question: What is refine?**
Answer from the first document, then **update** that answer with each next document in sequence. It is sequential and slower, but it can incorporate a long corpus piece by piece.

**Question: What is map-rerank?**
Score an answer from each chunk, then keep the **highest-scoring** one. There is no merge across chunks, so it prefers a single strong passage.

---

## Part 6 — Evaluation

### Example generation

**Question: How do you build an eval set for a Q&A chain?**
Write a few `{query, answer}` examples by hand from the documents, and/or generate more with `QAGenerateChain.from_llm(...)`, which proposes question–answer pairs from each document. Combine both lists.

### Manual evaluation

**Question: How do you inspect what a chain actually sent to the model?**
Call `set_debug(True)` from `langchain_core.globals`. Each step prints its inputs and outputs (retrieved docs, stuffed prompt, completion). Turn it off with `set_debug(False)`.

### LLM-assisted evaluation

**Question: How does LLM-assisted evaluation work?**
Run the Q&A chain on each example, then `QAEvalChain.from_llm(llm).evaluate(examples, predictions)`. A second model grades predicted vs. expected answers (typically `CORRECT` / `INCORRECT`) so you are not limited to exact string match.

**Question: Why not only exact match?**
A correct paraphrase fails string equality. The eval chain judges **meaning**, which fits open-ended Q&A.

---

## Part 7 — Agents

### Tools and ReAct

**Question: What is an agent?**
A loop where the LLM is a **reasoning engine**: it chooses a **tool**, reads the tool's result, and repeats until it can answer. Unlike a chain, the number and order of steps are not fixed in advance.

**Question: How do you create an agent with built-in tools?**
`tools = load_tools(["llm-math", "wikipedia"], llm=llm)` then `initialize_agent(tools, llm, agent=AgentType.CHAT_ZERO_SHOT_REACT_DESCRIPTION, handle_parsing_errors=True, verbose=True)`. `llm-math` does calculation; Wikipedia looks up facts. That helper still accepts the agent argument and builds `create_tool_calling_agent`, because the classic ReAct agent sends `stop` sequences these models reject. Run it with `agent.invoke({"input": ...})`.

**Question: What does `CHAT_ZERO_SHOT_REACT_DESCRIPTION` mean?**
The course name for a **ReAct** agent (reason, then act) that uses the chat model and each tool's **description** to pick a tool, with no few-shot tool-use examples. `06_agents.py` keeps the argument and does not build that agent. `create_tool_calling_agent` selects the tool through the tools API instead.

**Question: What is a Python agent?**
`create_python_agent(llm, tool=PythonREPLTool(), verbose=True)` gives the model a Python REPL so it can write and run code (e.g., process a list) instead of guessing the result. It uses the same `create_tool_calling_agent` path as `initialize_agent`.

**Question: How do you add a custom tool?**
Decorate a function with `@tool` and write a precise **docstring**. The agent uses that description to decide **when** to call it; the type hints describe the input. Register it by appending the function to the tools list.

**Question: Why is the tool docstring so important?**
The model never sees your Python. It only sees the name and description, so a vague docstring leads it to skip the tool or call it at the wrong time.

**Question: Do agents always succeed?**
No. They can pick the wrong tool, misparse an action, or conclude incorrectly. `handle_parsing_errors=True` recovers from some format mistakes, but you may still need to retry — the course treats agents as powerful but unfinished.

---

## Part 8 — Conclusion

### What you can build

**Question: How do the pieces fit into an application?**
Templates and parsers call models; memory keeps chat state; chains fix a pipeline; retrieval adds private data; eval checks quality; agents choose tools when the path is not known in advance. Combined, that is enough to build assistants and specialized chatbots in hours rather than weeks.

**Question: How stable is the LangChain API?**
The project moves quickly. The ideas (templates, parsers, memory, chains, retrieval, agents) stay; class names and import paths may change. Prefer the abstractions, and expect to update calls as the library evolves.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| LangChain | Open-source framework to compose LLM apps from modular components |
| `ChatOpenAI` | Chat-model wrapper from `langchain_openai`; `model="gpt-5-nano"`, `temperature=1`; call with `.invoke(messages)` |
| Prompt template | Reusable prompt with `{variables}`; `ChatPromptTemplate.from_template` |
| Prompt workflow | model → template → `format_messages` → `invoke` → `content` (then parse) |
| Output parser | Turns model text into a typed object (`StructuredOutputParser`) |
| `ResponseSchema` | Name plus description of one field to extract |
| Memory | Stored turns injected into the next prompt; the API itself is stateless |
| `save_context` | Appends one `{"input"}` / `{"output"}` turn to `chat_memory` |
| `load_memory_variables` | Returns `{"history": ...}` for the prompt template |
| `memory.buffer` | Current history string (or messages if `return_messages=True`) |
| `ConversationBufferMemory` | Full transcript; accurate, unbounded, can overflow the context window |
| `ConversationBufferWindowMemory` | Last `k` exchanges only; older turns are dropped |
| `ConversationTokenBufferMemory` | Recent messages until `max_token_limit` tokens; needs `llm` to count |
| `ConversationSummaryMemory` | Running LLM summary of every turn; no raw transcript in the prompt |
| `ConversationSummaryBufferMemory` | LLM summary of pruned turns plus recent raw messages |
| `LLMChain` | Prompt plus model; the basic chain |
| `SimpleSequentialChain` | One-in, one-out steps piped in order |
| `SequentialChain` | Named inputs/outputs shared across steps |
| Router / `MultiPromptChain` | LLM picks a destination chain or `DEFAULT` |
| Embedding | Vector of meaning; similar text → similar vectors |
| Vector store | `InMemoryVectorStore`; search with `similarity_search` or `as_retriever` |
| `RetrievalQA` | Retriever plus LLM; `chain_type` packs documents into prompts |
| Stuff / map-reduce / refine / map-rerank | One prompt vs. per-chunk then combine vs. sequential update vs. best score |
| `QAGenerateChain` | LLM writes question–answer eval examples from documents |
| `QAEvalChain` | LLM grades a predicted answer against an expected one |
| `set_debug` | `langchain_core.globals.set_debug(True)` prints every chain step |
| Agent | `create_tool_calling_agent` loop; the helpers are still named `initialize_agent` and `create_python_agent` |
| `@tool` | Registers a function; the docstring is what the agent reads |

---
