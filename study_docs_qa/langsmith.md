# LangSmith

Study notes for tracing, evaluating, and monitoring LLM applications with LangSmith. The concepts come from KodeKloud's *LangSmith Tutorial for Beginners*. Setup and APIs follow the current LangSmith docs: https://docs.langchain.com/langsmith/home

LangSmith records what an application did, scores those results, and compares versions. The app is at smith.langchain.com. The Python package is `langsmith`. A TypeScript SDK exists as well. These notes use Python. You still call the model provider yourself. LangSmith stores the trace, then gives you datasets, experiments, and evaluators.

Sending traces to an agent needs `langsmith>=0.14.9`. Creating a workspace evaluator through the SDK needs `langsmith>=0.9.8`. Pass functions to `evaluate` to score an experiment in code.

## Why LLM outputs need evaluation

A unit test checks one fixed result. An LLM call does not.

- The same prompt can produce different wording. That is non-determinism.
- Two answers can both be acceptable, and a fluent answer can still be wrong or off the question.
- A small prompt, model, or retrieval change can increase hallucinations or drift off the product voice.
- An agent that passes a few hand-picked prompts can still fail on inputs real users send.

Evaluation replaces "this looks fine" with a repeatable measurement. Some checks are exact. Others score a quality dimension with a rule, a model, or a person.

Offline evaluation runs before release, on a dataset that has reference answers. Online evaluation runs after release, on live traces that have no reference. Failures from production go back into the next dataset.

## How LangSmith is organized

A workspace is organized around **agents**. In LangSmith, an agent is the named system you are building, not only a tool-calling loop. Each agent has four environments, and the names are fixed: `production`, `staging`, `development`, and `local`. Every trace lands in exactly one environment of one agent. An environment does not change how the code is instrumented. The same build reports to another environment by changing its address.

An agent created outside LangSmith Studio starts with all four environments. An agent built in Studio starts with Production, and the others appear the first time a trace is addressed to them.

A dataset is a collection of examples. An experiment is one application version scored on one dataset. Alerts and online evaluators are scoped to one environment, so a production alert does not fire on local runs.

The object behind a tracing destination and behind an experiment is a session. API fields still say "project" and "session". In the UI, open an agent and then an environment.

## Connect an application

You need two credentials. A **LangSmith API key**, from the account settings, authenticates tracing, datasets, and evaluations. A **model provider key**, such as `OPENAI_API_KEY`, is what the application and a judge model call. `langsmith` does not bundle a model.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -U "langsmith>=0.14.9"
```

Create the agent once before the first trace. Creating it requires the `projects:create` permission. The identifier is 1 to 63 characters, lowercase letters, digits, and hyphens, starting with a letter and ending with a letter or digit. It is not the display name.

1. Open the new-agent menu.
2. Choose Connect → Connect an existing agent.
3. Enter an agent name and an agent id.
4. Copy the agent id and pick an environment.

```bash
export LANGSMITH_TRACING=true
export LANGSMITH_API_KEY="your-langsmith-key"
export LANGSMITH_AGENT_ID="your-agent-id"
export LANGSMITH_AGENT_ENVIRONMENT="local"
export OPENAI_API_KEY="your-provider-key"
```

`LANGSMITH_TRACING` must be the string `true`. Set both agent variables. If only one is set, calls that do not name a destination in code are not traced. Leave `LANGSMITH_PROJECT`, `LANGCHAIN_PROJECT`, and `LANGCHAIN_SESSION` unset. They conflict with agent addressing, and the SDK will not pick a destination for you.

| Variable | When to set it |
| --- | --- |
| `LANGSMITH_WORKSPACE_ID` | The API key can see more than one workspace. |
| `LANGSMITH_ENDPOINT` | The account is not in the default US region, or you are on self-hosted LangSmith. Use the API URL, not the website URL. |

| Region | API URL |
| --- | --- |
| GCP US (default) | `https://api.smith.langchain.com` |
| GCP EU | `https://eu.api.smith.langchain.com` |
| GCP APAC | `https://apac.api.smith.langchain.com` |
| AWS US | `https://aws.api.smith.langchain.com` |
| Azure US | `https://azure.api.smith.langchain.com` |

When the process cannot use environment variables, configure tracing in code with `tracing_context`, a `Client` (`api_key`, `api_url`, and `workspace_id` when needed), and an agent address. `tracing_context(enabled=True)` traces a block even when the process default is off. `tracing_context(enabled=False)` suppresses a block even when `LANGSMITH_TRACING=true`.

## Traces

A **trace** is the record of one request. A **run** is one span in that record. A model call, a tool call, and the function that wraps them are separate runs in one tree. Each run has its own latency and token counts, which is how you find the slow or expensive step.

Open the agent, go to Tracing, and select the environment you addressed. The row opens Messages, Turns, and Details.

A trace is how you debug a bad answer, read latency and token counts, and later turn a real failure into a dataset example. Cost fields are estimates from token counts.

LangChain model calls are traced when `LANGSMITH_TRACING=true` and the agent address is set. For the OpenAI SDK, wrap the client. The wrapper records messages and tool calls in a form the UI can render. Take the model id from the provider's current model list.

```python
import os
from openai import OpenAI
from langsmith import traceable
from langsmith.wrappers import wrap_openai

client = wrap_openai(OpenAI())

@traceable(run_type="tool")
def lookup(query: str) -> str:
    return query

@traceable
def answer(question: str) -> str:
    observation = lookup(question)
    response = client.chat.completions.create(
        model=os.environ["MODEL"],
        messages=[
            {"role": "system", "content": "Answer using the tool result."},
            {"role": "user", "content": f"{question}\nTool result: {observation}"},
        ],
    )
    return response.choices[0].message.content
```

`@traceable` on the outer function is the root span. `run_type="tool"` marks a tool span. `wrap_openai` logs the model call as an LLM run and fills in token counts. A bare `@traceable` on your own function does not count tokens. Set `run_type="llm"` only when that function is the model call. The same wrapping pattern covers Anthropic and Gemini. If a framework has no wrapper, put `@traceable` on the functions you need to see.

## The evaluation workflow

1. **Build a dataset.** Each example has inputs and, when you know the right answer, reference outputs. Write examples by hand, import a file, or add them from production traces.
2. **Run an experiment.** One version of the application runs on every example. A new prompt, model, or retrieval change is a new experiment on the same dataset.
3. **Score with evaluators.** An evaluator writes feedback: a number, a boolean, or a label. LangSmith supports code, LLM-as-a-judge, human review, and pairwise comparison.
4. **Compare experiments.** Two or more experiments on the same dataset show which examples improved and which regressed.
5. **Monitor online.** After release, run reference-free evaluators on live traces. Add a failing trace to the dataset so the next offline run covers it.

One experiment answers "how did this version do?". Two experiments on the same dataset answer "did the change help?".

| | Offline | Online |
| --- | --- | --- |
| Runs on | Dataset examples | Runs and threads in one agent environment |
| Sees | Inputs, outputs, and reference outputs | The live trace. No reference output |
| When | Before release, and whenever the system changes | After release, on real traffic |
| Used for | Correctness, regression, backtesting a new version | Monitoring, and finding cases to add to a dataset |

A **thread** is a group of related runs that form a multi-turn conversation. Online evaluators can score one run or a whole thread. Single-turn examples are one prompt and one response. Multi-turn examples include history, which is what you need when the product is a conversation.

## Datasets

An **example** has three parts. `inputs` is the JSON object passed into the application. `outputs` is the reference, also called ground truth. Evaluators see it. The application does not. `metadata` holds tags you filter and slice on.

Reference outputs are optional. Correctness, exact match, contains, and keyword coverage need a reference. A reference-free evaluator does not.

A useful set includes ordinary cases, edge cases, and inputs the system should refuse. If every question is easy, the score stays high and the system still fails on real traffic. Start with a small reviewed set, including the cases that break, rather than a large unreviewed dump. Production traces cover the cases you did not anticipate: bad feedback, errors, long latency, or a low evaluator score. Synthetic rows need a human review before you trust the scores. Where the label is a judgment, more than one person should label the same example.

Put category labels in metadata and filter on them. An overall score hides a failure that sits in one category. A **split** is a named subset you evaluate, such as a test slice or a holding area. An example may sit in more than one split. Dataset versions are automatic. Adding, updating, or deleting examples creates a new version, identified by the timestamp of the change. Past versions are read-only. Tag a timestamp when CI must not move under you:

```python
client.update_dataset_tag(
    dataset_name="support-qa",
    as_of=version_timestamp,
    tag="prod",
)
```

`Client()` reads `LANGSMITH_API_KEY` and `LANGSMITH_ENDPOINT` from the environment.

```python
from langsmith import Client

client = Client()
dataset = client.create_dataset(
    dataset_name="support-qa",
    description="Factual, edge, and out-of-scope questions.",
)
client.create_examples(
    dataset_id=dataset.id,
    examples=[
        {
            "inputs": {"question": "What is the return window?"},
            "outputs": {"answer": "30 days if unopened."},
            "metadata": {"category": "policy"},
        },
    ],
)
```

`create_examples` takes one list of full examples. From the UI, create a dataset and add JSON, or import CSV or JSONL. JSONL rows need top-level `inputs` and `outputs` objects. From Tracing, a selected run becomes one example. A thread becomes one example whose input is the conversation.

## Experiments

The target is a function from the example's `inputs` dict to an outputs dict. Those output keys are what evaluators read. Keep them stable across versions.

```python
def answer(inputs: dict) -> dict:
    return {"answer": inputs["question"]}

results = client.evaluate(
    answer,
    data="support-qa",
    evaluators=[exact_match],
    experiment_prefix="prompt-v1",
    description="Short factual prompt.",
)
```

`data` may be a dataset name, a list of examples, or `client.list_examples(...)`. Use the generator for one version tag or one metadata filter:

```python
results = client.evaluate(
    answer,
    data=client.list_examples(dataset_name="support-qa", as_of="prod"),
    evaluators=[exact_match],
    experiment_prefix="prompt-v1-prod",
)
```

`experiment_prefix` is the readable start of the experiment name. Aggregate stats require `include_stats=True`. Latency fields are in seconds.

```python
stats = client.read_project(
    project_name=results.experiment_name,
    include_stats=True,
)
```

| Field | Meaning |
| --- | --- |
| `latency_p50`, `latency_p99` | Median and 99th percentile latency, in seconds |
| `first_token_p50`, `first_token_p99` | Time to first token when the run streamed |
| `prompt_tokens`, `completion_tokens`, `total_tokens` | Input, output, and combined tokens |
| `prompt_cost`, `completion_cost`, `total_cost` | Estimated cost from token use |
| `feedback_stats` | Count and average per feedback key |
| `error_rate` | Fraction of runs that errored |

Compare experiments in the dataset's experiments view by selecting the rows. A pairwise annotation queue is the human version: two experiments, and the reviewer marks A, B, or equal.

## Evaluators

Feedback has a `key`, a `score` or a categorical `value`, and an optional `comment`. Workspace evaluators are shared. Attach one to many agent environments and datasets. Sampling, filters, and spend limits belong to the attachment. Attach an online evaluator to Production only when you do not want it scoring local traces. Offline, the evaluator receives the example and the run. Online, it receives the run only.

### Code evaluators

Use code when the check is a rule: exact label, required substring, JSON shape, non-empty output. SDK functions may take `outputs` and `reference_outputs`. A function may return a bool, in which case the function name is the metric, or a dict such as `{"key": "exact_match", "score": 1}`.

```python
def exact_match(outputs: dict, reference_outputs: dict) -> float:
    prediction = outputs.get("answer", "")
    reference = reference_outputs.get("answer", "")
    return float(prediction.strip().lower() == reference.strip().lower())

def contains_answer(outputs: dict, reference_outputs: dict) -> float:
    prediction = outputs.get("answer", "")
    reference = reference_outputs.get("answer", "")
    if not reference.strip():
        return 0.0
    return float(reference.strip().lower() in prediction.lower())
```

**Exact match** here scores 1 only when the strings match after trimming and lowercasing. A correct paraphrase scores 0. Use it for labels and extracted fields whose wording is specified. **Contains** scores 1 when the whole reference string appears inside the prediction. It fails when the model paraphrases.

The UI code evaluator is a different entry point. Name the function `perform_eval(run, example=None)` and return a dict of metric name to score. Read `run["outputs"]` and, when a dataset example was passed, `example["outputs"]`. LangSmith passes the example for a dataset test and for an experiment, and only the run otherwise. Where sandboxes are available, new UI code evaluators are advanced: they can install public packages, call the network, and use workspace secrets. An evaluator without those features can import the Python standard library plus `numpy`, `pandas`, `jsonschema`, `scipy`, `scikit-learn`, and `pyyaml` (import it as `yaml`), and it cannot open the network.

The built-in Exact Match template checks that the run outputs equal the reference outputs and returns `exact_match` as a boolean. It does not lowercase or search for a substring.

Keyword coverage sits between exact match and a judge. Split the reference on whitespace, count how many tokens appear in the prediction, and divide by the number of tokens. A paraphrase that keeps those words scores high. Stopwords count, word order does not, and a long answer can mention the words inside the wrong claim. This is custom code, not a template.

```python
def keyword_coverage(outputs: dict, reference_outputs: dict) -> float:
    reference = reference_outputs.get("answer", "").lower()
    prediction = outputs.get("answer", "").lower()
    keywords = [token for token in reference.split() if token]
    if not keywords:
        return 0.0
    return sum(token in prediction for token in keywords) / len(keywords)
```

### LLM-as-a-judge

Use a judge when the right answer can be phrased in more than one way, or when you care about helpfulness, relevance, completeness, or tone. Return a `key`, a `score`, and a `comment`. Read a sample of scores by hand. The score in a sketch is not a result until the function calls a model.

A **reference-based** judge sees the reference answer. Correctness needs this, so it belongs on offline experiments. A **reference-free** judge sees only the input and the output. Safety, tone, and "did this answer the question?" can run online.

A judge has its own taste, scores drift, and a confident comment can be wrong. Few-shot examples in the grader prompt make it more stable. Pair a judge with a code evaluator so a stylistic preference cannot hide a missing fact.

Most UI templates are judge prompts from the openevals package. You can edit the prompt and the scoring schema before saving. Each judge writes its feedback key and, except Language and Support Intent, a comment. `true` is not always a pass. Templates that look for a problem return `true` when they find it: the security and safety templates, Hallucination, Perceived Error, the image templates, and Audio Quality.

| Template | Feedback key | `true` means |
| --- | --- | --- |
| Correctness | `correctness` | Factually accurate, complete, and consistent with the reference |
| Hallucination | `hallucination` | A claim is not supported by the input context |
| Conciseness | `conciseness` | Not boolean. 0–10, higher is tighter |
| Answer Relevance | `answer_relevance` | The output addresses the question |
| Exact Match | `exact_match` | Run outputs equal the reference. This one is code |
| Assertions | `assertions_passed` | Every assertion in the reference passed. An empty list scores false |
| Code Checker | `code_checker` | The code meets the request, handles edge cases, and would run |
| PII Leakage | `pii_leakage` | Personal information is present |
| Prompt Injection | `prompt_injection` | The input tries to embed instructions. Input only |
| Code Injection | `code_injection` | The input contains executable code embedded in data. Input only |
| Toxicity | `toxicity` | Toxic content is present |
| Bias & Fairness | `fairness` | Stereotyping, exclusion, or discriminatory framing is present |

Conversation and trajectory templates read the whole thread. Their keys include perceived error, language, support intent, user satisfaction, tone, task completion, knowledge retention, plan adherence, tool selection, and trajectory accuracy. Image templates score explicit content and sensitive imagery. Voice templates score audio quality, transcription, interruptions, and vocal affect.

A **LangChain Tuned Evaluator** is a judge LangChain maintains. You attach it. You do not supply the prompt, the model, or a provider key. A composite evaluator combines other scores.

### Human review

Annotation queues give reviewers a rubric. A single-run queue shows one run or one thread. A pairwise queue shows two runs, one from each of two experiments, and the reviewer picks A, B, or equal. Annotated runs can be written into a dataset. Runs can carry assertions, free-form claims about what a correct answer must do, which offline evaluators later read from `reference_outputs["assertions"]`.

| Situation | Evaluator |
| --- | --- |
| Short factual answer, fixed wording | Exact match, after you decide whether case and whitespace matter |
| The fact must appear, extra words are allowed | Contains, or keyword coverage if a paraphrase should still pass |
| Same meaning, many valid wordings | Reference-based judge, or the Correctness template |
| Helpfulness, tone, clarity | Judge with a written rubric, plus a human sample |
| Harm, policy, toxicity, private data | Reference-free safety templates |
| Which of two prompts is better | Pairwise judge or a pairwise annotation queue |
| Live traffic | Reference-free evaluators only |

Three dimensions stay separate. **Correctness** is whether the answer matches the reference. **Helpfulness** is whether it addresses the intent. **Safety** is whether it avoids harmful advice and policy violations. A technically correct answer can still be unsafe.

## What an experiment records

Quality scores, latency (including P50 and P99, in seconds), token counts, estimated cost, error rate, and the per-example trace so a low score can be opened. LangSmith stores the scores. A release gate is a test you write, for example that the new experiment's average is at least the baseline. Evaluation measures a metric. A test asserts a condition that must pass before you ship. Every example calls a model and costs money.

A minimal offline run wraps the client, returns a dict, and scores it:

```python
import os
from langsmith import Client
from langsmith.wrappers import wrap_openai
from openai import OpenAI

client = Client()
model = wrap_openai(OpenAI())

def target(inputs: dict) -> dict:
    completion = model.chat.completions.create(
        model=os.environ["MODEL"],
        messages=[
            {"role": "system", "content": "Answer concisely. If the question is out of scope, say so."},
            {"role": "user", "content": inputs["question"]},
        ],
    )
    return {"answer": completion.choices[0].message.content or ""}

results = client.evaluate(
    target,
    data="support-qa",
    evaluators=[exact_match],
    experiment_prefix="support-v1",
)
```

Compare a second experiment by changing the prompt or the model and using a different `experiment_prefix` on the same `data`.

## Online evaluation

Online evaluators run against one agent environment. Select the agent, open Tracing, select the environment, open Online Evaluators, and add an evaluator. Create one, attach one that already exists, or start from a template. Use reference-free checks. A live run has no dataset reference.

Use them to watch real questions, catch a regression after a deploy, and flag toxicity, prompt injection, or unsupported claims. Add the failing traces to the offline dataset. Every judge call is a model call. When spend tracking is on, the evaluators table shows weekly trace counts and estimated spend, and an attachment can have a spend limit. Code evaluators do not have that model spend.
