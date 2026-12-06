# LangChain for LLM Application Development — Q&A

Fast-reference notes for Harrison Chase and Andrew Ng's *LangChain for LLM Application Development* (DeepLearning.AI).
**Models, prompts, and parsers → memory → chains → question answering → evaluation → agents.**

---

## Part 1 — Models, prompts, and parsers

### Models

**Question: What is LangChain?**
An open-source framework for applications that call large language models. Chat models, tools, documents, and retrievers share one interface, so the same application can switch providers. These calls use Python 3.11 or newer.

**Question: What do components and use cases give you?**
**Components** are the pieces you call on their own: a chat model, a prompt, a retriever, and a checkpointer. **Use cases** are the current ways to combine them: a prompt piped into a model, a retriever plus a prompt, or `create_agent`.

**Question: How do you call a chat model?**
`init_chat_model` from `langchain.chat_models` takes a `provider:model` id from that provider's current model list. `invoke` returns an `AIMessage`; read the reply with `.text`. Load the provider key, such as `OPENAI_API_KEY`, from the environment, and do not hard-code it.

**Question: What does temperature control?**
How much the wording varies. Pass `temperature=0` to `init_chat_model` for extraction, routing, and grading, and a higher value when you want varied phrasing.

### Prompts

**Question: What is a prompt template?**
A reusable message list with `{variables}`. `ChatPromptTemplate.from_messages` builds it, and `invoke` with a dict fills the variables and returns messages.

**Question: Why use a template instead of building the string by hand?**
The same instructions run on many inputs, and the filled messages are what `invoke` and a chain expect. Keep retrieved text in its own variable, separate from the question.

**Question: How do you run a prompt through a model?**
(1) Build the model with `init_chat_model`. (2) Build a `ChatPromptTemplate`. (3) Compose `prompt | model | StrOutputParser()`. (4) `invoke` the chain with the variables. `StrOutputParser` returns the text as a string. The older class for one prompt and one model was `LLMChain`.

### Parsers

**Question: What is an output parser?**
A step that turns the model message into a value later code can use. `StrOutputParser` yields the text. For named fields, use structured output instead of scraping the string.

**Question: How do you get structured fields back?**
Define a Pydantic model whose field names and descriptions say what to extract. `model.with_structured_output(Schema)` returns an instance of that schema. The older path parsed a string with `ResponseSchema` and `StructuredOutputParser`.

**Question: Why is the raw reply not a dictionary?**
`.text` is a string. Structured output is the call that returns an object. Indexing the string as a dict fails.

---

## Part 2 — Memory

### Conversation state

**Question: Are model calls stateful?**
No. Each call sees only the messages you send. **Short-term memory** is the message list for one conversation.

**Question: How do you keep one conversation?**
Pass `checkpointer=InMemorySaver()` from `langgraph.checkpoint.memory` to `create_agent`, and send the same `{"configurable": {"thread_id": ...}}` on every `invoke`. A new `thread_id` starts a new conversation. `InMemorySaver` lasts for the process, a persistent checkpointer survives restarts, and the older class for the full transcript was `ConversationBufferMemory`.

**Question: How do you keep only a recent window?**
Trim the message list in `@before_model` middleware so the model sees the recent tail, counted in turns or in tokens. The checkpointer can still store the whole thread. The older names were `ConversationBufferWindowMemory` and `ConversationTokenBufferMemory`.

**Question: How do you keep a long chat inside the context window?**
`SummarizationMiddleware` compresses older messages when a token or message trigger is crossed and keeps the recent ones. Pass it in `middleware` on `create_agent`, with the checkpointer still set. The older running summary was `ConversationSummaryMemory`; a summary plus the latest raw turns was `ConversationSummaryBufferMemory`.

**Question: Where do facts that must outlive one chat go?**
In a store keyed by the user, not in one thread's messages. Spans you may need again can also sit in a vector store and come back through a retriever. Those were the older entity-memory and vector-store memory patterns.

---

## Part 3 — Chains

### Sequences

**Question: What is a chain?**
A **Runnable**: anything with `invoke`, `stream`, and `batch`. You connect fixed steps with `|`. An agent is the separate case where the model chooses tools.

**Question: How do you feed one step into the next?**
Run the first chain, then pass its string into the next prompt under the variable that prompt names. That is a one-input, one-output sequence. The older class was `SimpleSequentialChain`.

**Question: How do you keep several named fields across steps?**
A dict of runnables runs each branch on the same input and returns those names for the next prompt. The older class for named inputs and outputs was `SequentialChain`.

**Question: How do you see what a chain sent to the model?**
Set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY`. Each step is recorded, including the filled prompt and the output. For a registered agent, also set `LANGSMITH_AGENT_ID` and `LANGSMITH_AGENT_ENVIRONMENT`.

### Routing

**Question: What is a router?**
A step that chooses which prompt handles the input. `with_structured_output` can return a destination name, and your code then runs that prompt. The older class was `MultiPromptChain`.

---

## Part 4 — Question answering

### Retrieval

**Question: How do you answer from your own documents?**
Retrieve chunks, place them in the prompt, and generate from that context. (1) Load sources into `Document` objects (`page_content` and `metadata`). (2) Split with `RecursiveCharacterTextSplitter`. (3) Embed and `add_documents` on a vector store. (4) Call `as_retriever()`, then `invoke` the question. (5) Fill `{context}` and `{question}` through `prompt | model | StrOutputParser()`. The older one-shot helper was `RetrievalQA`.

**Question: What is an embedding?**
A numeric vector for a piece of text. Similar meanings sit near each other, so search ranks chunks by the query vector. Build it with `OpenAIEmbeddings` from `langchain_openai`, take the model id from that provider's current list, and embed the query with the same model that built the index.

**Question: What does each way of packing chunks change?**
**Stuff** puts every retrieved chunk in one prompt: one call, and it fails past the context window. **Map-reduce** answers on each chunk with `batch`, then a second prompt merges those answers. **Refine** answers from the first chunk, then updates that answer with each next chunk. **Map-rerank** scores an answer per chunk and keeps the highest score, with no merge. Those names were `chain_type` values on `RetrievalQA`.

---

## Part 5 — Evaluation

### Checking answers

**Question: How do you build an eval set?**
Write question and expected-answer pairs from the documents. A model can propose more pairs from each chunk; review those before you trust them.

**Question: How do you inspect what a run retrieved and sent?**
LangSmith tracing records the retrieved chunks, the filled prompt, and the completion when `LANGSMITH_TRACING=true`.

**Question: How do you grade an answer that is not an exact string match?**
Ask a model whether the prediction matches the expected answer in meaning. A correct paraphrase fails string equality. Compare runs in LangSmith so the grade sits next to the trace.

---

## Part 6 — Agents

### Tools

**Question: What is an agent?**
A model calling tools in a loop until it stops requesting tools. The number and order of steps are not fixed in advance. `create_agent` is the harness around that loop: the model, the tools, the system prompt, and optional middleware.

**Question: How do you build an agent?**
Call `create_agent` with a `provider:model` id, the tools, and a `system_prompt`, then `invoke({"messages": [{"role": "user", "content": ...}]})`. The last message's `.text` is the answer, and earlier messages hold the tool calls and tool results. The older helper was `initialize_agent`.

**Question: How do you give the agent a tool?**
Decorate a function with `@tool` from `langchain.tools`: the docstring is the description, and the type hints are the argument schema. For web search, use `TavilySearch` from `langchain_tavily` with `TAVILY_API_KEY` set, or a provider's built-in search or code tool. The older helper loaded `llm-math` and `wikipedia`.

**Question: Why does the tool docstring matter?**
The model sees the name, the description, and the argument types. A vague docstring makes it skip the tool or call it at the wrong time.

**Question: When does an agent fail?**
It can pick the wrong tool or stop on a weak conclusion. Read the tool messages in the result, and the LangSmith trace, when the answer is wrong. `bind_tools(..., tool_choice="any")` or `tool_choice` set to one tool's name forces a call, and only when the tools you bound include the one that request needs.

---

## Part 7 — How the pieces fit

**Question: How do the pieces become an application?**
Templates and structured output call the model, a checkpointer keeps the chat, chains fix a pipeline, a retriever adds private documents, an eval set checks quality, and `create_agent` chooses tools when the path is not known ahead of time.

**Question: What stays stable when class names move?**
Prompts, structured output, memory, chains, retrieval, and agents stay. LangChain v1 keeps the old chain and memory classes in `langchain-classic`. New code uses the calls in this note.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| LangChain | Framework that composes chat models, tools, retrievers, and agents |
| `init_chat_model` | Builds a chat model from a `provider:model` id |
| `.text` | Concatenated text of a message |
| Temperature | Higher varies the wording; `0` is the stable setting for extraction and grading |
| `ChatPromptTemplate` | Message list with `{variables}`, filled by `invoke` |
| `StrOutputParser` | Turns a model message into a string |
| Structured output | `with_structured_output(Schema)` returns a schema instance |
| Short-term memory | One conversation's messages, kept by a checkpointer and `thread_id` |
| `InMemorySaver` | Process-local checkpointer |
| Trim middleware | `@before_model` hook that drops older messages before the model call |
| `SummarizationMiddleware` | Compresses older messages and keeps the recent ones |
| Runnable | Anything with `invoke`, `stream`, and `batch`; steps connect with `\|` |
| Router | Structured output picks a destination prompt |
| Embedding | Vector of meaning; the query uses the same model as the index |
| Retriever | `as_retriever()` then `invoke`; returns documents |
| Stuff | All retrieved chunks go in one prompt |
| Map-reduce | An answer per chunk, then a merge prompt |
| Refine | Updates one running answer with each next chunk |
| Map-rerank | Keeps the highest-scoring chunk answer |
| Eval set | Question and expected-answer pairs, graded on meaning |
| `create_agent` | Model, tools, system prompt, and optional middleware in a tool loop |
| `@tool` | Function whose docstring and type hints the model reads |
| `TavilySearch` | Maintained web-search tool; needs `TAVILY_API_KEY` |
| `tool_choice` | `"any"` or a tool name forces a bound tool |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
