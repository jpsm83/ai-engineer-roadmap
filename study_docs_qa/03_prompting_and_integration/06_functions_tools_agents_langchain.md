# Functions, Tools and Agents with LangChain — Q&A

Fast-reference notes for Harrison Chase's *Functions, Tools and Agents with LangChain* (DeepLearning.AI).
**Tool calling → LCEL → schemas → tagging and extraction → routing → conversational agents.**

---

## Part 1 — Tool calling

### The round trip

**Question: What is tool calling?**
**Tool calling** gives the model tool schemas so it can reply with a tool name plus arguments instead of an answer. Your code runs the function, then a later call sees that result and writes the reply. The older name is function calling.

**Question: What does a tool schema contain?**
A name, a description, and a parameter schema. With `@tool`, the function name, the docstring, and the type hints are those three. A hand-written schema is a JSON Schema of properties and required fields. The description is what steers when the model picks the tool and how it fills each argument.

**Question: How do you request a tool call in LangChain?**
`model.bind_tools([tool])` attaches the schema to every later call. `init_chat_model` builds the model from a `provider:model` id on that provider's current list. `invoke` returns an `AIMessage`.

**Question: How do you tell a tool call from a normal reply?**
A tool call fills `tool_calls`: a list of dicts with `name`, `args` (already a dict), and `id`. A normal reply leaves `tool_calls` empty and puts the answer in `.text`.

**Question: What does `tool_choice` control?**
Whether a call is required. By default the model chooses. `tool_choice="any"` forces some bound tool. `tool_choice` set to a tool's name forces that tool. A forced call still runs when the request does not fit the tool, so force one only when the bound tools include the one that request needs. Older examples used `"auto"` and `"none"`.

**Question: Why are there two model calls?**
The first call only requests the tool. It does not contain the function's return value. Your code runs the tool, and the second call writes the sentence the user reads.

**Question: How do you send the tool result back?**
(1) Append the `AIMessage`. (2) Run the tool. `tool.invoke(tool_call)` returns a `ToolMessage` whose `tool_call_id` matches that call. (3) Append that message. (4) Call the model again with the full list. `create_agent` runs this loop for you.

---

## Part 2 — LangChain Expression Language

### The pipe

**Question: What is LangChain Expression Language?**
A way to compose **Runnables** with `|`. Each step's output is the next step's input. `chain = prompt | model | output_parser` is called with `chain.invoke({...})`.

**Question: What are the three pieces of a minimal chain?**
`ChatPromptTemplate` holds the messages and `{variables}`. `init_chat_model` is the chat model. `StrOutputParser` turns the `AIMessage` into a string so later steps do not read `.text` themselves.

**Question: What does a parallel runnable do?**
A dict of runnables (`RunnableParallel`) runs each branch on the same input and returns a dict of named outputs. Use it when the next prompt needs several fields, such as retrieved context and the original question.

**Question: How do you ground a chain on retrieved text?**
`InMemoryVectorStore` or another store holds the chunks. `as_retriever()` searches them. One branch runs the question through the retriever and joins each document's `page_content` into `context`. The other branch passes the question through. The prompt says to answer only from `{context}`.

**Question: What does `bind_tools` do on a chain?**
It returns a runnable that sends those schemas on every call, so the pipe stays `prompt | model`. Calling `bind_tools` again replaces the previous list. The model picks the tool whose description matches the question and fills that tool's arguments.

**Question: What does `with_fallbacks` do?**
`chain.with_fallbacks([other])` runs `chain` first and, if it raises, runs `other`. On an agent, `ModelFallbackMiddleware` is the fallback. A model-level fallback does not run when the call returns successfully, including a refusal that comes back as a normal response.

**Question: Which methods does every runnable support?**
`invoke` for one input, `batch` for a list of inputs, and `stream` to yield chunks as they arrive. The async forms are `ainvoke`, `abatch`, and `astream`.

---

## Part 3 — Schemas

### Pydantic

**Question: Why define tool inputs as Pydantic models?**
A `BaseModel` checks types at runtime, so a value of the wrong type raises `ValidationError`. Nest models when a field is itself a list of records.

**Question: How do you turn a schema into a tool the model can call?**
`@tool` uses the function name, the docstring, and the type hints. Pass `args_schema` when each argument needs a description the signature does not carry. `with_structured_output(Schema)` is the call when you want the schema back as a value rather than a tool the agent will run.

**Question: How do you force one schema?**
`bind_tools([tool], tool_choice="ToolName")` with the tool's name, or `with_structured_output` when the result must always be that schema. Forcing a tool makes the model call it even on a greeting.

**Question: How does the model choose among several tools?**
Bind the list and leave `tool_choice` unset. The model calls the tool whose description matches, and it can answer in `.text` with an empty `tool_calls` list when none applies.

---

## Part 4 — Tagging and extraction

### Tagging

**Question: What is tagging?**
Assigning labels to a whole text as structured fields, such as a sentiment constrained with `Literal` and a language code. The field descriptions say what each label means.

**Question: How do you make tagging always return the schema?**
`model.with_structured_output(TaggingSchema)`. The chain is `prompt | structured_model`, and the result is the schema instance. Put the labeling rules in the system message.

### Extraction

**Question: How does extraction differ from tagging?**
Tagging labels the whole text. **Extraction** pulls out zero or more entities, usually a list field of nested models. `with_structured_output` returns that object. Read the list attribute off it.

**Question: How do you stop the model from guessing missing fields?**
Say so in the system prompt: extract only what is explicit, allow a partial record, and allow an empty list. A vague prompt makes the model invent names or counts that are not in the text.

**Question: How do you extract over a long document?**
One call only sees the text you send. Split with `RecursiveCharacterTextSplitter`, run the extraction chain with `batch` on the chunks, and flatten the lists with a `RunnableLambda`.

---

## Part 5 — Tools and routing

### Defining a tool

**Question: What does `@tool` do?**
It turns a Python function into a LangChain **tool**. `name` comes from the function name, `description` from the docstring, and the arguments from the signature. The model only sees that name and description.

**Question: When do you pass `args_schema`?**
When each argument needs a `Field` description the signature does not carry. `@tool(args_schema=Schema)` uses that Pydantic model. The body runs only when your code calls `tool.invoke` with the argument dict, or when an agent runs the tool for you.

**Question: How do you expose an HTTP API as tools?**
Wrap each operation as a tool whose name and parameters describe that operation. The model only selects the operation. Your function performs the request when it is invoked.

### Routing

**Question: What is routing with tool calling?**
Binding several tools and letting the model pick from their descriptions. If `tool_calls` is non-empty, run the first tool and stop. If the model answered in text, that text is the result. The older parser was `OpenAIToolsAgentOutputParser`, which returned tool actions or an `AgentFinish`.

**Question: How do you run the chosen tool?**
Look up `tool_calls[0]["name"]`, and call that tool with `tool_calls[0]["args"]`. `args` is already a dict. On the raw provider message, the arguments may still be a JSON string that you parse first.

---

## Part 6 — Conversational agent

### The loop

**Question: How is an agent different from a router?**
A **router** runs at most one tool and stops. An **agent** lets the model see each tool result and then call another tool or finish with a reply. `create_agent` repeats that round trip until the model stops requesting tools. The older runner was `AgentExecutor`.

**Question: What is the agent scratchpad?**
The tool calls and tool results from the current turn, stored on the message list as the `AIMessage` plus a `ToolMessage` per call. `create_agent` appends them for you. Prior turns are a different list: the checkpoint for that `thread_id`. The older prompt slot for the current turn was `agent_scratchpad`.

**Question: How does the agent remember the previous turn?**
Pass `checkpointer=InMemorySaver()` and reuse one `thread_id` in the config on every `invoke`. The checkpointer loads that thread before the call and writes the new messages after it. The older store was `ConversationBufferMemory` injected as `chat_history`.

**Question: How do you add your own tool?**
Decorate the function with `@tool`, write a docstring that says when to use it, and pass it in the `tools` list to `create_agent`. The system prompt says when to call a tool and when to stop.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Tool calling | Model returns a name and arguments; your code runs the function and sends the result back |
| Tool schema | Name, description, and parameter schema |
| `bind_tools` | Attaches schemas to later calls; calling it again replaces the list |
| `tool_calls` | On an `AIMessage`, dicts with `name`, `args`, and `id` |
| `ToolMessage` | Tool result; `tool_call_id` must match the call |
| `tool_choice` | `"any"` or a tool name forces a bound tool |
| LCEL | Compose runnables with `\|` |
| `StrOutputParser` | Turns an `AIMessage` into a string |
| `RunnableParallel` | A dict of runnables; same input, named outputs |
| `with_fallbacks` | On exception, run the next chain |
| `ModelFallbackMiddleware` | Agent fallback when the model call fails |
| Runnable methods | `invoke`, `batch`, `stream`, and the async `a*` forms |
| `with_structured_output` | Returns a schema instance for tagging or extraction |
| Tagging | Labels for the whole text |
| Extraction | Zero or more entities; an empty list is valid |
| `@tool` | Function to a tool; the docstring is the description |
| `args_schema` | Pydantic model of the arguments, with field descriptions |
| `tool.invoke` | Runs the tool body with the argument dict |
| Routing | Bind several tools; run the one the model picks, then stop |
| Agent | `create_agent` loops until the model requests no more tools |
| Scratchpad | Tool calls and tool results from the current turn |
| `InMemorySaver` | Checkpointer; a stable `thread_id` is one conversation |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
