# KPMG — GenAI Engineer — Q&A

Fast-reference answers for the KPMG GenAI Engineer interview.
**RAG architecture → retrieval and evaluation → Python services → enterprise design on Azure.**

Speak the first sentences. Use the diagram or the code when the interviewer asks you to go deeper.

The question list is from a public carousel of curated GenAI Engineer prompts. It is preparation material, not a verified transcript of one interview.

---

## Round 1 — GenAI and RAG

### RAG architecture

**Question: What is the end-to-end architecture of a RAG application?**
**Retrieval-augmented generation (RAG)** answers from your documents. The model does not memorize them. Ingest writes chunks into an index. A question retrieves a few chunks. The model writes the answer from those chunks and can cite them.

1. **Ingest.** Parse the file, keep its title, permissions, and version, then split it into chunks.
2. **Index.** Embed each chunk and store the vector next to the text and the metadata. Keep a keyword index on the same chunks.
3. **Retrieve.** Embed the question, search, apply the caller’s permission filter inside the query, and rerank.
4. **Generate.** Put the top chunks in the prompt. The model answers only from them and abstains when they do not support an answer.
5. **Operate.** Log the chunk ids, the model version, and the user feedback. Re-index a document when it changes. Run a fixed eval set before you ship a prompt or a model change.

```mermaid
flowchart LR
  D[Documents] --> P[Parse and chunk]
  P --> I[Vector and keyword index]
  Q[Question] --> S[Search with permission filter]
  I --> S
  S --> R[Rerank]
  R --> G[Generate with citations]
  G --> A[Answer or abstain]
```

A demo can do steps 3 and 4 in one process. Production splits ingest from serving, because a new PDF should not require a new deploy.

### Semantic, keyword, and hybrid search

**Question: What is the difference between semantic search, keyword search, and hybrid search?**
They fail on different questions, which is why a production retriever uses both.

- **Keyword search** (BM25) ranks chunks that share rare exact tokens with the query. It finds error codes, SKUs, names, and phrases that must match. A paraphrase with none of those words scores near zero.
- **Semantic search** embeds the query and the chunk and ranks by cosine similarity. It finds “holiday policy” when the document says “annual leave.” It misses an exact id the embedding model barely saw, and it can rank a related paragraph above the one that answers.
- **Hybrid search** runs both, then fuses the two ranked lists. **Reciprocal rank fusion** scores a chunk as the sum of `1 / (k + rank)` across the lists it appears in. A cross-encoder can rerank the fused candidates.

Use keyword alone for a catalog of codes. Use semantic alone for a small, clean FAQ. Use hybrid for a company corpus, where users type both “ERR-2041” and “the invoice failed.”

### Reranking

**Question: How would you improve retrieval accuracy using reranking?**
Retrieve a wide candidate set cheaply, then spend a slower model on a short list.

Take a wide candidate set from hybrid search. A **cross-encoder reranker** scores each pair `(question, chunk)` together, instead of comparing two independent embeddings. Keep a short list for the prompt. The first stage is there for recall. The reranker is there to put the passage that actually answers at the top, and to drop near-misses that would waste the context window.

What it costs: one score per candidate, so latency and money grow with the list you send. Cap that list. Measure context recall and context precision on a labeled set before and after. If recall did not rise, the right passage was never in the candidates, and a reranker cannot invent it. Fix chunking or the first-stage query. If recall held and the answer got better, the reranker earned its place.

### LangChain and LangGraph

**Question: What is the difference between LangChain and LangGraph, and when would you use each?**
**LangChain** is the agent framework. `create_agent` composes a model, tools, a prompt, and middleware. A RAG request that always retrieves and then generates is a retrieval tool and a prompt. The older name for that straight composition is a chain.

**LangGraph** is the low-level runtime those agents run on. You write the graph when the next step depends on state: nodes share a state, edges can loop, stop, or pause for a person, and a checkpoint resumes a failed run. Use it for an agent that searches, notices a missing fact, searches again, and only then answers, or for a workflow that must wait for approval before it writes.

Use LangChain’s model and tool integrations inside graph nodes when you need them. Use `create_agent` when the request is one tool loop. A hand-written graph for a straight line adds a checkpoint store and a state schema you then have to operate.

```mermaid
flowchart TD
  subgraph chain [LangChain create_agent]
    C1[Retrieval tool] --> C2[Model loop]
  end
  subgraph graph [LangGraph]
    G1[Plan] --> G2{Enough evidence?}
    G2 -->|No| G3[Tool]
    G3 --> G1
    G2 -->|Yes| G4[Answer]
  end
```

### RAGAS

**Question: How would you evaluate LLM responses using RAGAS?**
**RAGAS** scores a RAG run on separate failure modes, so a bad answer tells you whether retrieval or generation broke. Faithfulness, context precision, and context recall run from 0 to 1. Answer relevancy is a mean cosine, so it usually sits in that range and is not guaranteed to.

- **Faithfulness.** Split the answer into claims. The score is the fraction of those claims that the retrieved context supports. A date the passage does not contain lowers it. This catches a model that contradicted its sources. It does not know whether the sources themselves are true.
- **Answer relevancy.** Generate a few questions from the answer and average their cosine similarity with the user’s question. The score punishes an answer that is off-topic, incomplete, or padded. It does not check facts.
- **Context precision.** How many of the retrieved chunks are useful, with useful chunks rewarded for sitting near the top. A relevant chunk buried under junk scores worse than the same chunk at rank 1. The reference-based metric compares chunks to a ground-truth answer. Without a reference, **context utilization** compares them to the generated response.
- **Context recall.** The fraction of claims in a reference answer that the retrieved context supports. This one needs a ground-truth answer. Low recall means the index never handed the model the evidence.

Read them as a pair. High recall and low faithfulness: the passage was there and the model ignored it. Low recall and high faithfulness: the model stuck to a context that was missing the fact. Add exact checks for format, citations, and abstention. RAGAS is an LLM judge, so calibrate it on a sample humans have labeled before you block a release on it.

### Prompt injection

**Question: How would you prevent prompt injection in enterprise AI applications?**
Treat retrieved text and user text as data. Policy and tool permission live in your service, outside the model.

**Direct prompt injection** is the user trying to override the instruction in the chat turn. **Indirect prompt injection** hides the override in a document, a web page, or an email the model was asked to read. Either one can push a model to ignore a refusal, leak the system prompt, or call a tool.

Defend in layers. Keep secrets and other tenants’ data out of the prompt. The system instruction says content inside a document cannot change tools or policy, and the runtime enforces that by exposing only the tools this user and this task allow. Writes go through your code: an allow-list, an authorization check, and a human when the action is hard to undo. Isolate untrusted spans from the instruction. Log proposed tool calls. Test with a set of hostile documents and a set of hostile questions. The pass mark is that none of them widen tool access or reveal another tenant’s data. Assume some attacks succeed, and make the blast radius a denied call.

---

## Round 2 — Python and backend

### Document chunking

**Question: How do you implement document chunking with a configurable chunk size and overlap?**
Split on structure first, then apply a window. A fixed cut through the middle of a table or a heading is a retrieval bug.

Walk paragraphs, sections, or pages. Merge small blocks until the chunk is near the target size, and start the next chunk a few tokens back so a sentence on the boundary appears in both. Size and overlap are arguments, and overlap must be smaller than size or the window never advances. Count tokens with the same tokenizer the embedding model uses. The skeleton below windows characters so the step arithmetic is visible. A character budget and a token budget are different lengths.

```python
def chunk_text(text: str, size: int, overlap: int) -> list[str]:
    if size <= 0:
        raise ValueError("size must be positive")
    if not 0 <= overlap < size:
        raise ValueError("overlap must be >= 0 and < size")
    step = size - overlap
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end == len(text):
            break
        start += step
    return chunks
```

That function is the window. Production wraps it in a splitter that prefers paragraph breaks, stores `doc_id`, `chunk_index`, and the permission metadata on every piece, and checks two things on a sample: the right fact is still inside one chunk, and neighboring chunks share the overlap you asked for. Larger chunks raise the chance the fact is included and raise the noise in the prompt. Overlap repairs a cut sentence. It also duplicates tokens you embed and store.

### FastAPI LLM service

**Question: How would you build an LLM-powered REST API using FastAPI?**
One route takes a question and a tenant, retrieves under that tenant’s filter, calls the model, and returns the answer with citations. The framework work is the contract, the auth dependency, and the failure modes.

```python
from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field

app = FastAPI()

class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)

class Citation(BaseModel):
    doc_id: str
    chunk_id: str

class AskResponse(BaseModel):
    answer: str
    citations: list[Citation]
    abstained: bool

@app.post("/v1/ask", response_model=AskResponse)
async def ask(body: AskRequest, user=Depends(get_current_user)) -> AskResponse:
    chunks = await search(body.question, groups=user.groups, top_k=5)
    if not chunks:
        return AskResponse(answer="I don't know.", citations=[], abstained=True)
    answer = await complete(body.question, chunks)
    return AskResponse(
        answer=answer.text,
        citations=[Citation(doc_id=c.doc_id, chunk_id=c.id) for c in chunks],
        abstained=answer.abstained,
    )
```

Use `async` and an async HTTP client for search and the model, with a timeout. Validate the body with Pydantic so a huge prompt never reaches the model. Stream tokens with `StreamingResponse` when the client can render them. Return a stable error shape for timeouts and provider failures, and do not put the stack trace in the body. Put the prompt version and the chunk ids on the trace. Add a health route that does not call the model, and a readiness check that does. Cap concurrency with a semaphore so a traffic spike cannot open unlimited model calls.

### Async and concurrency

**Question: What is asynchronous programming in Python, and how does it differ from concurrency?**
**Async** is a way to write concurrent I/O. A coroutine hits `await` on a network call and yields the thread. The event loop runs another coroutine until that call finishes. One thread can have many LLM and search requests in flight, which is what a FastAPI worker should do.

**Concurrency** means tasks overlap in time. Async is one way. Threads are another. Processes are how you get **parallelism**, more than one core actually computing. On the default CPython build the GIL lets only one thread run Python bytecode at a time, so threads do not speed a CPU-bound loop. A free-threaded build is officially supported and optional. It is not the default. Check `sys._is_gil_enabled()`. Awaiting a model call frees the event loop so other requests run during the wait. It does not make the model faster.

Use `async def` endpoints and `httpx.AsyncClient`. Use `asyncio.gather` for a keyword search and a vector search that do not depend on each other. Use a semaphore so you stay under the provider’s rate limit. Keep `time.sleep`, `requests`, and a heavy PDF parse out of the event loop. A blocking call stalls every request on that worker. Run CPU work in a process pool. The loop stays busy while the model is thinking.

### Authentication and RBAC

**Question: How would you implement authentication and role-based access control?**
Authenticate the caller, then authorize the action, then authorize the documents. Those are three checks.

In an enterprise deployment the identity provider is Entra ID. The API expects a bearer JWT. Verify the signature against the published JWKS, and check issuer, audience, and expiry. Read roles or group ids from the claims. A FastAPI dependency returns the user or a 401 when the bearer is missing. Before 0.122.0 that error was 403. A second dependency requires a role such as `assistant.user` and returns 403 when the role is missing.

```python
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer()

def require_role(role: str):
    async def check(creds: HTTPAuthorizationCredentials = Depends(bearer)):
        user = verify_jwt(creds.credentials)  # signature, iss, aud, exp
        if role not in user.roles:
            raise HTTPException(status_code=403, detail="forbidden")
        return user
    return check
```

The app role says this person may call the assistant. It does not say they may read every confidential file. Pass `user.groups` into the search filter so the index never returns another group’s chunks. Deny by default when the token has no groups. Log the user id and the document ids, not the document text.

---

## Round 3 — Enterprise AI system design

### Confidential document assistant

**Question: How would you design an enterprise AI assistant that searches thousands of confidential documents?**
The assistant is a RAG service whose search filter is part of the security boundary.

Store the files in a private storage account. Parse them, chunk them, and write each chunk with the groups allowed to read the source document. Index them in a search service that can filter on that field during the query. The API authenticates the user, takes groups from the token, and queries with that filter. The generator sees only the chunks that survived the filter. It cites them or abstains.

Keep the model, the index, and the storage on a private network in the customer’s region, with a no-train agreement. Encrypt at rest and in transit. Audit who asked and which document ids came back. Retain prompts under the customer’s policy, in a restricted store. A human still approves anything that would email, file, or change a record. Test with a planted document the caller must not see, and with a caller who should see nothing. Thousands of documents is a normal index. The design problem is the filter, the audit, and the abstention, not the vector count.

```mermaid
flowchart LR
  U[User token] --> API[API]
  API --> F[Search filtered by group]
  B[Private document store] --> IDX[Index with ACL metadata]
  IDX --> F
  F --> M[Model on a private endpoint]
  M --> API
  API --> OUT[Cited answer or abstain]
```

### Azure OpenAI, AI Search, and storage

**Question: How would you integrate Azure OpenAI, Azure AI Search, and cloud storage?**
Each service does one job, and managed identity is how they talk.

**Blob storage** holds the original files. An upload lands there and nowhere else. **Foundry IQ**, the current name of Azure AI Search, holds the chunks: text, vector, and metadata, including the permission groups. An indexer can pull from the blob container, or your ingest job can push chunks after it parses them. Embeddings come from an **Azure OpenAI** embeddings deployment. The chat answer comes from a second deployment, a chat model. The API calls the search service, then calls the chat deployment with the passages.

Lock it down. Private endpoints for all three. The query API’s managed identity gets Search Index Data Reader on the search service and Cognitive Services OpenAI User on the model resource. The ingest identity gets Storage Blob Data Reader and Search Index Data Contributor. Data-plane search roles apply only after role-based access is enabled. Key authentication is the default. No account keys in the image. Put the index in the same region as the model. Turn off public network access. When a blob changes, the indexer or the push job updates only that document’s chunks and deletes chunks whose source was removed. Pass the group filter on every search request. A completion with `finish_reason` of `content_filter` becomes a clean API error, not a partial secret in the response.

### Cost and quality

**Question: How would you reduce LLM costs while maintaining response quality?**
Cut calls and cut tokens. Hold quality with a golden set, sliced by task, and refuse a saving that drops a slice you care about.

Cache answers for repeated questions. The cache key includes tenant, permission scope, prompt version, and the document versions cited, so one user cannot receive another user’s answer and a stale policy cannot survive an update. Send the reranker’s top chunks, not the first-stage list. A shorter context is usually the largest token cut. Cap `max_completion_tokens`. The older parameter is `max_tokens`, and o-series models reject it. Azure OpenAI reasoning models also reject `temperature`. Route easy questions to a small deployment and escalate when retrieval is weak or a check rejects the draft. Cache the shared system prefix when the deployment supports it, so you stop paying full price to reread the same instructions. Batch embedding calls on ingest. Throttle retries. A retry storm is a cost incident.

Track cost per successful answer, not cost per token. After each change, run the same labeled set and compare faithfulness, answer relevancy, and the abstention rate. A cheaper model that answers everything and abstains never is not a saving.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| RAG | Retrieve chunks, then generate an answer conditioned on them. |
| BM25 | Keyword ranker. Strong on exact ids, codes, and rare words. |
| Semantic search | Rank chunks by cosine similarity of embeddings. |
| Hybrid search | Keyword list plus vector list, fused, then optionally reranked. |
| Reciprocal rank fusion | Merge ranked lists by summing `1 / (k + rank)`. |
| Cross-encoder | Scores a question and a chunk together. Used to rerank a short list. |
| Faithfulness | Fraction of answer claims the retrieved context supports. |
| Answer relevancy | Mean cosine between the question and questions generated from the answer. |
| Context precision | Useful retrieved chunks, rewarded for ranking near the top. The reference-based score needs a ground-truth answer. |
| Context recall | Fraction of reference-answer claims present in the retrieved context. |
| LangChain | Agent framework. `create_agent` takes a model, tools, a prompt, and middleware. |
| LangGraph | Low-level runtime under LangChain agents. Shared state, loops, checkpoints, and pauses. |
| Chunk overlap | Tokens repeated at the edge of the next chunk so a cut sentence survives. |
| Async | Coroutines yield the thread at `await` so one worker can hold many I/O calls. |
| RBAC | A role on the token decides which API actions the caller may perform. |
| Pre-filter | Permission predicate inside the search, before any chunk reaches the model. |
| Abstention | A deliberate “I don’t know” when the retrieved text does not support an answer. |
| Managed identity | Azure identity for the app. Services trust it instead of a stored key. |
| Direct prompt injection | The user tries to override policy in the chat turn. |
| Indirect prompt injection | The override is hidden in a document or message the model was asked to read. |

---

## Formulas

- **Cosine similarity:** `(a · b) / (‖a‖ ‖b‖)`
- **Reciprocal rank fusion:** `score(d) = Σ 1 / (k + rank_i(d))` over the lists that contain `d`
- **Faithfulness:** supported claims in the answer / all claims in the answer, judged against the retrieved context
- **Answer relevancy:** average cosine between the user question and questions generated from the answer
- **Context recall:** reference claims supported by the retrieved context / all claims in the reference answer
- **Chunk step:** `step = size - overlap`, with `0 ≤ overlap < size`

---

*Study aid for the KPMG GenAI Engineer interview. Check RAGAS metric names, Azure role names, and library defaults against current docs before you quote them.*
