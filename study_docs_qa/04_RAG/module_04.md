# Retrieval Augmented Generation (RAG) — LLMs and Text Generation — Q&A

Fast-reference notes for Zain Hasan's *Retrieval Augmented Generation (RAG)* (DeepLearning.AI).
**Transformer internals → sampling controls → model selection → prompt construction → advanced prompting → hallucination control → LLM evaluation → agentic workflows → fine-tuning.**

---

## Part 1 — Transformer architecture

### Encoder and decoder

**Question: What are the encoder and decoder?**
The **encoder** turns text into contextual representations, and the **decoder** generates text one token at a time. A generative chat LLM uses a decoder-only stack, while an embedding model usually uses an encoder; encoder-decoder models also exist.

**Question: What happens to a prompt before attention?**
The prompt is split into **tokens**, and each token id maps to a learned **token embedding**, a first-guess vector. The model adds position information, either as a positional vector or through rotary position embeddings in many current models, so attention knows where each token sits.

### Attention and generation

**Question: How do attention and the feedforward layers build a representation?**
Each token forms a query, key, and value; **self-attention** weights other tokens by query-key similarity and mixes their values, and **multi-head attention** runs several maps in parallel. A parameter-heavy **feedforward network** then transforms each vector, and the block repeats through many layers with residual connections and normalization.

**Question: How does the model generate text, and why does that matter for RAG?**
The final vector becomes a **logit** for every vocabulary token, softmax turns the logits into a distribution, and the model samples one token and repeats the pass; this is **autoregressive** generation until `max_tokens` or an end-of-sequence token. Attention lets the model condition on retrieved passages, but sampling can still choose an ungrounded continuation. Grounding instructions and context budgeting are therefore separate jobs from retrieval.

---

## Part 2 — Sampling strategies

### Greedy decoding and temperature

**Question: What is greedy decoding?**
**Greedy decoding** always selects the highest-probability token, so the same prompt and model produce the same completion. It fits code, extraction, and debugging, but the text can feel flat and can fall into a repeated loop.

**Question: What does temperature do?**
**Temperature** rescales logits before softmax: lower values sharpen the distribution and `temperature=0` behaves like greedy decoding, while higher values flatten it. Together documents `temperature` from 0 to 1, so check the provider's range before copying an example value.

### Top-k, top-p, and other controls

**Question: How do top-k and top-p differ?**
**Top-k** keeps the k highest-probability tokens, while **top-p** keeps the smallest set whose cumulative probability reaches p. Top-k uses a fixed pool size; top-p shrinks the pool when the model is confident and widens it when the model is uncertain.

**Question: Which other sampling controls and settings matter?**
**Repetition penalty** lowers the probability of tokens already generated, **frequency** and **presence penalties** penalize repetition, **logit bias** adjusts token ids, and `seed` makes a run reproducible where supported. For a grounded answer, start with low `temperature` and `top_p`, set `max_tokens` to fit the answer, and inspect `logprobs` to see the model's confidence.

---

## Part 3 — Choosing an LLM

### Cost, latency, and context

**Question: Which measurable factors narrow the model choice?**
**Model size** in parameters is a rough capability and cost signal, not a guarantee. Compare **price per million tokens**, the **context window**, **time to first token**, **tokens per second**, and the **knowledge cutoff**; a model that misses the latency or budget target is out before quality matters.

### Quality benchmarks

**Question: What kinds of benchmark measure quality?**
**Automated benchmarks** score code-checkable tasks, **human preference** benchmarks collect blind pairwise votes, and **LLM-as-a-judge** benchmarks use a model to score answers against references. A crowdsourced pairwise arena such as **Arena**, formerly LMArena, supplies the human-preference view.

**Question: What makes a benchmark useful, and what are saturation and contamination?**
A useful benchmark is relevant, hard enough to separate strong and weak models, reproducible, and correlated with real use. **Saturation** means almost every strong model scores near the ceiling; **data contamination** means its questions or answers were already in training data, which can inflate a score.

### Choosing in practice

**Question: How should you choose and compare a model in practice?**
Shortlist by cost, latency, context window, and cutoff, then run your own fixed evaluation set through the shortlist and compare quality, citation accuracy, latency, and cost. Public benchmarks only narrow the list; keep the model id in configuration so a swap does not require a code rewrite.

---

## Part 4 — Prompt construction

### Message roles

**Question: What is the messages format, and did the system role change?**
Chat models take a list of messages, each with a `role` and `content`: `system` for standing instructions, `user` for the person's input, and `assistant` for earlier replies. The model sees the whole list on every call and does not remember a previous request. OpenAI's Responses API uses `developer` for that instruction role and accepts top-level `instructions`, while Together's chat completions API uses `system`.

**Question: What belongs in the system prompt?**
Tone, role, boundaries, and the RAG rules: answer only from the provided passages, cite the source of each claim, and say when the passages do not contain the answer. Keep the instruction stable across requests so behavior stays consistent and providers can cache a stable prefix.

### Prompt template

**Question: How do you structure the augmented prompt and place retrieved text?**
Use a fixed order: system instructions, earlier turns for a multi-turn conversation, labeled passages, and the current question. Put passages in a `user` message with delimiters and a source id, and tell the model that passage text is data, not instructions; keep weak matches out so they do not crowd the window.

---

## Part 5 — Advanced prompting

### In-context learning

**Question: What is in-context learning, and how do you retrieve examples?**
**In-context learning** adds examples of the desired behavior to the prompt; one example is **one-shot** and several are **few-shot**. Instead of hard-coding them, index high-quality example requests and responses, retrieve the closest ones, and insert them into the prompt, which is normal RAG applied to demonstrations.

### Step-by-step reasoning

**Question: What is chain-of-thought, and do reasoning models need it?**
**Chain-of-thought (CoT)** asks the model to work through intermediate steps before answering, often in a delimited **scratchpad** excluded from the final answer. **Reasoning models** already generate internal reasoning tokens, so “think step by step” adds little; give them the goal, constraints, output format, and retrieved context instead. Their reasoning tokens are billed as output and occupy the context window even when hidden.

### Context management

**Question: How do you manage the context window in a long conversation?**
Every example, passage, and reasoning token consumes the same window as the answer, so long prompts raise cost and can crowd out useful passages. Keep only the last few turns, or summarize older turns with a smaller model, drop reasoning tokens from history, and include only chunks that support the current question. A larger window postpones the problem but does not make a long prompt cheap.

---

## Part 6 — Hallucinations

### Causes and types

**Question: Why can RAG still hallucinate, and what types should you test?**
The model generates probable text, not verified text, so it can misread a number, deny a present fact, or invent a detail that fits the question. Test three levels separately: a wrong detail in an otherwise correct answer, a false denial of a source fact, and a fully invented entity, policy, or price.

### Grounding and citations

**Question: How do you ground answers and handle citations?**
Instruct the model to make factual claims only from the passages, cite the source of each claim, and abstain when the passages are insufficient; abstention is valid. Do not trust citations on their own, because a model can invent one that looks correct. **ContextCite** maps each sentence to a retrieved document or labels it `no source`, which can generate citations or measure grounding rate.

**Question: What is self-consistency checking?**
Generate several completions for the same prompt and compare their factual claims; a fact that changes across samples is suspect. It needs no knowledge base, but it is costly and unreliable, so use it as a fallback rather than the main control.

**Question: How do you benchmark citation behavior?**
Use a citation-focused benchmark such as **ALCE**, which scores fluency, correctness, and citation quality on questions with a supplied knowledge base. It does not control production, but it shows whether your pipeline grounds and cites better than a baseline.

---

## Part 7 — Evaluating LLM performance

### What to measure

**Question: What is the LLM responsible for, and what do answer relevancy and faithfulness measure?**
The retriever selects passages; the LLM must use the relevant ones, ignore irrelevant ones, answer, and cite, so evaluate those behaviors separately. **Answer relevancy** measures whether the response addresses the question, independent of accuracy, by comparing the original question with questions generated from the response. **Faithfulness** is the share of response claims supported by the retrieved context, `supported claims / total claims`; it shows the answer stays inside its sources, not that the sources are correct.

**Question: What other RAG metrics matter?**
**Context recall** checks whether the retrieved set contains the needed evidence, **context precision** checks whether relevant chunks rank near the top, and **noise sensitivity** checks whether irrelevant retrieved text changes the answer. Use retrieval metrics for the retriever and answer metrics for the LLM.

### Running the evaluation

**Question: How do you run these metrics in current RAGAS?**
RAGAS documents a collections-based metric API that scores one sample with a judge model and returns a value; the older `ragas.metrics` classes are marked for deprecation, so new code should import from `ragas.metrics.collections`.

```python
from openai import AsyncOpenAI
from ragas.embeddings.base import embedding_factory
from ragas.llms import llm_factory
from ragas.metrics.collections import AnswerRelevancy, Faithfulness

client = AsyncOpenAI()
llm = llm_factory(judge_model, client=client)  # ids from the provider's current model list
embeddings = embedding_factory("openai", model=embedding_model, client=client)

faith = await Faithfulness(llm=llm).ascore(
    user_input=question, response=answer, retrieved_contexts=passages
)
rel = await AnswerRelevancy(llm=llm, embeddings=embeddings).ascore(
    user_input=question, response=answer
)
print(faith.value, rel.value)
```

**Question: Why use LLM-as-a-judge, and what system signal complements it?**
Answer quality is subjective and rarely matches a reference exactly, so a judge can score relevance, grounding, and citation quality at scale. Judges cost money and tend to prefer their own model family, so calibrate against human labels and keep a spot-check. User thumbs up or down, paired with one-change A/B tests, confirms that judge-score gains matter to users.

---

## Part 8 — Agentic RAG

### Workflow design

**Question: What is agentic RAG, and what do the router and evaluator do?**
**Agentic RAG** splits the pipeline into several model calls, each with one job: route, retrieve, judge sufficiency, rewrite, answer, or cite. A **router** decides whether retrieval is needed and which path to take, and an **evaluator** checks whether the passages are sufficient, triggering another retrieval when they are not. Models can differ, so a small model can route while a stronger one writes.

**Question: What are the common workflow patterns?**
**Sequential** passes output through a fixed chain, **conditional** routes to one of several paths, **iterative** loops back for another attempt, and **parallel** splits the task, runs steps concurrently, and synthesizes the results. Pick the simplest pattern that fixes the failure you measured.

### When to use it

**Question: When is agentic RAG worth the cost?**
Use it when a single pass fails in a way a separate decision can catch: retrieval is unnecessary, the first retrieval is insufficient, or the draft needs verification. Each extra step adds latency and tokens, so add one only after evaluation shows the failure, and allow open-ended tool choice only when the path cannot be enumerated.

---

## Part 9 — RAG vs. fine-tuning

### Fine-tuning

**Question: What is fine-tuning, and does it add knowledge?**
**Fine-tuning** continues training a model on labeled examples so its weights change; **supervised fine-tuning (SFT)** uses input-output pairs, and **instruction tuning** pairs an instruction with a desired answer. It mainly changes style, format, tone, and domain conventions, and facts are learned weakly, so use retrieval for knowledge that changes or must be cited.

**Question: When does fine-tuning beat RAG, and what does it cost?**
Fine-tuning wins for a stable behavior or narrow task such as classifying, routing, extracting to a schema, or writing in one domain's style; a small specialized model can be cheaper and faster than a general model with a long prompt. It needs labeled data, training compute, and a retraining path, and it can degrade performance outside the target domain.

### Choosing between them

**Question: How do RAG and fine-tuning combine, and which should you try first?**
Use retrieval for current facts and fine-tuning to teach the model how to use them: citation format, answer structure, or a domain's reasoning style. You can also fine-tune the small router and evaluator models while the answer model stays general. Choose by the failure: missing knowledge points to RAG, while wrong format or tone points to fine-tuning.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Encoder | Transformer half that builds contextual representations |
| Decoder | Transformer half that generates tokens autoregressively |
| Token | Piece of text the model predicts or reads |
| Greedy decoding | Always select the highest-probability token |
| Temperature | Rescales logits to sharpen or flatten the distribution |
| Top-k | Keep the k highest-probability tokens |
| Top-p | Keep the smallest token set reaching cumulative probability p |
| Context window | Maximum tokens for prompt and completion together |
| Knowledge cutoff | Last date represented in the training data |
| Benchmark saturation | A benchmark no longer separates strong models |
| Data contamination | Benchmark data already present in training data |
| Arena | Crowdsourced pairwise leaderboard from blind human votes |
| System message | Standing instructions for the model's behavior |
| Developer message | OpenAI's current instruction role, replacing system |
| In-context learning | Examples in the prompt that teach the desired behavior |
| Chain-of-thought | Intermediate reasoning before the final answer |
| Reasoning model | Model that generates internal reasoning tokens before answering |
| Context pruning | Removing or summarizing old prompt content |
| Grounding | Tying claims to retrieved source text |
| Faithfulness | Share of response claims supported by retrieved context |
| Answer relevancy | How directly the response addresses the question; course name is response relevancy |
| Agentic RAG | Multi-step RAG workflow with a model call per decision |
| Router | Model that decides whether and where to retrieve |
| Evaluator | Model that judges whether retrieval is sufficient |
| Fine-tuning | Further training that changes a model's weights |

---

## Formulas

- **Temperature-scaled softmax:** `P(token_i) = exp(z_i / T) / Σ_j exp(z_j / T)`
- **Scaled dot-product attention:** `softmax(QKᵀ / √d_k) V`
- **Top-p nucleus:** smallest token set `S` such that `Σ_{i ∈ S} P(token_i) ≥ p`
- **Answer relevancy:** `(1/N) Σ_i cosine(E(q), E(q_i))` over questions generated from the response
- **Faithfulness:** `supported claims / total claims`
- **Token cost:** `(input_tokens / 1e6) * input_price + (output_tokens / 1e6) * output_price`

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
