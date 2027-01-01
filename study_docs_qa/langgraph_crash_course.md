# LangGraph Crash Course: Agent Workflows in Python — Study Reference

Study notes for NeuralNine's *LangGraph Crash Course - Agent Workflows in Python* (YouTube), plus current LangGraph, LangChain, and Claude Code facts.
**LangGraph vs LangChain → state, nodes, edges → first graph → thread memory → custom state and structured output → conditional routing → RAG node → coding node → human-in-the-loop → visualize → loops and prompt rewrite → workflows vs agents → Send → thread continuation → time travel → store → streaming → subgraphs → fault tolerance.**

---

## How to use this file

Learn four facts first: **state** is the shared snapshot, a **node** reads state and returns updates, an **edge** chooses the next node, and a **checkpointer** plus `thread_id` is what makes memory and interrupts work. Then build one linear graph, add routing, pause for approval, and close the revision loop. After that, learn the theory in Part 12: workflow patterns, the tool-calling agent loop, `Send`, how to continue a thread, streaming, subgraphs, and retries.

---

## Part 1 — What LangGraph is

### The job

**LangGraph** is a low-level orchestration runtime for long-running, stateful agents. You model a process as a graph: shared state, nodes that do work, and edges that decide what runs next. A node can call a model, retrieve documents, run a CLI, or wait for a person. LangGraph does not prescribe prompts or a fixed agent architecture.

**LangChain** is the higher-level toolkit for models, tools, and agent loops. **LangSmith** is the platform for tracing, evaluation, and deployment. LangGraph does not require LangChain. Docs examples often use LangChain for model and retrieval integrations.

Use LangChain agents when a standard tool-calling loop is enough. Use LangGraph when you need explicit control flow: branches, loops, durable pauses, or mixed deterministic and model-driven steps.

| Piece | LangChain | LangGraph |
| --- | --- | --- |
| Main job | Models, tools, agent abstractions | State, nodes, edges, runtime |
| Control flow | Mostly the agent loop | You draw the graph |
| Memory and pause | Built on LangGraph | Checkpointers, `interrupt()`, resume |
| When to start here | Simple LLM app or tool agent | Custom workflow, HITL, durable process |

### Graph parts

A graph has three parts:

1. **State:** the shared snapshot. Usually a typed schema.
2. **Nodes:** functions that read state, do work, and return updates.
3. **Edges:** fixed or conditional transitions to the next node.

`START` is the virtual entry that delivers user input. `END` is the virtual stop. Everything between them is your process.

```mermaid
flowchart LR
  StartNode[START] --> PromptNode[prompt_llm]
  PromptNode --> EndNode[END]
```

A graph can branch, fan out, and loop. Nodes do the work. Edges decide what runs next.

```mermaid
flowchart TD
  StartNode[START] --> Classify[classify_intent]
  Classify -->|chat| ChatNode[chat_agent]
  Classify -->|knowledge| RagNode[rag_agent]
  Classify -->|code| PrepNode[prepare_coding_request]
  PrepNode --> Approve[accept_coding]
  Approve -->|yes| CodeNode[coding_agent]
  Approve -->|revise| PrepNode
  Approve -->|no| EndNode[END]
  ChatNode --> EndNode
  RagNode --> EndNode
  CodeNode --> EndNode
```

### Super-steps

LangGraph runs graphs in discrete **super-steps**. Nodes that run in parallel share one super-step. Nodes that run in sequence use separate super-steps. A node becomes active when it receives input on an incoming edge. The run ends when every node is inactive and no messages remain in transit.

A node is a checkpoint and retry boundary. After an interrupt or retry, that node runs again from the first line of its function. Side effects before the pause run again, so they must be safe to repeat.

---

## Part 2 — Environment setup

### Install

Create an isolated environment, then install LangGraph, LangChain with your provider extra, and `python-dotenv`. Quote extras in zsh.

```bash
uv init
uv add langgraph "langchain[openai]" python-dotenv
```

```bash
pip install -U langgraph "langchain[openai]" python-dotenv
```

Use `"langchain[anthropic]"` or the matching extra for another provider. For the RAG node, also install `numpy`. `InMemoryVectorStore` computes cosine similarity with numpy and does not declare that package as a hard dependency.

```bash
uv add numpy
```

### Keys

Put the provider key in `.env`. The OpenAI variable name is `OPENAI_API_KEY`. Anthropic uses `ANTHROPIC_API_KEY`. Keep `.env` out of git.

```bash
OPENAI_API_KEY=your-key-here
```

```python
from dotenv import load_dotenv

load_dotenv()
```

`load_dotenv()` reads `.env` into `os.environ` and does not override a variable that is already set.

### Model

`init_chat_model` builds a chat model from a provider-supported id. Take the id from the provider's current model list. You can also pass `provider:model`.

```python
from langchain.chat_models import init_chat_model

llm = init_chat_model("MODEL_ID")
```

---

## Part 3 — First graph

### State, node, compile, invoke

`MessagesState` is a prebuilt state with one `messages` key. That key uses the `add_messages` reducer, so a node can return only the new messages. LangGraph appends them. Without a reducer, a node update replaces the previous value.

A node always receives the current state. It returns a partial update, not the full state. If you add a node by passing the function, the node name is the function name. Edges refer to that name as a string.

`StateGraph` is the builder. `compile()` checks that the graph has an entry from `START` and that every edge names a node that exists. Invoke or stream only after compile.

```python
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langgraph.graph import END, START, MessagesState, StateGraph

load_dotenv()
llm = init_chat_model("MODEL_ID")

def prompt_llm(state: MessagesState):
    response = llm.invoke(state["messages"])
    return {"messages": [response]}

builder = StateGraph(MessagesState)
builder.add_node(prompt_llm)
builder.add_edge(START, "prompt_llm")
builder.add_edge("prompt_llm", END)
graph = builder.compile()

result = graph.invoke({"messages": [{"role": "user", "content": "Hello"}]})
print(result["messages"][-1].content)
```

Access TypedDict state with keys: `state["messages"]`. The last message is `state["messages"][-1]`. Message objects expose `.content`.

You can invoke the same compiled graph in a loop. Without a checkpointer, each `invoke` starts from empty state. The model does not see earlier turns.

### Reducers

A **reducer** is a binary function: current value on the left, node update on the right. The default reducer replaces. `add_messages` appends new messages and can update an existing message by id. Plain `operator.add` only concatenates, so it cannot apply an in-place edit during human review.

Return the model message object. `add_messages` also accepts shorthand dicts such as `{"role": "user", "content": "..."}`.

---

## Part 4 — Thread memory

### Checkpointer and thread_id

A **checkpointer** saves a snapshot of graph state at each super-step, grouped by **thread**. Compile with a checkpointer, then pass the same `thread_id` on every turn of that conversation.

```python
from langgraph.checkpoint.memory import InMemorySaver

checkpointer = InMemorySaver()
graph = builder.compile(checkpointer=checkpointer)
config = {"configurable": {"thread_id": "thread-1"}}

graph.invoke(
    {"messages": [{"role": "user", "content": "Hi, my name is Ada."}]},
    config,
)
graph.invoke(
    {"messages": [{"role": "user", "content": "What is my name?"}]},
    config,
)
```

A new `thread_id` starts an empty thread. Reusing the id loads that thread's saved state. New user input on the same thread still starts from `START`. The checkpointer restores prior state, then the graph runs from the entry point.

```mermaid
flowchart LR
  Turn1[invoke turn 1] --> Save1[checkpoint]
  Save1 --> Turn2[invoke turn 2 same thread_id]
  Turn2 --> Load[load messages]
  Load --> Run[run from START]
```

### Which saver to use

| Saver | Storage | Use |
| --- | --- | --- |
| `InMemorySaver` | RAM | Tests and local demos. Lost on restart. The older name is `MemorySaver`. |
| `SqliteSaver` | Local SQLite file | Local workflows. Install `langgraph-checkpoint-sqlite`. |
| `PostgresSaver` | PostgreSQL | Production. Install `langgraph-checkpoint-postgres`. Call `setup()` once. Keep `thread_id` under 255 characters. |

A **store** is separate from a checkpointer. The checkpointer keeps one thread's graph state. The store keeps application data across threads, such as a user preference.

Inspect a thread with `graph.get_state(config)` and `graph.get_state_history(config)`. After a crash, `graph.invoke(None, config)` continues from the latest checkpoint. Do not pass `Command(update=...)` to start the next chat turn. Any `Command` as invoke input resumes from the latest checkpoint instead of `START`.

---

## Part 5 — Custom state, structured output, and routing

### Custom state

Put every value that must travel between nodes in the state schema. Subclass `MessagesState` when you still want the messages reducer.

```python
from typing import Literal
from langgraph.graph import MessagesState

class State(MessagesState):
    message_intent: Literal["chat", "knowledge", "code"] | None
    next_node: str | None
```

A node returns only the keys it changes. Keys without a reducer overwrite. `message_intent` and `next_node` overwrite. `messages` appends.

### Structured output for classification

**Structured output** forces the model to return a schema instead of free text. Use a Pydantic model when the next edge depends on a field. `with_structured_output` accepts a Pydantic model, a `TypedDict`, or JSON Schema.

```python
from typing import Literal
from pydantic import BaseModel, Field

class IntentClassifier(BaseModel):
    message_intent: Literal["chat", "knowledge", "code"] = Field(
        description="Whether the user wants to chat, retrieve knowledge, or change code."
    )

structured_llm = llm.with_structured_output(IntentClassifier)

def classify_intent(state: State):
    result = structured_llm.invoke([
        {"role": "system", "content": "Classify the latest user message as chat, knowledge, or code."},
        {"role": "user", "content": state["messages"][-1].content},
    ])
    return {"message_intent": result.message_intent}
```

The classifier writes `message_intent`. The routing function reads that field. The model never jumps to a node by itself.

### Conditional edges

A normal edge always goes to one next node. A **conditional edge** calls a routing function after the source node runs. The function receives state and returns a node name, `END`, or a list of names. An optional map translates the return value to node names.

```python
builder = StateGraph(State)
builder.add_node("classifier", classify_intent)
builder.add_node("chat_agent", prompt_llm_chat)
builder.add_node("rag_agent", prompt_llm_rag)
builder.add_node("coding_agent", prompt_llm_code)
builder.add_edge(START, "classifier")
builder.add_conditional_edges(
    "classifier",
    lambda state: state["message_intent"],
    {"chat": "chat_agent", "knowledge": "rag_agent", "code": "coding_agent"},
)
builder.add_edge("chat_agent", END)
builder.add_edge("rag_agent", END)
builder.add_edge("coding_agent", END)
```

```mermaid
flowchart TD
  StartNode[START] --> Classifier[classifier]
  Classifier -->|chat| ChatNode[chat_agent]
  Classifier -->|knowledge| RagNode[rag_agent]
  Classifier -->|code| CodeNode[coding_agent]
  ChatNode --> EndNode[END]
  RagNode --> EndNode
  CodeNode --> EndNode
```

Use either static edges or dynamic routing from one node, not both. Mixing them can run both paths.

`Command` can update state and choose the next node in one return. Prefer conditional edges when you only need routing. Return `Command(update=..., goto=...)` when the next hop depends on work that same function just did. Annotate the return type with the allowed destinations so the graph can draw those edges.

---

## Part 6 — RAG node

### Retrieval inside one node

**RAG** (retrieval-augmented generation) answers from retrieved documents, not from the model's training data alone. In LangGraph, retrieval is ordinary node work. The graph does not change. The node queries a vector store, puts the hits in the prompt, and returns the model answer.

Index once, before the graph runs:

```python
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import OpenAIEmbeddings

knowledge = [
    "LangGraph models agent workflows as graphs of state, nodes, and edges.",
]
embeddings = OpenAIEmbeddings(model="EMBEDDING_MODEL_ID")
vector_store = InMemoryVectorStore(embeddings)
vector_store.add_documents(
    [Document(page_content=text) for text in knowledge]
)
```

Take the embedding model id from the provider's current list. `InMemoryVectorStore` lives in process memory. Use a persistent vector store when the index must survive a restart.

```python
def prompt_llm_rag(state: State):
    query = state["messages"][-1].content
    docs = vector_store.similarity_search(query, k=3)
    context = "\n".join(f"- {doc.page_content}" for doc in docs)
    response = llm.invoke([
        {
            "role": "system",
            "content": (
                "Answer using only the context below. "
                "If the answer is not in it, say you do not know.\n"
                f"{context}"
            ),
        },
        *state["messages"],
    ])
    return {"messages": [response]}
```

If the needed fact is not in the retrieved context, the node should say it does not know. That is the point of grounding. A chat node can still use general knowledge. A RAG node should not.

```mermaid
flowchart LR
  Query[user query] --> Search[similarity_search]
  Search --> Context[top k documents]
  Context --> Prompt[system prompt plus context]
  Prompt --> Model[chat model]
  Model --> Answer[grounded answer]
```

---

## Part 7 — Coding node

### Call an external coding agent

A coding node can run Claude Code in non-interactive mode. `-p` / `--print` runs one prompt and exits. `--permission-mode acceptEdits` lets Claude write files and run common filesystem commands without a prompt. Other shell commands and network requests still need `--allowedTools` or an allow rule.

Run the command in the target workspace. Capture stdout. If stdout is empty, use stderr. Return that text as the assistant message.

```python
import os
import subprocess

def prompt_llm_code(state: State):
    user_prompt = state["messages"][-1].content
    workspace = os.path.join(os.path.dirname(os.path.abspath(__file__)), "workspace")
    result = subprocess.run(
        ["claude", "-p", user_prompt, "--permission-mode", "acceptEdits"],
        cwd=workspace,
        capture_output=True,
        text=True,
    )
    output = result.stdout.strip() or result.stderr.strip()
    return {"messages": [{"role": "assistant", "content": output}]}
```

Claude Code must already be installed and authenticated. `--bare` skips hooks, skills, MCP servers, and `CLAUDE.md` for a faster scripted run. Bare mode needs `ANTHROPIC_API_KEY` and does not use a subscription login.

This node can change files. Pause for a person before it runs. Do not send a raw follow-up such as "write my name into the readme" if the coding agent cannot see the chat history. Rewrite the request first, using the graph's messages.

---

## Part 8 — Human in the loop

### Interrupt and resume

**Human-in-the-loop (HITL)** pauses the graph until a person answers. Call `interrupt()` inside a node. The payload must be JSON-serializable. LangGraph saves state and waits. Resume with `Command(resume=...)` and the same `thread_id`. The resume value becomes the return value of `interrupt()`.

HITL needs three things: a checkpointer, a `thread_id`, and `interrupt()` at the pause point. `InMemorySaver` is enough for a local demo. A process restart loses that pause.

```python
from langgraph.types import Command, interrupt

YES = {"y", "yes", "approve", "ok"}
NO = {"n", "no", "deny", "cancel"}

def accept_coding(state: State):
    request = state["messages"][-1].content
    decision = interrupt(
        f"Run the coding agent with this request?\n{request}\n"
        "Approve with yes, deny with no, or type a revised request."
    )
    text = str(decision).strip().lower()
    if text in YES:
        return {"next_node": "coding_agent"}
    if text in NO:
        return {
            "messages": [{"role": "assistant", "content": "Coding request was denied by the user."}],
            "next_node": "denied",
        }
    return {
        "messages": [{"role": "user", "content": str(decision).strip()}],
        "next_node": "accept_coding",
    }
```

The caller must handle the pause. With the default invoke API, interrupts appear under `result["__interrupt__"]`. With `version="v2"`, `invoke` returns a `GraphOutput` whose `interrupts` field holds the payloads.

```python
result = graph.invoke(
    {"messages": [{"role": "user", "content": user_message}]},
    config,
)
while "__interrupt__" in result:
    prompt = result["__interrupt__"][0].value
    decision = input(f"{prompt}\n> ")
    result = graph.invoke(Command(resume=decision), config)
```

Always pass `config` on resume. A new `thread_id` cannot continue the paused run.

### Rules that change the design

- The interrupted node restarts from its first line. Code before `interrupt()` runs again.
- Put mutating side effects after approval, preferably in a later node.
- Side effects before `interrupt()` must be idempotent.
- Do not wrap `interrupt()` in a bare `try` / `except`. The pause works by raising a special exception.
- Do not loop `interrupt()` with `while True` inside one node. Each resume replays the loop. Use a graph loop instead.
- After a long pause, re-read external state before the write. The world may have changed.
- Optional `response_schema` validates the resume value. That argument needs `langgraph>=1.2.12`.

Route the coding intent to the approval node first. The coding node runs only after a yes.

```python
builder.add_node("accept_coding", accept_coding)
builder.add_conditional_edges(
    "classifier",
    lambda state: state["message_intent"],
    {"chat": "chat_agent", "knowledge": "rag_agent", "code": "accept_coding"},
)
builder.add_conditional_edges(
    "accept_coding",
    lambda state: END if state.get("next_node") == "denied" else "coding_agent",
)
```

That first version still has a hole: any answer that is not no goes straight to the coding agent. A revision must loop back to approval.

---

## Part 9 — Visualize the graph

Compile first, then draw. `get_graph().draw_mermaid()` returns Mermaid text. `draw_mermaid_png()` writes a PNG. The default PNG path uses the Mermaid.ink API and needs no extra package. Pass `output_file_path` to save the file.

```python
print(graph.get_graph().draw_mermaid())
graph.get_graph().draw_mermaid_png(output_file_path="graph.png")
```

Use the drawing to check routing: every branch should reach `END` or a deliberate loop, and the coding agent should be reachable only after approval. LangSmith Studio is the interactive view when you run a local server.

---

## Part 10 — Loops and prompt rewrite

### Close the approval loop

A revision is not a yes. Set `next_node` explicitly for all three outcomes, then map those values on the conditional edge.

| Human answer | `next_node` | Next hop |
| --- | --- | --- |
| yes / approve | `coding_agent` | Run the coding node |
| no / deny | `denied` | Stop |
| any other text | `accept_coding` or `prepare_coding_request` | Ask again |

```python
builder.add_conditional_edges(
    "accept_coding",
    lambda state: state.get("next_node"),
    {
        "denied": END,
        "coding_agent": "coding_agent",
        "accept_coding": "accept_coding",
    },
)
```

```mermaid
flowchart TD
  Approve[accept_coding] -->|yes| CodeNode[coding_agent]
  Approve -->|no| EndNode[END]
  Approve -->|revise| Approve
  CodeNode --> EndNode
```

A loop needs a stop condition. Without one, LangGraph raises `GraphRecursionError` when the run exceeds the recursion limit. Starting in LangGraph 1.1.4, the default is 10,007 super-steps. Override it with `LANGGRAPH_DEFAULT_RECURSION_LIMIT` or a top-level `recursion_limit` config key, not under `configurable`.

### Rewrite the coding request from chat history

The chat thread remembers facts the coding agent never saw. Add a **prepare** node that rewrites the latest coding request into a self-contained instruction, using the conversation as context. Then send that instruction to approval.

```python
def prepare_coding_request(state: State):
    response = llm.invoke([
        {
            "role": "system",
            "content": (
                "Rewrite the latest user coding request into a clear instruction "
                "for a coding agent. Use the conversation history as context. "
                "Only output the instruction."
            ),
        },
        *state["messages"],
    ])
    return {"messages": [response]}
```

Wire it so a code intent goes to prepare, prepare goes to approval, and a revision goes back to prepare. Only a yes reaches the coding agent.

```python
builder.add_node("prepare_coding_request", prepare_coding_request)
builder.add_edge("prepare_coding_request", "accept_coding")
builder.add_conditional_edges(
    "classifier",
    lambda state: state["message_intent"],
    {
        "chat": "chat_agent",
        "knowledge": "rag_agent",
        "code": "prepare_coding_request",
    },
)
builder.add_conditional_edges(
    "accept_coding",
    lambda state: state.get("next_node"),
    {
        "denied": END,
        "coding_agent": "coding_agent",
        "prepare_coding_request": "prepare_coding_request",
    },
)
```

```mermaid
flowchart TD
  StartNode[START] --> Classifier[classifier]
  Classifier -->|chat| ChatNode[chat_agent]
  Classifier -->|knowledge| RagNode[rag_agent]
  Classifier -->|code| PrepNode[prepare_coding_request]
  PrepNode --> Approve[accept_coding]
  Approve -->|yes| CodeNode[coding_agent]
  Approve -->|revise| PrepNode
  Approve -->|no| EndNode[END]
  ChatNode --> EndNode
  RagNode --> EndNode
  CodeNode --> EndNode
```

The human still approves the rewritten instruction. A revision such as "do not make it a heading" goes back through prepare, so the next approval prompt is a full coding instruction, not the short revision text.

---

## Part 11 — When to use LangGraph

Use LangGraph when the next step depends on state: classify then branch, retrieve then answer, pause for approval, loop until a person says yes, or resume after a crash. Mix deterministic nodes with model nodes in the same graph.

Use a LangChain agent when the job is "model, tools, repeat until done" and you do not need a custom graph. Use a plain function when there is no branch, pause, or durable state.

Keep state small. Checkpoint only what the next node or a resume needs. Put secrets and large clients in runtime context or process globals, not in checkpointed state. Make write nodes safe to retry.

---

## Part 12 — Theory beyond the crash course

### Workflows vs agents

A **workflow** follows a path you declared: chain, branch, parallel split, or loop. An **agent** lets the model choose tools and decide when to stop. LangGraph runs both. The crash-course graph is a workflow with model nodes. The standard agent graph is a loop: the model may request tools, a tool node runs them, and control returns to the model until the model answers with no tool calls.

```mermaid
flowchart LR
  StartNode[START] --> ModelNode[llm_call]
  ModelNode -->|tool_calls| ToolNode[tools]
  ToolNode --> ModelNode
  ModelNode -->|no tool_calls| EndNode[END]
```

Bind tools with `llm.bind_tools(tools)`. `ToolNode` is the prebuilt node that runs those tools, including parallel calls.

```python
from typing import Literal
from langchain.tools import tool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

@tool
def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b

tools = [add]
llm_with_tools = llm.bind_tools(tools)

def llm_call(state: MessagesState):
    return {"messages": [llm_with_tools.invoke(state["messages"])]}

def should_continue(state: MessagesState) -> Literal["tools", "__end__"]:
    if state["messages"][-1].tool_calls:
        return "tools"
    return END

builder = StateGraph(MessagesState)
builder.add_node("llm_call", llm_call)
builder.add_node("tools", ToolNode(tools))
builder.add_edge(START, "llm_call")
builder.add_conditional_edges("llm_call", should_continue, ["tools", END])
builder.add_edge("tools", "llm_call")
agent = builder.compile()
```

Use a LangChain agent when this loop is the whole job. Draw the graph yourself when you need extra branches, approval, or a custom stop rule.

### Five workflow patterns

| Pattern | Shape | Use when |
| --- | --- | --- |
| Prompt chaining | A → B → C | Each LLM step consumes the previous output |
| Parallelization | Several nodes in one super-step, then an aggregator | Independent work can run at the same time |
| Routing | Classify, then one specialist path | The next path depends on the input type |
| Orchestrator-worker | Plan items, `Send` one worker per item, then merge | The number of subtasks is known only at runtime |
| Evaluator-optimizer | Generate, grade, loop on failure | Success has a clear grade and may need retries |

Parallel writers to the same state key need a reducer. Without one, the last write wins and the other results disappear.

### `Send` for map-reduce

A normal edge chooses which nodes run next. Every chosen node still receives the shared graph state. **`Send`** runs the same node once per item, each with its own input. Return a list of `Send` objects from a conditional edge. Workers write to a shared key with a reducer. A later node reads the combined list.

```python
import operator
from typing import Annotated
from typing_extensions import TypedDict
from langgraph.types import Send

class OverallState(TypedDict):
    subjects: list[str]
    jokes: Annotated[list[str], operator.add]

class WorkerState(TypedDict):
    subject: str

def fan_out(state: OverallState):
    return [Send("write_joke", {"subject": s}) for s in state["subjects"]]
```

```mermaid
flowchart TD
  Plan[plan_subjects] --> SendA[Send write_joke]
  Plan --> SendB[Send write_joke]
  Plan --> SendC[Send write_joke]
  SendA --> Merge[combine]
  SendB --> Merge
  SendC --> Merge
```

### How to continue a thread

Reusing `thread_id` loads saved state. The invoke shape decides what happens next.

| Goal | Call | What runs |
| --- | --- | --- |
| New user turn | `graph.invoke(input, config)` | Applies input to saved state and starts from `START` |
| Retry after an error | `graph.invoke(None, config)` | Loads the latest checkpoint and retries unfinished work |
| Answer an interrupt | `graph.invoke(Command(resume=answer), config)` | The interrupted node starts again from its first line |
| Replay history | `graph.invoke(None, snapshot.config)` | Re-runs nodes after that checkpoint |

New input does not clear the thread. Start a fresh conversation with a new `thread_id`.

### Time travel and durability

A **checkpoint** is a full state snapshot at a super-step boundary. `get_state(config)` reads the latest snapshot. `get_state_history(config)` lists snapshots, newest first. Replay re-executes later nodes, including LLM calls, so results can differ. `update_state` writes a new checkpoint from a past one. It forks the thread. The old history stays.

```python
history = list(graph.get_state_history(config))
before = history[1]
fork = graph.update_state(before.config, {"messages": [...]})
graph.invoke(None, fork)
```

If one node in a super-step fails, **pending writes** keep the successful nodes' outputs. Resume does not re-run those successful nodes.

Durability modes trade speed for crash safety. Pass `durability=` on `invoke` or `stream`:

| Mode | When checkpoints are written |
| --- | --- |
| `"exit"` | Only when the run ends, errors, or hits an interrupt |
| `"async"` | In the background while the next step runs. Default for many runs |
| `"sync"` | Before the next step starts |

Use `"sync"` when a crash must not lose the last completed step.

### Short-term vs long-term memory

A checkpointer is **short-term memory**: one thread's graph state. A **store** is **long-term memory**: facts that must survive across threads, such as a user preference. Compile with both when the agent needs conversation continuity and durable user data.

```python
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.runtime import Runtime

graph = builder.compile(checkpointer=InMemorySaver(), store=InMemoryStore())

def remember(state: MessagesState, runtime: Runtime):
    namespace = ("user-1", "memories")
    runtime.store.put(namespace, "pref-1", {"data": "Prefers short answers"})
    hits = runtime.store.search(namespace, query=state["messages"][-1].content, limit=3)
    return {}
```

`InMemoryStore` is for tests. Use a persistent store in production. Keep the conversation in the thread. Keep a lasting user fact in the store.

### Streaming

`invoke` returns the final state. `stream` yields progress while the graph runs. Pass one mode or a list.

| Mode | What you receive |
| --- | --- |
| `values` | Full state after each step |
| `updates` | Per-node state deltas |
| `messages` | LLM tokens and metadata |
| `custom` | Events a node writes with the stream writer |
| `checkpoints` | Checkpoint events. Needs a checkpointer |

```python
for chunk in graph.stream(
    {"messages": [{"role": "user", "content": "Hello"}]},
    stream_mode=["updates", "messages"],
    version="v2",
):
    print(chunk["type"], chunk["data"])
```

Set `subgraphs=True` to include nested graph events. With `version="v2"`, each chunk has `type`, `ns`, and `data`.

### Subgraphs and the Functional API

A **subgraph** is a compiled graph used as a node. Use it to reuse a flow, split work across teams, or give a specialist agent its own steps.

If parent and child share state keys, pass the compiled subgraph to `add_node`. If the schemas differ, call the subgraph inside a node and map state in and out.

```python
builder.add_node("specialist", specialist_graph)
```

Subgraph persistence: `checkpointer=None` starts fresh each call and still supports interrupts inside that call. `checkpointer=True` keeps subgraph state across calls on the same thread. `checkpointer=False` runs with no checkpoints. The parent must be compiled with a checkpointer for interrupt and persistence features to work.

The **Functional API** wraps ordinary functions with the same runtime: `@entrypoint` starts the workflow, `@task` marks a checkpointed unit of work. Prefer the Graph API for new agents. Use the Functional API when existing code already uses `if`, loops, and function calls, and you want persistence, interrupts, and streaming without rewriting it as a graph.

### State design

Store raw data, not formatted prompt text. Format the prompt inside the node that needs it. Put a value in state only if a later node or a resume needs it. Derive the rest when needed. Smaller nodes checkpoint more often and redo less work after a pause or failure. Keep a routing fork, an interrupt, or an external write as its own node when that boundary matters.

### Fault tolerance

Match the failure to the fix:

| Failure | Fix |
| --- | --- |
| Transient API or network error | `RetryPolicy` on the node |
| Tool or parse error the model can use | Store the error in state and loop |
| Missing or unclear user input | `interrupt()` |
| Retries exhausted | `error_handler` after the last attempt |
| Bug in your code | Fail the run |

```python
from langgraph.types import RetryPolicy

builder.add_node(
    "search_docs",
    search_docs,
    retry_policy=RetryPolicy(max_attempts=3),
)
```

A retry re-runs the whole node, so writes must be safe to repeat. Default retry skips programming errors such as `ValueError` and `TypeError`. HTTP client errors retry on 5xx. Per-node timeouts and error handlers need `langgraph>=1.2`. Timeouts apply to async nodes.

---

## Study checklist

You can explain this subject without notes when you can do these:

1. Name state, node, edge, `START`, and `END`, and say which one does the work.
2. Build `START → node → END`, compile, and invoke with a messages list.
3. Add a checkpointer and reuse one `thread_id` across turns.
4. Classify with structured output and route with `add_conditional_edges`.
5. Put retrieval inside a node and answer only from the retrieved context.
6. Pause with `interrupt()`, resume with `Command(resume=...)`, and keep the same thread.
7. Loop a revision back to approval, and rewrite a coding request from chat history before that approval.
8. Draw the compiled graph and confirm the coding node is unreachable without a yes.
9. Separate a workflow from a tool-calling agent loop, and sketch the five workflow patterns.
10. Explain `Send`, the four ways to continue a thread, store vs checkpointer, and when to retry, loop, or interrupt.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| LangGraph | Low-level runtime that orchestrates stateful agent workflows as graphs |
| LangChain | Higher-level toolkit for models, tools, and agent loops |
| LangSmith | Platform for tracing, evaluation, and deployment |
| State | Shared snapshot that nodes read and update |
| Node | Function that reads state, does work, and returns updates |
| Edge | Fixed transition from one node to the next |
| Conditional edge | Transition chosen by a routing function after a node runs |
| `START` | Virtual entry that delivers user input into the graph |
| `END` | Virtual stop for a finished path |
| `StateGraph` | Builder for a graph parameterized by a state schema |
| `MessagesState` | Prebuilt state with a `messages` key reduced by `add_messages` |
| Reducer | Function that merges a node update into the current channel value |
| `add_messages` | Message reducer that appends and can update a message by id |
| Super-step | One tick of the graph, where all nodes scheduled for that tick run |
| Checkpointer | Persistence layer that saves thread state at each super-step |
| `thread_id` | Pointer that tells the checkpointer which conversation to load |
| `InMemorySaver` | RAM checkpointer for tests. Lost on restart |
| Store | Cross-thread key-value memory, separate from checkpoints |
| Structured output | Model response forced to a schema such as a Pydantic model |
| RAG | Retrieve documents, then generate an answer from that context |
| `interrupt()` | Pause a node and wait for external input |
| `Command(resume=...)` | Invoke input that continues a paused graph with the human's answer |
| HITL | Human-in-the-loop: a person must answer before the graph continues |
| `GraphRecursionError` | Error raised when a run exceeds the super-step limit |
| `draw_mermaid()` | Export the compiled graph as Mermaid text |
| Workflow | Graph whose path is declared in code |
| Agent | Loop where the model chooses tools and decides when to stop |
| `ToolNode` | Prebuilt node that executes tool calls from the last model message |
| `Send` | Fan-out that runs one node once per item with a custom input |
| Checkpoint | Full state snapshot at a super-step boundary |
| Pending writes | Successful node outputs kept when a sibling node fails in the same super-step |
| Time travel | Replay or fork a thread from an earlier checkpoint |
| `update_state` | Write a new checkpoint that branches from a chosen snapshot |
| Durability mode | `"exit"`, `"async"`, or `"sync"` checkpoint write timing |
| Subgraph | Compiled graph used as a node in a parent graph |
| Functional API | `@entrypoint` and `@task` wrappers around ordinary functions |
| `RetryPolicy` | Node setting that re-runs selected failures with backoff |
| `stream` | Iterator of progress events while the graph runs |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
