# Accenture — AI/ML Engineer — Q&A

Fast-reference answers for the Accenture AI/ML Engineer interview.
**Classical ML → Transformers and prompting → RAG → enterprise deployment.**

Speak the first sentences. Use the diagram or the code when the interviewer asks you to go deeper.

---

## Round 1 — Technical

### Learning paradigms

**Question: What is the difference between supervised, unsupervised, and reinforcement learning?**
The difference is what the training signal is.

- **Supervised learning** fits inputs to labels. Classification: mail marked spam or not. Regression: a house price from its features. The loss compares the prediction to the label.
- **Unsupervised learning** has inputs and no labels. Clustering groups customers. PCA compresses correlated features. A language model’s next-token pretraining is self-supervised: the label is a piece of the input itself, not a human annotation.
- **Reinforcement learning** trains a policy that acts in a process. There is no correct answer per step, only a reward later. A game agent, a robot, or RLHF, where the reward comes from a model of human preference, are the examples. Credit assignment is the hard part: which action produced the reward.

### Support vector machines

**Question: How does a support vector machine work, and what is the kernel trick?**
A **support vector machine** finds a hyperplane that separates two classes with the largest margin. Only the points on the margin, the **support vectors**, define the boundary. Points far from it can move without changing the fit. When the classes overlap, a **soft margin** lets points sit inside the margin or on the wrong side, with a penalty `C`. Large `C` punishes errors and can overfit. Small `C` allows a wider margin and more errors.

The **kernel trick** separates data that are not linear in the original features. The decision depends on dot products. A kernel `K(x, z) = φ(x) · φ(z)` is that dot product in some larger space `φ`, computed without building `φ`. You replace every dot product in the dual SVM with `K`. A polynomial kernel builds products of features. An **RBF** kernel `exp(−γ ‖x − z‖²)` can separate curved clusters. The prediction is a sum over support vectors only: `f(x) = Σ α_i y_i K(x_i, x) + b`.

Scale the features first. SVM distance is meaningless when one column is in rupees and another is a fraction. For a large tabular dataset, gradient-boosted trees are usually a stronger and simpler default. Use an SVM when the data is small to medium, the feature space is numeric, and a kernel boundary is what you need.

### K-nearest neighbors

**Question: What is KNN? Does it require a training phase, and how does it make predictions?**
**K-nearest neighbors** predicts from the closest stored examples. It is a lazy learner. The training phase stores the points (and, in a serious implementation, builds an index). It does not learn weights.

To predict, compute the distance from the query to the stored points, take the `k` nearest, and aggregate. Classification is a majority vote. Regression is the mean of the neighbor targets. Weighting neighbors by inverse distance is a common improvement. Use an odd `k` in binary classification to avoid a tie.

Scale features before you compute distance, or the column with the largest units decides the neighbors. Small `k` follows noise. Large `k` approaches the global majority. Choose `k` with cross-validation. KNN gets worse as dimension grows, because distances become similar, and prediction scans the data unless you add a structure such as a ball tree. It is a strong baseline on small, well-scaled numeric sets. It is a poor fit for high-dimensional raw text or images.

### Stemming and lemmatization

**Question: What is the difference between stemming and lemmatization, and when would you prefer one?**
Both reduce a word to a shared form so “speak”, “speaks”, and “speaking” can match. They do it differently.

**Stemming** chops affixes with rules. The Porter stemmer maps “studies” to “studi”. It is fast, needs no dictionary, and produces strings that are not words. **Lemmatization** returns the dictionary **lemma** using a vocabulary and, ideally, the part of speech. “studies” becomes “study” as a verb and “study” as a noun. “better” can become “good”. It is slower and correct more often.

Prefer stemming for a large classical search index where speed matters and you never show the stem to a user. Prefer lemmatization when the token is shown, when you match against a lexicon, or when the language has a morphology that rules will mangle. For Indian languages, a generic English stemmer is the wrong tool. Use a language-specific analyzer or a subword tokenizer. Neural retrieval with embeddings often skips both, because the encoder already treats the variants as close. Stemming then adds little and can conflate unrelated words.

### Self-attention in the Transformer

**Question: What is the role of self-attention in the Transformer?**
**Self-attention** is how a token builds a new vector from the other tokens in the sequence. It replaces recurrence. Every position is scored against every position in one step, so a dependency between the first word and the last word does not have to travel through a chain of hidden states.

The token produces a query. Each token produces a key and a value. The softmax of the scaled query–key dots is a distribution over the sequence. The output is the weighted sum of the values. In a decoder, the causal mask limits that distribution to the past. Multi-head attention does this several times with different projections, so the layer can follow more than one relationship. The feed-forward network that follows is per token. All mixing across the sequence happens in attention.

The score is `softmax(Q Kᵀ / √d_k) V`. A residual add wraps each sub-layer. Current LLMs use pre-norm: layer norm runs before attention and before the feed-forward. The 2017 block normalized after the residual. Attention is the sequence mixer: it runs in parallel over positions, and its cost is quadratic in sequence length because every query meets every key.

```mermaid
flowchart TD
  X[Token states] --> N1[Layer norm]
  N1 --> ATT[Multi-head self-attention]
  ATT --> R1[Add residual]
  R1 --> N2[Layer norm]
  N2 --> FFN[Position-wise feed-forward]
  FFN --> R2[Add residual]
  R2 --> NEXT[Next block or next-token head]
```

### Retrieval-augmented generation

**Question: What is RAG, and why do you need an LLM if a vector database already holds the relevant documents?**
**Retrieval-augmented generation** searches a document store at question time and puts the returned chunks into the model prompt. The usual search embeds the question, finds nearby chunk vectors, optionally reranks them, and asks the LLM to answer from those chunks.

The vector database returns passages. It does not answer the question, follow the format, combine two passages, or say “the documents do not contain that.” The LLM does that reading and writing. The LLM alone is the wrong tool for private or fresh facts: its weights are stale, and it will invent a plausible paragraph. RAG keeps the knowledge in the index, where you can update a PDF without retraining, and keeps the language ability in the model.

```mermaid
flowchart LR
  Q[Question] --> E[Embed]
  E --> S[Vector search and filters]
  S --> R[Rerank]
  R --> P[Prompt with the chunks]
  P --> M[LLM]
  M --> A[Answer and citations]
```

Access control belongs in the filter, not in the prompt. A tenant id on every chunk, applied before the vector search, is what stops one customer from retrieving another customer’s text.

### Prompting

**Question: What prompting techniques improve LLM response quality?**
Start with a clear task, then add structure only where a test set shows it helps.

- **Zero-shot:** the instruction alone, with the output format stated.
- **Few-shot:** a few examples of input and the output you want. Use them to lock format and edge cases, not to stuff facts.
- **Delimiters:** fence untrusted text (`""" ... """`) so the model treats it as data, not as new instructions.
- **Chain of thought:** ask for the steps before the answer on multi-step problems. For arithmetic and logic it helps. For a simple extraction it adds noise and cost.
- **Structured output:** a JSON schema or constrained decoding, when a program will parse the reply.
- **Tool use:** the model may call a function for retrieval, calculation, or a database. The prompt lists the tools and when not to use them.
- **Self-consistency:** sample several reasoning paths and take the majority answer. Expensive. Reserve it for high-stakes items.
- **Decomposition:** one prompt per subtask when a single prompt mixes retrieval, policy, and formatting and fails at all three.

Set temperature to `0` for extraction and anything you will diff in tests when the chat model accepts sampling parameters. Reasoning models document their own parameter set. Send `temperature` only when that model's docs list it. Improve quality in this order: look at the failures, fix the retrieval or the tool if the fact was missing, then edit the prompt, and only then fine-tune. A prompt change you cannot show on a fixed eval set is a guess.

### RAG evaluation

**Question: How do you evaluate a RAG application, and which metrics measure retrieval quality and answer quality?**
Split the score. A bad answer with the right chunks is a generation problem. A bad answer with the wrong chunks is a retrieval problem. One end-to-end grade hides which one you have.

Retrieval, against labeled relevant documents:

- **Recall@k:** fraction of the relevant items that appear in the top `k`. This is the first metric. If the chunk is not there, the model cannot use it.
- **Precision@k:** how much of the top `k` is relevant.
- **MRR:** how high the first relevant chunk sits. **nDCG** rewards putting all relevant chunks near the top.

Answer quality, given the chunks that were retrieved:

- **Faithfulness:** fraction of claims in the answer that the retrieved context supports. This is the hallucination metric. `supported claims / all claims`.
- **Answer relevancy:** whether the answer addresses the question that was asked, including the case where the honest answer is “not in the documents.”
- **Correctness:** agreement with a reference answer, when you have one. Use an exact match for short facts and a judged match for sentences.
- **Citation accuracy:** every cited span actually contains the claim.

**Context precision** in the RAGAS sense asks whether relevant chunks outrank junk, and it needs a reference answer. Without one, **context utilization** judges chunks against the generated answer. **Context recall** needs a reference too: fraction of the reference answer’s claims that the retrieved chunks support. Do not tune the retriever on faithfulness. The generator can look faithful by saying less.

---

## Round 2 — Technical and project

### Presenting a project

**Question: How should you explain a recent AI or GenAI project, including the architecture and your contribution?**
Use your own project. The interviewer is checking that you can separate the system, your work, and the evidence. Cover six points in a few minutes.

1. **Problem and user.** Who is blocked, and what they do differently if it works.
2. **Success metric.** One number you agreed before building: deflection rate, WER on their audio, faithfulness on a labeled set. Not “we used AI.”
3. **Architecture.** Data in, model, retrieval or tools, and the path back to the user. Name what is deterministic code and what is a model.
4. **Your contribution.** The part you designed or wrote. Say “I” for that part and “we” for the rest.
5. **Result.** The metric before and after, or why you stopped. Include a failure you measured.
6. **Tradeoff.** One decision and the option you rejected: fine-tune versus RAG, cloud versus on device, a larger model versus a latency SLO.

If you are asked to go deeper, open the component you owned: the chunking, the eval set, the serving config. Do not recite the framework’s marketing diagram.

### Enterprise GenAI application

**Question: How would you design an enterprise GenAI application with LangChain, embeddings, and a vector database?**
Treat LangChain as the orchestration layer, not as the product. The product is an ingestion path, a query path, and a permission check that runs before retrieval.

**Ingestion.** Split documents on structure (headings, slides, tickets), with a modest overlap. Embed the chunks with one fixed embedding model. Store the vector, the text, and metadata: tenant, source, timestamp, and access list. Re-embed the corpus if you change the embedding model. Do this offline. A user request must not be the thing that indexes a share drive.

**Query.** Embed the question, search with a metadata filter for the caller’s tenant and rights, take a wider candidate set, rerank, and prompt the LLM with the survivors plus an instruction to cite or refuse. **Hybrid search** (BM25 plus vectors) is worth it on names, ids, and policy numbers, which embeddings smear.

**LangChain.** `create_agent` takes a model, tools, a prompt, and middleware. A retrieval tool plus that prompt is the single-hop RAG. The older shape is a chain of a retriever and a prompt. Use **LangGraph** when you write the control flow yourself: shared state, a loop, a checkpoint, or a human approval, for example retrieve, grade the chunks, then retrieve again or answer. LangChain agents run on LangGraph. A straight retrieve-then-generate request stays in `create_agent`. Log the retrieved ids and the model version on every run.

**Enterprise constraints.** Authentication in your API. Authorization in the vector filter. PII redaction before logs. An audit record of who asked and which documents were used. A golden eval set that runs before a prompt or model change is promoted. The LLM never receives a tool that can ignore the access list.

### Docker and Kubernetes

**Question: How would you containerize an ML application with Docker and deploy it on Kubernetes, including scaling inference pods?**
Build a small image that starts only after its process can serve, and scale pods on the queue, not on CPU.

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER nobody
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

A GPU model server replaces the base image with one whose CUDA version matches the cluster driver, and it does not run as a casual `pip install` of a 70B weight file at container start. Bake the weights into the image or mount them from a volume. Cold start is the limit on how fast you can scale.

On Kubernetes:

- A Deployment of identical pods, a Service in front, and a `nvidia.com/gpu: 1` limit on each pod that owns a model.
- A startup probe long enough to load weights, then a readiness probe that runs a tiny inference. An HTTP 200 from a process that has not loaded weights will receive traffic and fail it.
- Scale replicas to add throughput. Each replica holds the model. Tensor parallelism is inside one serving instance when the model does not fit on one GPU. More pods do not split one model.
- Autoscale with KEDA or a custom metrics HPA on queue length or in-flight requests. CPU utilization stays low during GPU decode, so a CPU target will not scale you, or will scale you at the wrong time.
- Set memory to include the KV cache at your max batch, not just the weight file. An OOMKill looks like a random restart.

Roll a new model by changing the image tag and watching the golden eval plus p95 latency. Keep the previous replica set until the new one is ready.

### Classical ML pipeline

**Question: How do you preprocess a dataset, handle missing values, and train a basic model? How do you choose and evaluate it?**
Fit every statistic on the training split only. A median computed on the full frame leaks test information into the model.

For a model that cannot accept NaN, impute numeric columns with the training median and fill categorical gaps with a constant `"missing"`. Do not drop rows unless you know the missingness is random. Deleting them biases the fit. **HistGradientBoostingClassifier**, the usual tabular default, learns a missing direction per split, so leave numeric NaNs in. Mark string columns as pandas `category` and leave `categorical_features="from_dtype"`, the current default. Native categories often beat one-hot for this estimator.

```python
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import train_test_split

df = pd.read_csv("data.csv")
X = df.drop(columns=["target"])
y = df["target"]
cat = X.select_dtypes(exclude="number").columns

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=0
)
for frame in (X_train, X_test):
    frame[cat] = frame[cat].astype("category")

model = HistGradientBoostingClassifier(random_state=0)
model.fit(X_train, y_train)
proba = model.predict_proba(X_test)[:, 1]
print(roc_auc_score(y_test, proba), average_precision_score(y_test, proba))
```

**Model choice.** For mixed tabular data, a histogram gradient-boosting tree is the default. It handles nonlinear interactions, native numeric NaNs, and pandas categorical columns. Use **logistic regression** when you need coefficients: median impute, a constant for missing categories, `OneHotEncoder(handle_unknown="ignore")`, and `StandardScaler` on the numeric columns. Keep `StandardScaler` for an SVM or KNN as well. Leave a tree unscaled. Use a pretrained model, not this pipeline, when the input is raw text or images.

**Evaluation.** Stratify the split when classes are uneven. Accuracy is the wrong headline on a rare positive class: a model that always says negative scores high. Report ROC-AUC and average precision, plus a confusion matrix at the threshold the business will use. Compare against predicting the majority class. Cross-validate the training portion if the set is small. The test set is touched once, at the end.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Supervised learning | Fit inputs to labels. The loss compares the prediction to the label. |
| Unsupervised learning | Find structure in inputs that have no labels. |
| Reinforcement learning | Train a policy from rewards that arrive after actions. |
| Support vector | A training point that sits on the margin and defines the SVM boundary. |
| Kernel trick | Replace dot products with `K(x, z)` so an SVM separates data in a larger feature space. |
| KNN | Predict from the k nearest stored points. No weight training. |
| Stemming | Rule-based affix chopping. The result may not be a word. |
| Lemmatization | Dictionary and part-of-speech reduction to a real lemma. |
| Self-attention | Each token is a weighted sum of the sequence values, with weights from scaled query–key dots. |
| RAG | Retrieve chunks, then generate an answer conditioned on them. |
| Faithfulness | Share of answer claims supported by the retrieved context. |
| Recall@k | Share of relevant items found in the top k. |
| Context precision | Whether relevant chunks outrank junk. The reference-based RAGAS score needs a ground-truth answer. |
| Answer relevancy | Whether the answer addresses the question that was asked. |
| Zero-shot | Instruction alone, with the output format stated. |
| Few-shot | A handful of input–output examples in the prompt. |
| Chain of thought | Ask the model to write the steps before the final answer. |
| Hybrid search | BM25 plus vector search, then a reranker. |

---

## Formulas

- **Scaled dot-product attention:** `softmax(Q Kᵀ / √d_k) V`
- **RBF kernel:** `exp(−γ ‖x − z‖²)`
- **Kernel SVM decision:** `f(x) = Σ α_i y_i K(x_i, x) + b` over support vectors
- **Faithfulness:** `claims in the answer supported by the retrieved context / all claims in the answer`
- **Context recall:** `claims in the reference supported by the retrieved context / all claims in the reference`
- **Recall@k:** `relevant items in the top k / all relevant items`

---

*Study aid for the Accenture AI/ML Engineer interview. Check library defaults and orchestration APIs against current docs before you quote them.*
