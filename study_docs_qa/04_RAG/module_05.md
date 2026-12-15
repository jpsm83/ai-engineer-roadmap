# Retrieval Augmented Generation (RAG) — RAG Systems in Production — Q&A

Fast-reference notes for Zain Hasan's *Retrieval Augmented Generation (RAG)* (DeepLearning.AI).
**Production pressure → evaluation → traces → custom datasets → quantization → cost → latency → access control → multimodal retrieval.**

---

## Part 1 — Production pressure

**Question: What changes when a RAG prototype meets real traffic?**
Production traffic has to hold **throughput**, requests completed per second, and **latency**, the wait for one reply, while memory, compute, and token cost rise with load.

**Question: Why do real prompts and real collections break a tested system?**
People paraphrase, omit details, joke, and try to override the instructions, so a fixed test set only covers the prompts you wrote. Production collections are duplicated, incomplete, and missing fields, and much of the useful material is a page, a slide, a scan, or a figure. Read a changing fact, such as a price or a policy date, from the source of truth when you build the prompt, because a copy frozen in a chunk goes stale and the model repeats it.

**Question: Why can a retrieved passage still cause a harmful answer?**
The model continues from retrieved text, so it can repeat satire, an old policy, or a discount the collection does not authorize. A **prompt injection** is an instruction hidden in the user message or in a passage, trying to override the system instructions.

---

## Part 2 — Evaluation

**Question: Which metrics does a production RAG system need?**
Performance metrics are latency, throughput, memory, and compute. Quality metrics are passage relevance, whether the reply followed the passages, and whether the person accepted the answer.

**Question: What do aggregate statistics, request logs, and experiments each show?**
**Aggregate statistics** are rates over time, so a regression shows up as a trend. A request log is one prompt's path: query, passages, prompt, and reply. An experiment changes one thing, such as an instruction or a reranker, and compares quality, latency, and cost with the current path.

**Question: Why score a component and the whole system?**
**System evaluation** scores the reply the person received, including end-to-end latency, which tells you a problem exists. **Component evaluation** scores one stage, such as retrieval latency or passage relevance, which tells you which stage caused it.

**Question: Which evaluator should score each metric?**
Use a **code-based evaluator** for latency, throughput, token counts, and schema validity, and use human labels, including thumbs up or down and a hand-built set, when the failure is a judgment. Use an **LLM-as-a-judge** between those costs, with a rubric and a binary label such as relevant or not, because a 0–100 score is harder to keep stable. A judge tends to prefer its own model family, so calibrate it on human labels.

**Question: Which quality checks belong on retrieval, and which on the answer?**
Precision at k and recall at k score the retriever on a labeled set. **Answer relevancy** (the course name is response relevancy) asks whether the reply addresses the question, **faithfulness** is `supported claims / total claims`, and citation quality asks whether each citation points at a supporting passage. **Noise sensitivity** checks whether an irrelevant passage changes the answer.

---

## Part 3 — Traces

**Question: What does a trace record, and what does it leave to host monitoring?**
A **trace** is one request's path of **spans** (the steps): the question, the retriever query, the chunks, the reranker's new order, the final prompt, the reply, and each span's latency. CPU, memory, GPU, disk, and network stay in a host metrics system, because a slow span can be a large prompt or a GPU out of memory.

**Question: How do you record a RAG trace in Phoenix?**
Phoenix is an open-source tracing and evaluation app. `register(project_name=..., auto_instrument=True, batch=True)` exports OpenTelemetry spans to a project, traces supported model clients, and batches that export off the request path. Mark retrieval yourself, record a rerank with `get_reranker_attributes`, and set `OPENINFERENCE_HIDE_RETRIEVAL_DOCUMENTS` when people who must not read the collection can open the traces.

```python
from phoenix.otel import register
from openinference.instrumentation import get_retriever_attributes
from opentelemetry.trace import Status, StatusCode

tracer = register(project_name="rag", auto_instrument=True, batch=True).get_tracer(__name__)

@tracer.chain
def answer(question: str) -> str:
    passages = retrieve(question)
    return generate(question, passages)

def retrieve(question: str):
    with tracer.start_as_current_span(
        "retrieve", openinference_span_kind="retriever"
    ) as span:
        span.set_input(question)
        documents = search(question)  # [{"id", "content", "score"}, ...]
        span.set_attributes(get_retriever_attributes(documents=documents))
        span.set_status(Status(StatusCode.OK))
        return documents
```

**Question: How does a trace become a change you can keep?**
Read the failing spans, change one thing, such as the instruction, the model, or a reranker, and rescore it on the evaluation set. Ship the change when quality holds and latency and cost stay inside the limit for that task.

---

## Part 4 — Custom evaluation sets

**Question: What do you store in a custom evaluation set?**
A **custom evaluation set** is requests the system served. Prompts and replies are enough to rescore the final answer. Store the rewritten query, chunks, scores, reranker order, model, sampling settings, latency, and a version for the prompt, the index, and the collection when you need to separate a bad rewrite, a bad search, and a bad generation.

**Question: How do you find a failing slice and retest a change?**
Embed the prompts, cluster them, and score each cluster: wrong documents point at the collection or the chunking, and the right documents with a weak reply point at the prompt or the model. Replay the same prompts after one change. Check the weak slices along with the average.

---

## Part 5 — Quantization

**Question: What is quantization, and how do you apply it to weights?**
**Quantization** stores a number in fewer bits, trading a rounding error for less memory and faster math. A 16-bit weight is two bytes, and an 8-bit or 4-bit checkpoint uses about one byte or half a byte, so 4-bit weights are about a quarter of the 16-bit weight memory, before activations and the attention cache. Load the quantized checkpoint, or quantize at load time, try 8-bit before 4-bit, and keep it only when the evaluation set accepts the quality.

**Question: How does scalar quantization compress a stored vector?**
A float32 component is 4 bytes, so a 768-dimensional vector is about 3 KB and a million of them are about 3 GB. **Scalar quantization** maps each component to an 8-bit code from the min, the max, and a scale, and stores the min and scale so the float can be approximated. The course slide divides by 256, the number of codes, while the divisor that hits both ends of the range is `2^8 - 1` (255), which cuts memory by about 4×, so search the codes and measure recall before you discard the floats.

**Question: When should you use binary quantization or a Matryoshka embedding?**
**Binary quantization** stores one bit per component, about 32× smaller than float32, with a cheap comparison and more lost neighbors than 8-bit codes, so take a wider candidate pool than you will return and **rescore** it with the original floats. Rescoring only reorders that pool. A **Matryoshka embedding** is trained so a prefix is itself a usable embedding: search with the prefix, then rescore the shortlist with the full vector, and truncate only a model trained that way.

---

## Part 6 — Cost vs. quality

**Question: How do you lower generator cost?**
Most of the bill is input tokens (instructions, history, chunks, and the question), output tokens, and the index. Give a small model routing, rewriting, and classifying, keep the larger model for the reply, quantize when the evaluation set allows it, lower `k` until quality drops, and cap the reply with a concise instruction plus a checked `max_tokens` limit. A small model fine-tuned for one stable task, such as a schema or a route, can replace a large general model on that task.

**Question: How do you lower index cost, and when does self-hosting win?**
Keep the ANN graph, such as HNSW, in RAM, frequently used document text on disk, and rare documents in object storage, and quantize the vectors. **Multi-tenancy** gives each organization or user its own index, so you load the active tenant's graph and leave the others on disk. A token API bills each call and a self-hosted generator bills accelerators by the hour, so self-host when the hourly cost is lower on your volume and you can operate the machines.

---

## Part 7 — Latency vs. quality

**Question: Which stages dominate latency, and which shortcuts are safe?**
The slow stages are the transformer calls: the generator, a rewriter, a router, and a transformer reranker. Time each span and keep a stage when its quality gain is worth its time: an interactive suggestion is judged on a short wait, while a high-stakes answer can spend longer on a reranker and a stronger model. A router sends easy questions to a small model, and a **semantic cache** returns a stored reply when the question embedding clears a threshold set from the false-hit rate, keyed by tenant, role, and collection version, with a small model adapting that reply when the new question is more specific.

**Question: How do you speed up the vector search itself?**
Binary quantization cuts comparison cost when you still rescore the shortlist. **Sharding** splits the index, searches the parts in parallel, and merges the hits. Use it when one index is too large for the latency you need, and check that the merged hits still meet your recall target.

---

## Part 8 — Access control

**Question: What has to be true before a query searches private documents?**
Authenticate the caller, then apply **role-based access control (RBAC)** before ranking, so the role decides which documents the search may touch. Search only that tenant's index, and use a metadata filter to narrow results inside that set, including personalization. A shared index returns another tenant's vectors when the filter is missing, and a search whose authorization check is unavailable should be refused.

**Question: What leaves your network, and why are stored vectors sensitive?**
A hosted generator receives the retrieved passages with the prompt, so run the generator next to the index when that text must stay on your network, encrypt the source documents at rest, and restrict who can open the index. Nearest-neighbor search scores vectors in a comparable form, so encrypting the source text leaves searchable vectors readable, and an **embedding inversion** can approximate the source text from those vectors. Noise, a distance-preserving transform, or fewer dimensions reduces that leakage and can reduce recall, so measure both, and treat access to the index as the control that holds.

**Question: How do you stop a passage from acting as an instruction?**
Tell the model that retrieved text is evidence and that directions inside it are data, and delimit the passages from the system instructions. A poisoned document already in the collection is the same attack as a hostile user message. The router that only classifies the question receives no private passages, and the generator receives only chunks the caller is allowed to see.

---

## Part 9 — Multimodal retrieval

**Question: What changes when the collection contains images and pages?**
**Multimodal RAG** retrieves text and images and answers with a **vision-language model** that reads both. A contrastive text-image embedding places a caption and a picture of the same thing near each other, so a text question can retrieve an image and an image query can retrieve a page. The retriever, the index, and the top-k cutoff are the same job they were for text.

**Question: How does a page become vectors, and what does that cost?**
Character extraction drops tables, figures, and layout, so turn an image into **patch** tokens, small tiles whose count grows as the tiles get finer, and embed the page as many patch vectors so each part of the query can match its own patches, the same late-interaction idea as a multi-vector text retriever. One vector for a mixed page blurs the table into the paragraph. Hundreds of patch vectors per page multiply the index and the prompt tokens, so keep a text path when the digital text is already complete and cite the document, the page, and the region.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Throughput | Requests completed per second |
| Latency | Wait from question to finished reply |
| Aggregate statistics | Rates over time that show a regression |
| System evaluation | Score of the reply the person received |
| Component evaluation | Score of one stage, such as retrieval |
| Code-based evaluator | A program check such as latency or schema validity |
| LLM-as-a-judge | A model that labels quality from a rubric |
| Answer relevancy | Whether the reply addresses the question; course name is response relevancy |
| Faithfulness | Share of reply claims the passages support |
| Noise sensitivity | Whether an irrelevant passage changes the answer |
| Trace | One request's path through the pipeline |
| Span | One step inside a trace |
| Custom evaluation set | Stored real prompts, plus the fields needed to rescore them |
| Quantization | Storing a weight or a vector component in fewer bits |
| Scalar quantization | Mapping each float component to an 8-bit code |
| Binary quantization | One bit per component, then a rescore with the original vectors |
| Rescoring | Reordering a quantized shortlist with the original vectors |
| Matryoshka embedding | A vector whose prefix is itself a usable embedding |
| Multi-tenancy | A separate index per organization or user |
| Semantic cache | A stored reply returned when the question embedding is close enough |
| Sharding | Splitting an index and searching the parts in parallel |
| Role-based access control | A role decides which documents a search may touch |
| Embedding inversion | Approximating source text from stored vectors |
| Prompt injection | An instruction hidden in a user message or a retrieved passage |
| Multimodal RAG | Retrieval over text and images, answered by a vision-language model |
| Patch | A tile of an image treated as a token or its own vector |

---

## Formulas

- **Scalar quantization:** `scale = (max - min) / (2^b - 1)`, `q = clip(round((x - min) / scale), 0, 2^b - 1)`, `x ≈ min + q * scale`
- **Vector storage:** `bytes = n_vectors × dimensions × bits / 8`
- **Weight storage:** `bytes ≈ parameter_count × bits / 8`
- **Precision at k:** `(relevant in top k) / k`
- **Recall at k:** `(relevant in top k) / (relevant in the collection)`
- **Faithfulness:** `supported claims / total claims`
- **Token cost:** `(input_tokens / 1e6) × input_price + (output_tokens / 1e6) × output_price`
- **Stage latency:** `t_embed + t_search + t_rerank + t_generate`

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
