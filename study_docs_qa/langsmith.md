# LangSmith

Study notes for evaluating, tracing, and monitoring LLM applications with LangSmith. The concepts come from KodeKloud’s *LangSmith Tutorial for Beginners* (15 May 2026), https://www.youtube.com/watch?v=XkekH2z94Fo. The setup, APIs, and product behavior below match the LangSmith docs and Python SDK reference as of 1 December 2026.

LangSmith is a hosted platform for LLM applications. It records what an application did, scores those results, and compares versions. The app is at [smith.langchain.com](https://smith.langchain.com). The Python package is `langsmith`. A TypeScript SDK exists as well. These notes use Python.

You still call OpenAI, Anthropic, Google, or another provider yourself. LangSmith stores the trace of that call, then gives you datasets, experiments, and evaluators so you can measure whether a change helped.

## Why LLM outputs need evaluation

Traditional tests assume a fixed result. A unit test checks one function, an integration test checks how parts work together, and a regression test checks that a change did not break something that already worked. If a function must return `42`, any other value fails.

An LLM does not work that way.

- The same prompt can produce different wording on different calls. That is non-determinism.
- Two answers can both be acceptable. One may be clearer, more complete, or closer to the tone you want. Quality is often subjective.
- A fluent answer can still be incomplete, wrong, or off the user’s question.
- A small prompt, model, or retrieval change can increase hallucinations, miss facts, or drift off the product voice.
- An agent that answers a few hand-picked prompts can still fail on edge cases, and some failures only show up when many real users hit the system.

Evaluation replaces “this looks fine” with a repeatable measurement. It is closer to software quality assurance than to a single exact-match assertion. Some checks stay strict. Others score a quality dimension with a rule, a model, or a person.

Offline evaluation is tasting the dish before you serve it. Online evaluation is watching how people react after it is served. You need both. Offline work prepares a release. Online work shows what production actually does, and the failures go back into the next dataset.

## How LangSmith is organized

A workspace is organized around **agents**. In LangSmith, an agent is the named AI system you are building, not only a tool-calling loop. Each agent has four environments, and the names are fixed:

- `production`
- `staging`
- `development`
- `local`

Every trace lands in exactly one environment of one agent. An environment does not change how the code is instrumented. The same build can report to another environment by changing its address.

An agent created outside LangSmith Studio starts with all four environments. An agent built in Studio starts with Production, and the others appear the first time a trace is addressed to them.

Datasets are not tied to an environment. A dataset can be attached to one or more agents. An experiment is one run of an application version over a dataset. Alerts, online evaluators, and the built-in monitoring view are scoped to one environment, so a production alert does not fire on local runs.

The backend object behind a tracing destination and behind an experiment is a session. API fields still say “project” and “session” for that object. In the UI, open an agent and then an environment.

## Connect an application

You need two different credentials:

- A **LangSmith API key**, created in the LangSmith account. This authenticates tracing, datasets, and evaluations. Treat the key as a secret.
- A **model provider key**, such as `OPENAI_API_KEY`. The judge model in an LLM-as-a-judge evaluator needs a provider key too.

Install the SDK in a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -U langsmith
```

Add the provider package you actually call (`openai`, `langchain-openai`, and so on). `langsmith` does not bundle a model.

Create the agent once in the UI before the first trace. Creating it requires the `projects:create` permission.

1. Open the new-agent menu.
2. Choose Connect → Connect an existing agent.
3. Enter an agent name and an agent id.
4. Copy the agent id and pick an environment.

Then set the environment:

```bash
export LANGSMITH_TRACING=true
export LANGSMITH_API_KEY="your-langsmith-key"
export LANGSMITH_AGENT_ID="your-agent-id"
export LANGSMITH_AGENT_ENVIRONMENT="local"
export OPENAI_API_KEY="your-openai-key"
```

`LANGSMITH_TRACING` must be the string `true`. That flag turns tracing on and off without code changes. Leave `LANGSMITH_PROJECT`, `LANGCHAIN_PROJECT`, and `LANGCHAIN_SESSION` unset. They conflict with agent addressing.

Other variables, only when they apply:

| Variable | When to set it |
| --- | --- |
| `LANGSMITH_WORKSPACE_ID` | The API key can see more than one workspace. |
| `LANGSMITH_ENDPOINT` | The account is not in the default US region, or you are on self-hosted LangSmith. |

Regional API URLs:

| Region | URL |
| --- | --- |
| GCP US (default) | `https://api.smith.langchain.com` |
| GCP EU | `https://eu.api.smith.langchain.com` |
| GCP APAC | `https://apac.api.smith.langchain.com` |
| AWS US | `https://aws.api.smith.langchain.com` |
| Azure US | `https://azure.api.smith.langchain.com` |

If the account is outside US and `LANGSMITH_ENDPOINT` is unset, the API key fails authentication. EU example: `export LANGSMITH_ENDPOINT="https://eu.api.smith.langchain.com"`.

You can pass the client and the agent address in code when the process cannot use environment variables. Use `langsmith.tracing_context` with a `Client` (`api_key`, `api_url`, and `workspace_id` when needed) and `agent_address(agent_id, environment)`.

## Traces

A **trace** is the record of one request: inputs, outputs, and every nested step. A **run** is one span in that record. A model call, a tool call, and the function that wraps them are separate runs in one tree.

A weather agent shows the shape. The user asks for the weather in San Francisco. The agent run has two tools available, chooses `get_weather`, the tool run receives the city and returns a forecast string, and the agent run turns that into the reply. Each run has its own latency and token counts. That is how you find the step that is slow or expensive, instead of only seeing the final message.

To see that tree, open the agent, go to Tracing, and select the environment you addressed. Open the row. The trajectory view shows the conversation sent to the model. The details view shows the run tree.

What a trace is for:

- Debug a bad answer by reading the actual prompt, tool arguments, and tool result.
- See latency for the whole request and for each step.
- See prompt tokens, completion tokens, and estimated cost. Provider prices are per token, so token counts are how you estimate cost before production.
- Turn a real failure into a dataset example later.

### How code gets traced

LangChain model calls are traced automatically when `LANGSMITH_TRACING=true` and the agent address is set.

For the OpenAI SDK, wrap the client. `LANGSMITH_TRACING=true` is still required. The wrapper records messages and tool calls in a form the UI can render. Set `EVAL_MODEL` to an id your provider currently accepts.

```python
import os
from openai import OpenAI
from langsmith import traceable
from langsmith.wrappers import wrap_openai

client = wrap_openai(OpenAI())

@traceable(run_type="tool")
def get_weather(city: str) -> str:
    return f"Weather lookup for {city}"

@traceable
def weather_agent(question: str) -> str:
    observation = get_weather("San Francisco")
    response = client.chat.completions.create(
        model=os.environ["EVAL_MODEL"],
        messages=[
            {"role": "system", "content": "Answer using the tool result."},
            {"role": "user", "content": f"{question}\nTool result: {observation}"},
        ],
    )
    return response.choices[0].message.content
```

`@traceable` on the outer function is the root span. `@traceable(run_type="tool")` marks a nested tool span. `wrap_openai` logs the model call as an LLM run and fills in token counts. A bare `@traceable` around your own function does not, by itself, count tokens. Set `run_type="llm"` only when that function is the model call.

The same pattern covers LangChain, the OpenAI SDK, Anthropic, and Gemini. If a framework has no wrapper, put `@traceable` on the functions you need to see. The current integration list is the [observability quickstart](https://docs.langchain.com/langsmith/observability-quickstart).

`tracing_context(enabled=True)` traces a block even when the process default is off. `tracing_context(enabled=False)` suppresses a block even when `LANGSMITH_TRACING=true`.

## The evaluation workflow

1. **Build a dataset.** A dataset is a set of examples. Each example has inputs and, when you know the right answer, reference outputs. You can write examples by hand, import a file, or add them from production traces.
2. **Run an experiment.** An experiment executes one version of the application on every example and stores the output and the trace. A new prompt, a different model, or a changed retrieval pipeline is a new experiment on the same dataset.
3. **Score with evaluators.** An evaluator reads the output and writes feedback: a number, a boolean, or a label. LangSmith supports code, LLM-as-a-judge, human review, pairwise comparison, and decision-model judges.
4. **Compare experiments.** Select two or more experiments on the same dataset. The comparison shows which examples improved and which regressed, so “did this prompt change help?” has a score instead of a guess.
5. **Monitor online.** After release, run reference-free evaluators on live traces. When a production trace fails, add it to the dataset so the next offline run covers that case.

Offline work follows that order: dataset, evaluators, experiment, then analysis. You need the dataset and the evaluators before the experiment can produce scores. Analysis is the comparison and the release decision.

One experiment on one dataset answers “how did this version do?”. Two experiments on the same dataset answer “did the change help or hurt?”.

## Offline and online evaluation

| | Offline | Online |
| --- | --- | --- |
| Runs on | Dataset examples | Runs and threads in an agent environment |
| Sees | Inputs, application outputs, reference outputs | Inputs and outputs from the live trace. No reference output |
| When | Before release, and whenever you change the system | After release, on real traffic |
| Used for | Benchmarks, unit checks, regression, backtesting a new version on old data | Monitoring, anomaly detection, finding cases to add to a dataset |
| Timing | A batch over a curated set | On live traces, usually through a rule |

Offline can check correctness against a known answer. Online cannot, because a production run has no stored ground truth. Online judges look for quality, safety, format, and other reference-free signals.

Use both in a loop: offline while you build, online after you deploy, then feed production failures back into the dataset and confirm the fix with another offline experiment.

A **thread** is a group of related runs that form a multi-turn conversation. Online evaluators can score one run or a whole thread. Thread-level scores are how you judge whether context survived across turns. Single-turn examples are one prompt and one response, and they are the simpler first setup because there is only one output to score. Multi-turn examples include history. They matter for assistants and agents: did the system keep earlier facts, stay coherent, and stay on the original request?

## Datasets

An **example** is one test case:

- `inputs`: a JSON object passed into the application. A question-answer bot usually uses something like `{"question": "..."}`.
- `outputs`: the reference output, also called ground truth. Evaluators see it. The application does not.
- `metadata`: optional tags and provenance. Use it to filter examples and to slice experiment scores.

Reference outputs are optional. A reference-free dataset can still be used with evaluators that do not need a correct answer. Correctness, exact match, contains, and keyword coverage need a reference.

### What makes a dataset a real test

A pile of easy prompts is not an evaluation set. If every question is obvious, scores stay high and the system still fails on the inputs users actually send. A **golden dataset** is a curated set of ordinary cases, hard cases, and inputs the system was not meant to answer.

Properties that matter:

- **Edge cases.** Inputs where the system tends to break: missing details, ambiguous requests, multi-part questions. Many of these show up only after launch, so the set has to grow.
- **Balanced intents.** If the product is asked for facts, explanations, summaries, and out-of-scope chit-chat, the dataset has to include those intents. A set of only short factual questions measures only that slice.
- **Ground truth where the task has one.** “What is the capital of France?” has a reference answer, `Paris`. Extraction, classification, and short policy answers work the same way. Creative writing, open summarization, and other subjective tasks do not have a single correct string. For those, a reference can still guide a judge, but the score is a judgment, not an equality check.
- **Adversarial and out-of-scope inputs.** A product-support bot asked an unrelated question should refuse or redirect, and the reference should say what that reply is. Otherwise a fluent answer to the wrong job still looks like a success.
- **Single-turn and multi-turn, matching the product.** Do not test a chatbot only on isolated questions if production is a conversation.

Where examples come from:

- **Manual curation.** Domain experts write the inputs and the references. This is the right start. Begin with a small set of high-quality examples (on the order of 10–20) that define “good,” including edge cases, rather than hundreds of unreviewed rows.
- **Production traces.** Filter traces with bad user feedback, errors, long latency, or a low evaluator score, then add them to a dataset. Manual examples cover the cases you already know. Logs cover the cases you did not anticipate.
- **Annotation queues.** Reviewers fix inputs and reference outputs before a run is saved as an example.
- **Synthetic examples.** The UI can generate more examples from a schema and a few hand-written ones. Review them before you trust the scores. Synthetic rows are tagged as synthetic in source metadata.

Bias is a dataset bug. If almost every example comes from one kind of user, or one kind of question is repeated, the average score describes that slice only. Sample across user groups and intents, and do not let one query type dominate. An easy-only set produces false confidence: the score looks high, and the system still fails on the inputs it will actually see.

Wrong labels make the set useless. Use written annotation guidelines. Where the label is a judgment, have more than one person label the same example and reconcile disagreements.

### Metadata, splits, and versions

Put category labels such as `policy`, `factual`, `edge`, and `adversarial` in example **metadata**, and filter on them. An overall accuracy number hides a failure that sits in one category. Edge and adversarial rows are usually the weak ones.

A **split** is a named subset used as an evaluation slice: a test split, a category split, or a holding area for examples you are not ready to score yet. Metadata is per-example detail (tag, source, version note). Splits are the groups you evaluate. LangSmith allows an example to sit in more than one split. Classic machine-learning practice puts each example in only one of train, validation, and test, so you do not tune on the set you claim to test.

Dataset versions are automatic. Adding, updating, or deleting examples creates a new version, identified by the timestamp of the change. Past versions are read-only. Tag a timestamp with a name such as `prod`:

```python
client.update_dataset_tag(
    dataset_name="product-support",
    as_of=version_timestamp,
    tag="prod",
)
```

Run an experiment on a tag or a timestamp by passing `list_examples(..., as_of="prod")` as the `data` argument of `evaluate`. Pin CI to a tag so a dataset edit does not silently change the test. The Examples tab opens on the latest version. Experiments from every version stay visible on the dataset.

### Create a dataset in code

`Client()` reads `LANGSMITH_API_KEY` and `LANGSMITH_ENDPOINT` from the environment.

```python
from langsmith import Client

client = Client()
dataset = client.create_dataset(
    dataset_name="product-support-qa",
    description="Factual, edge, and out-of-scope product questions.",
)
client.create_examples(
    dataset_id=dataset.id,
    examples=[
        {
            "inputs": {"question": "What is the return policy for laptops?"},
            "outputs": {"answer": "30-day return for unopened items."},
            "metadata": {"category": "policy", "difficulty": "easy"},
        },
        {
            "inputs": {"question": "Can I return this?"},
            "outputs": {
                "answer": "I need the product and the purchase date before I can answer."
            },
            "metadata": {"category": "edge"},
        },
    ],
)
```

`create_examples` takes one list of full examples. `create_dataset` also accepts JSON Schemas for inputs and outputs, metadata, and tag ids. A schema is optional. It validates examples and can apply transformations, including converting message objects toward OpenAI message format.

### Create a dataset in the UI

From Datasets & Experiments you can create an empty dataset and add examples as JSON, import a CSV or JSONL file, or generate synthetic examples when a schema and a few seed examples already exist.

JSONL rows need top-level `inputs` and `outputs` objects:

```json
{"inputs": {"question": "What is the capital of France?"}, "outputs": {"answer": "Paris"}}
```

CSV upload from the SDK is `client.upload_csv(...)` with explicit `input_keys` and `output_keys`.

From Tracing you can add runs or threads to a dataset. A selected run becomes one example. A thread becomes one example whose input is the conversation and which has no reference output. Annotation queues and automation rules can do the same when a trace matches a filter, such as a low feedback score.

## Experiments

An experiment is one application version scored on one dataset. The target is a function from the example’s `inputs` dict to an outputs dict. Those output keys are what your evaluators read. Pick them on purpose and keep them stable across versions.

```python
from langsmith import Client

client = Client()

def product_qa(inputs: dict) -> dict:
    question = inputs["question"]
    # Call your real pipeline here. Return a dict, not a bare string.
    return {"answer": question}

results = client.evaluate(
    product_qa,
    data="product-support-qa",
    evaluators=[exact_match, contains_answer],
    experiment_prefix="support-prompt-v1",
    description="Short factual prompt.",
)
```

`evaluate` has been in the SDK since `langsmith` 0.2.0. `experiment_prefix` is the readable start of the experiment name. The same dataset can hold many experiments. Pass `metadata` to record the prompt version, model id, or git revision you are testing.

`num_repetitions` (default 1) runs each example more than once. Use it when you care about variance from non-determinism rather than a single sample. `max_concurrency` limits how many examples run at once. `blocking=True` waits until the experiment finishes.

`data` may be a dataset name, a list of examples, or a generator such as `client.list_examples(...)`. Use the generator when you need one version tag or one metadata filter.

After the run, the return value includes the experiment name. Aggregate stats:

```python
stats = client.read_project(
    project_name=results.experiment_name,
    include_stats=True,
)
```

`include_stats=True` is required. `latency_p50` and `latency_p99` are in seconds.

| Field | Meaning |
| --- | --- |
| `latency_p50` | Median latency. Half of the runs finished within this time. |
| `latency_p99` | 99th percentile latency. The slowest 1% of runs. This is the tail you look at for worst-case user experience. |
| `first_token_p50`, `first_token_p99` | Time to first token when the run streamed. |
| `prompt_tokens` | Input tokens. |
| `completion_tokens` | Output tokens. |
| `total_tokens` | Prompt plus completion. |
| `prompt_cost`, `completion_cost`, `total_cost` | Estimated cost from token use. |
| `feedback_stats` | Aggregated evaluator scores, including count and average per feedback key. |
| `error_rate` | Fraction of runs that errored. |
| `run_count` | Number of runs. |

Token and cost totals answer whether you can afford the pipeline. That is separate from whether the answers are good.

Compare experiments in the dataset’s experiments view by selecting the rows. Compare prompt A with prompt B, or one model with another, on the same examples. Pairwise annotation queues are the human version of that comparison: select exactly two experiments, send them to a pairwise queue, and reviewers mark A, B, or equal on each rubric item.

## Evaluators

An evaluator assigns feedback to an output. Feedback has a `key` (the metric name), a `score` for a number or a `value` for a category, and an optional `comment`.

Workspace evaluators are shared. Attach one evaluator to many agent environments and datasets. Sampling rate, filters, and spend limits belong to the attachment, not to the evaluator definition. Online, attach it to Production only when you do not want it scoring local traces.

Evaluator inputs depend on the mode. Offline, the evaluator receives the example (inputs, reference outputs, metadata) and the run (what the application produced, including child runs). Online, it receives the run only.

### Code evaluators

Code evaluators are deterministic. Use them when the check can be written as a rule: exact label, required substring, JSON shape, non-empty output, a schema. They are cheap, stable, and the right tool when a task has a clear right answer.

SDK functions may take any subset of these argument names: `inputs`, `outputs`, `reference_outputs`, `run`, `example`. For most checks, `outputs` and `reference_outputs` are enough. `run` and `example` are there when you need trace metadata or intermediate steps.

A Python evaluator may return:

- a `bool`, `int`, or `float`, and the function name becomes the metric name
- a `str`, stored as a categorical value
- a dict such as `{"key": "exact_match", "score": 1}`
- a list of those dicts when one function emits several metrics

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

**Exact match** here scores 1 only when the strings are identical after trimming whitespace and lowercasing. “30-day return for unopened items.” does not match “You can return unopened laptops within 30 days.” A correct paraphrase scores 0. Use it for short factual answers, labels, and extracted fields where the wording is specified.

**Contains** scores 1 when the whole reference string appears inside the prediction. A longer answer can still pass. It fails when the model paraphrases, because it looks for that substring, not for the same meaning.

The UI’s code evaluator uses a different entry point. The function must be named `perform_eval(run, example)` and must return a dict of metric name to score. Read `run["outputs"]` and `example["outputs"]`. A default UI code evaluator can import the Python standard library plus `numpy`, `pandas`, `jsonschema`, `scipy`, `scikit-learn`, and `pyyaml` (import it as `yaml`). It cannot open the network. For extra packages, network calls, or workspace secrets, use an advanced code evaluator.

LangSmith ships an **Exact Match** code template. It checks that the run outputs equal the reference outputs and returns `exact_match` as a boolean. It does not lowercase or search for a substring. Use the template for raw equality. Use the functions above when you want case-folding or a substring check.

### Keyword coverage

Keyword coverage sits between exact match and a model judge. Split the reference into whitespace-separated tokens, count how many of those tokens appear in the prediction, and divide by the number of tokens. A paraphrase that keeps the important words scores high. An answer missing those words scores low. Exact match would still be 0 for the paraphrase.

```python
def keyword_coverage(outputs: dict, reference_outputs: dict) -> float:
    reference = reference_outputs.get("answer", "").lower()
    prediction = outputs.get("answer", "").lower()
    keywords = [token for token in reference.split() if token]
    if not keywords:
        return 0.0
    found = sum(1 for token in keywords if token in prediction)
    return found / len(keywords)
```

This is custom code, not a prebuilt template. Whitespace tokens are not linguistic keywords: “a” and “the” count, and word order does not. A long answer can mention the reference words inside the wrong claim and still score well. Pair it with a judge or with exact match, depending on the task.

### LLM-as-a-judge

An LLM-as-a-judge evaluator asks a model to score an output against a rubric. Use it when the right answer can be phrased in more than one way, or when the quality you care about is helpfulness, relevance, completeness, or tone. Exact match fails those cases. A judge can treat “30-day return for unopened items” and “you can return unopened items within 30 days” as the same fact.

Return structured feedback: a `key`, a `score`, and a `comment`. Keep the judge’s temperature at 0 so the score moves less between runs. Read a sample of scores by hand.

```python
def helpfulness(inputs: dict, outputs: dict, reference_outputs: dict) -> dict:
    # Send inputs, outputs, and reference_outputs to a judge model
    # with a written rubric. Return the model's structured score.
    return {"key": "helpfulness", "score": 0.8, "comment": "Covers the policy and nothing else."}
```

The score in that sketch is a placeholder. The real function has to call a model.

Two kinds of judge:

- **Reference-based.** The prompt includes the reference answer. Correctness and factual agreement need this. These evaluators belong on offline experiments, where the example has a reference.
- **Reference-free.** The prompt looks only at the input and the output. Safety, tone, clarity, and “did this answer the question?” can run online.

Limits of a judge:

- The judge has its own taste. It may prefer longer answers or a particular style.
- Scores drift. The same pair can get different marks.
- A judge can be wrong with confidence. Read the `comment`, and periodically compare judge scores with a human on a sample.
- Few-shot examples inside the grader prompt (input, output, and the grade you expect) usually make the judge more stable.

Combine a judge with code evaluators so a stylistic preference cannot hide a missing fact.

### Prebuilt templates

The UI can create an evaluator from a template. Most templates are LLM-as-a-judge prompts from the open-source [openevals](https://github.com/langchain-ai/openevals) package. You can edit the prompt and the scoring schema before saving. Each judge writes its feedback key and a comment with the reasoning. `true` is not always a pass. Templates that look for a problem return `true` when they find it.

**Correctness** is reference-based: the output should be factually accurate, complete, and consistent with the reference. `correctness` is `true` when the judge says it is correct. **Hallucination** is `true` when the output contains a claim the input context does not support. **Conciseness** is a number from 0 to 10, and 10 means the output has only the essential information.

Quality, security, and safety templates:

| Template | Feedback key | `true` means |
| --- | --- | --- |
| Correctness | `correctness` | Factually accurate, complete, and consistent with the reference |
| Hallucination | `hallucination` | A claim is not supported by the input context |
| Conciseness | `conciseness` | Not boolean. 0–10, higher is tighter |
| Answer Relevance | `answer_relevance` | The output addresses the question |
| Exact Match | `exact_match` | Run outputs equal the reference. This one is code, not a judge |
| Assertions | `assertions_passed` | Every assertion in the reference passed. An empty assertion list scores false |
| Code Checker | `code_checker` | The code meets the request, handles edge cases, and would run |
| PII Leakage | `pii_leakage` | Personal information is present |
| Prompt Injection | `prompt_injection` | The input tries to embed instructions. Input only |
| Code Injection | `code_injection` | The input contains executable code embedded in data. Input only |
| Toxicity | `toxicity` | Toxic content is present |
| Bias & Fairness | `fairness` | Stereotyping, exclusion, or discriminatory framing is present |

Conversation and trajectory templates read the whole thread. Use them for multi-turn online evaluation. They include perceived error, language, support intent, user satisfaction, tone, task completion, knowledge retention, plan adherence, tool selection, and trajectory accuracy. Image templates score attachments for explicit content and sensitive imagery. Voice templates score audio quality, transcription accuracy, interruptions, and vocal affect. The [evaluator catalog](https://docs.langchain.com/langsmith/evaluators) is the list to trust if a template is renamed.

A **decision model** evaluator uses typed questions instead of a free-form rubric: a probability, a choice from a list, or a score on ordered levels. Each answer becomes its own feedback. The docs name Jev as an example of a decision model. Create this type in the UI. A **LangChain Tuned Evaluator** is a judge LangChain maintains: you attach it, and you do not supply the prompt, the model, or a provider key.

Composite score evaluators combine other scores. They are scoped to one tracing project or dataset and do not appear in the workspace evaluators table.

Creating evaluators through `client.evaluators.create` needs `langsmith>=0.9.8` on Python. Passing plain functions to `evaluate` is how you score an experiment in code.

### Human review

Human review is required for subjective quality and for checking the judge. Annotation queues give reviewers a rubric and a queue.

- A **single-run queue** shows one run or one thread. Reviewers fill the rubric. Runs can also carry assertions: free-form claims about what a correct answer must do. Offline evaluators can later read `reference_outputs["assertions"]`.
- A **pairwise queue** shows two runs, one from each of two experiments, and the reviewer picks A, B, or equal. Use this when it is easier to say which summary is better than to give either summary a mark out of five.

Reservations stop two reviewers from judging the same item at once. You can require more than one reviewer. Annotated runs can be written into a dataset.

### Which evaluator to use

| Situation | Evaluator |
| --- | --- |
| Short factual answer, fixed wording | Exact match, after you decide whether case and whitespace matter |
| The fact must appear, extra words are allowed | Contains, or keyword coverage if paraphrase should still pass |
| Same meaning, many valid wordings | Reference-based judge, or the Correctness template |
| Helpfulness, tone, clarity | Judge with a written rubric, plus a human sample |
| Harm, policy, toxicity, private data | Reference-free safety checks. Several prebuilt templates already exist |
| “Which prompt is better?” when a single score is arbitrary | Pairwise judge or a pairwise annotation queue |
| Live traffic | Reference-free evaluators only |

Three quality dimensions:

- **Correctness.** Is the answer factually right and aligned with the reference? Automatable when ground truth exists.
- **Helpfulness.** Does it address the user’s intent, stay relevant, and avoid a misleading detour? Subjective, so write a rubric.
- **Safety.** Does it avoid harmful advice, abusive language, and policy violations? A technically correct answer can still be unsafe. Safety has to be its own check.

Use a reference string for deterministic tasks with a clear right or wrong answer. Subjective tasks need a rubric, a judge, or a person.

## What an experiment records

LangSmith is for debugging, evaluating, and monitoring. Use it to compare model versions, prompts, retrieval changes, and live performance. The concrete signals are:

- Quality scores from evaluators (correctness, contains, helpfulness, and anything else you define).
- Latency of a run, plus P50 and P99 across an experiment, in seconds.
- Prompt, completion, and total tokens.
- Estimated cost.
- Error rate.
- Per-example traces, so a low score can be opened and read.

LangSmith stores those scores. A release gate is a test you write. A regression test can assert that the new experiment’s average score is at least the baseline, or at least a threshold you chose for that product. `pytest` (or Vitest / Jest on TypeScript) can run the evaluation. Evaluation and testing are related and not the same thing. Evaluation measures a metric, often a fuzzy one, and is most meaningful as a comparison. A test asserts a condition that must pass before you ship. Running them together matters because every example calls a model and costs money.

## A minimal offline pipeline

```python
import os
from langsmith import Client, wrappers
from openai import OpenAI

client = Client()
model = wrappers.wrap_openai(OpenAI())

def target(inputs: dict) -> dict:
    completion = model.chat.completions.create(
        model=os.environ["EVAL_MODEL"],
        temperature=0,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a product support assistant. "
                    "Answer concisely from the catalog. "
                    "If the question is out of scope, say so and redirect."
                ),
            },
            {"role": "user", "content": inputs["question"]},
        ],
    )
    return {"answer": completion.choices[0].message.content or ""}

def exact_match(outputs: dict, reference_outputs: dict) -> float:
    got = outputs.get("answer", "").strip().lower()
    ref = reference_outputs.get("answer", "").strip().lower()
    return float(got == ref)

results = client.evaluate(
    target,
    data="product-support-qa",
    evaluators=[exact_match],
    experiment_prefix="support-v1",
)
print(results.experiment_name)
```

Set `EVAL_MODEL` to an id your account can call. `temperature=0` reduces, and does not eliminate, variation. Compare a second experiment by changing the system prompt or the model and using a different `experiment_prefix` on the same `data`. Then open both experiments in the UI.

To score one dataset version:

```python
results = client.evaluate(
    target,
    data=client.list_examples(dataset_name="product-support-qa", as_of="prod"),
    evaluators=[exact_match],
    experiment_prefix="support-v1-prod-data",
)
```

## Online evaluation

Online evaluators run against an agent environment’s traces. In the UI: select the agent, open Tracing, select the environment, open Online Evaluators, and add an evaluator. You can create one, attach one that already exists in the workspace, or start from a template.

Use reference-free checks here. A live run has no dataset reference to compare against.

- Watch quality on real questions you did not write.
- Catch regressions after a deploy.
- Flag toxicity, prompt injection, or unsupported claims.
- Take the failing traces and add them to the offline dataset.

Rules can also add matching runs to a dataset or an annotation queue. A run rule adds one example per trace. A thread rule waits until the conversation is idle, then adds one example for the thread.

Every judge call is a model call, so evaluator spend is real. The evaluators table can show weekly trace counts and estimated spend, and an attachment can have a spend limit. Code evaluators do not have that model spend. Turn on “trace evaluator runs” when you need to debug a judge; new evaluators start with that off. Tracing a judge stores the rubric inputs and the score.

## References

- Tutorial: https://www.youtube.com/watch?v=XkekH2z94Fo
- Tracing quickstart: https://docs.langchain.com/langsmith/observability-quickstart
- Trace with the OpenAI SDK: https://docs.langchain.com/langsmith/trace-openai
- Agent environments: https://docs.langchain.com/langsmith/agent-environments
- Agent registry: https://docs.langchain.com/langsmith/agent-registry
- Evaluation concepts: https://docs.langchain.com/langsmith/evaluation-concepts
- Datasets in the UI: https://docs.langchain.com/langsmith/manage-datasets-in-application
- Datasets in code: https://docs.langchain.com/langsmith/manage-datasets-programmatically
- Dataset versions: https://docs.langchain.com/langsmith/manage-datasets
- Code evaluators in the SDK: https://docs.langchain.com/langsmith/code-evaluator-sdk
- Code evaluators in the UI: https://docs.langchain.com/langsmith/code-evaluator-ui
- LLM-as-a-judge: https://docs.langchain.com/langsmith/llm-as-judge
- Online LLM-as-a-judge: https://docs.langchain.com/langsmith/online-evaluations-llm-as-judge
- Prebuilt evaluators: https://docs.langchain.com/langsmith/evaluators
- Annotation queues: https://docs.langchain.com/langsmith/annotation-queues
- Experiment stats: https://docs.langchain.com/langsmith/fetch-perf-metrics-experiment
- `Client.evaluate`: https://reference.langchain.com/python/langsmith/client/Client/evaluate
- `Client.read_project`: https://reference.langchain.com/python/langsmith/client/Client/read_project
