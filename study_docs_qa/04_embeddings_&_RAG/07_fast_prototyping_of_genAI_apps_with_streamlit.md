# Fast Prototyping of GenAI Apps with Streamlit — Q&A

Fast-reference notes for Chanin Nantasenamat's *Fast Prototyping of GenAI Apps with Streamlit* (DeepLearning.AI).
**Rapid prototyping mindset → MVP and MAP scoping → Streamlit fundamentals → data handling and visualization → deployment → Snowflake and Cortex AI → feedback loops → prompt engineering → prompt augmentation → RAG with Cortex Search.**

---

## Part 1 — Introduction to prototyping generative AI applications

### Prototyping and the development cycle

**Question: What is a prototype?**
A **prototype** is a quick, lightweight, tangible version of an idea built to test, learn, and iterate. It is disposable and not meant to be polished or production-ready.

**Question: Why is prototyping essential for GenAI apps?**
LLM outputs are nondeterministic, prompts can fail, and users behave unpredictably, so prototypes test risky ideas with real inputs before costly development. A working demo also communicates intent better than a written spec.

**Question: How does a prototype differ from a production app?**
A prototype prioritizes speed and learning with messy code and small datasets; a production app prioritizes reliability, security, maintainable code, and validated data.

**Question: What are the four components of a GenAI app?**
A **user interface**, **application logic** that handles input and calls the model, **data** such as a CSV or document, and an **AI service** that generates responses.

**Question: What is the GenAI prototyping cycle?**
Idea → quick prototype → test with realistic data and users → collect feedback → improve the prompt, code, or interface → repeat. Validate the idea before investing in production.

**Question: What are common GenAI prototyping pitfalls?**
Over-engineering with one giant prompt, polishing before feedback, running unreviewed AI code, testing only the happy path, and expecting deterministic output. Build one small piece at a time, reach roughly 80% of the core workflow, then test with real people.

**Question: How do you validate AI-generated code and prompts?**
Read code before running it, test edge cases such as empty or long inputs, check whether outputs make sense, log inputs and outputs, and use version control. Small prompt tweaks can change results dramatically.

**Question: What is an MVP, and how does MAP scope it?**
An **MVP** is the smallest version that solves the real problem; iterate with `plan → build → test → learn → improve → repeat`. **MAP** sets **Mission** (problem and success metric), **Audience** (primary users), and **Priorities** (one core workflow, must-haves, nice-to-haves, and stretch goals).

### Streamlit fundamentals

**Question: What stack is needed for a fast GenAI prototype?**
Python, a lightweight UI library such as **Streamlit**, a small dataset, a pretrained model API, and a `.env` file or secrets manager. No custom backend, database, or hosting is needed to start.

**Question: How do you set up a reproducible local environment?**
Create and activate a virtual environment, install requirements, and keep secrets in an uncommitted `.env` file.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**Question: How do you call an LLM from Python today?**
Use the OpenAI **Responses API**; the SDK reads `OPENAI_API_KEY` from the environment and `response.output_text` holds the text. Pass `model` from the provider's current model list, `input`, and `max_output_tokens`; `temperature` controls randomness where the model supports it.

```python
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()
response = client.responses.create(
    model=MODEL_ID,
    input="Explain generative AI in one sentence.",
    max_output_tokens=200,
)
print(response.output_text)
```

**Question: How do you turn a Python script into a Streamlit app?**
Import `streamlit as st`, replace print calls with `st.title`, `st.write`, and other display calls, then run `streamlit run app.py`. The app opens at `localhost:8501` and reruns automatically when you save; `Ctrl-C` stops it.

**Question: Which widgets make a GenAI app interactive?**
`st.text_input` takes prompts, `st.button` triggers actions, `st.selectbox` selects options, `st.slider` adjusts values like temperature, `st.checkbox` toggles, `st.file_uploader` accepts files, and `st.spinner` shows loading.

```python
prompt = st.text_input("Enter your prompt")
temperature = st.slider("Temperature", 0.0, 1.0, 0.2, 0.1)
if prompt:
    with st.spinner("Generating..."):
        st.write(get_response(prompt, temperature))
```

**Question: How do you cache expensive model calls?**
Decorate a serializable function with `@st.cache_data`; Streamlit returns the cached result for identical arguments instead of calling the API again. Clear it with `st.cache_data.clear()`.

**Question: How do Streamlit reruns and session state work?**
Every interaction reruns the script from top to bottom, so ordinary variables reset. Store persistent data in `st.session_state`, check that it exists before display, and use `st.columns` to place controls side by side.

**Question: How do you display and visualize data in Streamlit?**
Upload with `st.file_uploader`, load with pandas, and show tables with `st.dataframe`. Use `st.bar_chart`, `st.line_chart`, `st.area_chart`, or `st.scatter_chart` for fast charts, Matplotlib for static plots, Plotly for interactive charts, and Altair for declarative layered plots; use `width="stretch"` instead of the older `use_container_width=True`.

**Question: How do you publish a Streamlit app on Community Cloud?**
Push the app and `requirements.txt` to GitHub, sign in at `streamlit.io/cloud`, and create an app from the repository, branch, and entry file. Community Cloud offers unlimited public apps and one private app per workspace, with logs, analytics, and app-level Secrets settings.

---

## Part 2 — Fast prototyping with Streamlit in Snowflake

### Snowflake platform and Snowsight

**Question: What is Snowflake?**
Snowflake is a cloud data platform with separate storage and compute; **virtual warehouses** are compute clusters, and **Snowsight** is the web interface for data, notebooks, and apps.

**Question: How does Snowflake organize data?**
A **database** contains **schemas** with **tables** and **views** (saved queries); **stages** are secure file-upload zones before loading or parsing.

**Question: What is the difference between pandas and Snowpark DataFrames?**
Pandas executes immediately in local memory and suits small data. **Snowpark DataFrames** are lazy, build a query plan, and execute inside Snowflake for larger data.

**Question: How do you start a Snowflake notebook?**
Create a notebook in Snowsight, select the database and schema, and run its session cell; `from snowflake.snowpark.context import get_active_session` returns the session. Use SQL or Python cells, press `Shift+Enter` to run, and install missing packages from **Packages**.

**Question: How do you create a database, schema, and stage and upload files?**
Create them in Snowsight or with SQL (`CREATE DATABASE`, `CREATE SCHEMA`, `CREATE STAGE`), upload files to the stage, and verify with `LIST @stage;`. Load a staged CSV with `session.read.options({"infer_schema": True}).csv("@my_stage/file.csv")` and write results with `.write.mode("overwrite").save_as_table(...)`.

### Ingesting and structuring unstructured data

**Question: How do you parse PDFs or Word documents in Snowflake?**
Use current `AI_PARSE_DOCUMENT` with a `FILE` object from `TO_FILE`; it returns JSON text containing `content`. Modes are `OCR` (default), `LAYOUT` for structure, and `AGENTIC` for visual content; the older `PARSE_DOCUMENT` accepted a stage and path directly.

```sql
SELECT
  relative_path,
  AI_PARSE_DOCUMENT(TO_FILE('@my_stage', relative_path)) AS parsed
FROM DIRECTORY('@my_stage')
WHERE relative_path ILIKE '%.docx';
```

**Question: How do you extract structured fields and clean joined tables?**
Use SQL regex functions such as `REGEXP_SUBSTR` for consistent formats, or `AI_EXTRACT` with a schema for irregular text, and store results with `CREATE TABLE ... AS SELECT`. Join on a shared key, then standardize text with `lower` and `trim`; clean input improves LLM consistency.

### Cortex AI functions and dashboards

**Question: What is Snowflake Cortex?**
**Cortex** is Snowflake's managed suite of AI functions for LLMs, sentiment, classification, extraction, generation, and search. It runs inside Snowflake from SQL and Python without moving data or hosting models.

**Question: How do you score sentiment with Cortex?**
Current `AI_SENTIMENT(text)` returns an `OBJECT` whose `categories` array includes an `overall` label (`positive`, `negative`, `neutral`, `mixed`, or `unknown`) and optional aspect categories. The older `SNOWFLAKE.CORTEX.SENTIMENT` returns a numeric score from -1 to 1.

```sql
SELECT review_text, AI_SENTIMENT(review_text):categories[0]:sentiment::STRING AS sentiment
FROM my_db.my_schema.clean_reviews;
```

**Question: How do you generate text or answer questions with Cortex?**
Call `AI_COMPLETE(model, prompt)` with a model from Snowflake's current model list; pass `temperature` and `max_tokens` in a SQL object when needed.

```sql
SELECT AI_COMPLETE(
  'model-from-current-list',
  'Summarize this review in one sentence: ' || review_text,
  {'temperature': 0.2, 'max_tokens': 200}
) AS summary
FROM my_db.my_schema.clean_reviews;
```

**Question: How do you call Cortex from Python?**
Use `session.sql(...).to_pandas()` or Snowpark's `ai_*` column functions where available. The `snowflake-ml-python` package provides older helpers such as `snowflake.cortex.complete` and `sentiment`.

**Question: How do you build and deploy a Streamlit app in Snowflake?**
Prototype in a Snowflake notebook cell with tables, charts, filters, and a Cortex-backed chatbot, then move it into a Snowflake Streamlit app. In Snowsight, open **Workspaces**, add a Streamlit app, choose the runtime and query warehouse, paste the code, add packages, and run; older interfaces used **Projects → Streamlit**.

---

## Part 3 — Iterative improvement

### Deployment and cost

**Question: How do you choose between Streamlit Community Cloud and Streamlit in Snowflake?**
Use Community Cloud for public demos, portfolios, or external audiences. Use Streamlit in Snowflake for internal or sensitive data because it runs inside the account with role-based access control, native sessions, and no data movement.

**Question: How do you connect a Community Cloud app to Snowflake?**
Install `streamlit[snowflake]`, use `st.connection("snowflake")`, and store credentials in app Secrets or `.streamlit/secrets.toml` under `[connections.snowflake]`. Provide a hyphen-separated account identifier, user, authentication value, role, warehouse, database, and schema; never commit secrets.

```toml
[connections.snowflake]
account = "myorg-myaccount"
user = "my_user"
password = "my_password"
role = "my_role"
warehouse = "my_wh"
database = "my_db"
schema = "my_schema"
```

**Question: How does access control and cost monitoring work in Snowflake?**
Internal apps follow Snowflake **RBAC**: users need access to the app and underlying database and schema. Monitor **Query History** for expensive queries, **Warehouses** for utilization and credits, and **Resource Monitors** for spending limits and auto-suspension.

### Feedback and iteration

**Question: What does "done is better than perfect" mean?**
Ship once the prototype covers about 80% of the core workflow well enough to test the idea. Short build-feedback cycles teach more than long planning phases.

**Question: How do you get fast, useful feedback?**
Run a five-second test: show the app briefly, then ask what it does and what to do next. Test the most important user journey with a few target users, ask specific questions, observe hesitation, and invite them to think aloud.

**Question: How do you prioritize feedback?**
Sort it into bugs, usability issues, and feature ideas, then use an **impact-effort matrix** to pick high-impact, low-effort quick wins. Validate changes with a few users, a survey, analytics, or a simple A/B test, and tell testers what changed.

**Question: How can AI accelerate iteration?**
Use AI coding tools to draft, debug, and refactor code, turn vague feedback into specific prompt instructions, and split complex changes into smaller steps. Track feedback in one place.

### Improving results with prompts and RAG

**Question: What are the four building blocks of an effective development prompt?**
**Specific instructions**, **context** (role and constraints), **input data** (code or sample rows), and **output indicators** (exact response format). Vague prompts produce generic code and slower debugging.

**Question: What strategies keep AI-assisted changes reliable?**
Start simple and iterate, break multi-part changes into focused prompts, and add guardrails: state what to avoid, ask for reasoning when needed, keep terminology consistent, and test after each change.

**Question: What is prompt augmentation?**
**Prompt augmentation** injects relevant data into the prompt so the model answers from facts. Combine a role, the text version of the data (`df.to_string(index=False)`), and the user's question in one template.

```python
def build_prompt(question, df):
    return f"""You are a data analyst. Answer only from the data below.
Data:
{df.to_string(index=False)}

Question: {question}"""
```

**Question: What is RAG, and when should you use it?**
**Retrieval-augmented generation (RAG)** retrieves relevant external information, then passes it to the LLM to ground the answer without retraining. Use it when the knowledge base exceeds the context window, data changes often, source attribution matters, accuracy is critical, or you want to save tokens.

**Question: How does RAG compare with fine-tuning?**
Fine-tuning learns style or repetitive task behavior but needs labeled data and is harder to update when facts change. RAG injects current facts at runtime; most teams combine prompt engineering, RAG for context, and fine-tuning for stable behavior.

**Question: How do you prepare text chunks for RAG in Snowflake?**
Use `SNOWFLAKE.CORTEX.SPLIT_TEXT_RECURSIVE_CHARACTER` to create overlapping chunks, then flatten them into a table with metadata. Tune chunk size and overlap so chunks keep meaning while staying precise for retrieval.

```sql
CREATE OR REPLACE TABLE chunks AS
SELECT r.id, c.value::STRING AS chunk
FROM raw_reviews r,
LATERAL FLATTEN(input => SNOWFLAKE.CORTEX.SPLIT_TEXT_RECURSIVE_CHARACTER(
  r.review_text, 'markdown', 512, 64
)) c;
```

**Question: How do you create and query a Cortex Search service?**
Create a `CORTEX SEARCH SERVICE` on the chunk table with a warehouse, target lag, and filterable attributes; Cortex Search manages embeddings, indexing, and reranking. Query it from the app with the Python API; `SEARCH_PREVIEW` is for SQL testing only.

```sql
CREATE OR REPLACE CORTEX SEARCH SERVICE my_db.my_schema.review_search
ON chunk
ATTRIBUTES product
WAREHOUSE = my_wh
TARGET_LAG = '1 hour'
AS SELECT chunk, product FROM my_db.my_schema.chunks;
```

```python
from snowflake.core import Root

service = (Root(session)
    .databases["my_db"]
    .schemas["my_schema"]
    .cortex_search_services["review_search"])
response = service.search(query=question, columns=["chunk", "product"], limit=5)
```

**Question: How do you generate a grounded answer from retrieved chunks?**
Insert retrieved chunks into a prompt that instructs the model to answer only from that context and cite sources, then send it to `AI_COMPLETE`. Return the answer with its supporting chunks.

**Question: What comes after a working prototype?**
Consider multimodal inputs, agents, and production work such as authentication, permissions, external APIs, alerts, and monetization. The habit stays: ideate, build, evaluate, iterate, and repeat.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Prototype | Quick disposable version built to test and learn. |
| MVP | Smallest version that solves the real problem. |
| MAP | Mission, Audience, Priorities framework for scoping. |
| Streamlit | Python library that turns scripts into interactive web apps. |
| Session state | Per-session storage that survives Streamlit reruns. |
| `st.cache_data` | Decorator that caches function results to avoid repeated work. |
| Snowsight | Snowflake web interface for data, notebooks, and apps. |
| Virtual warehouse | Independent Snowflake compute cluster used for queries. |
| Stage | Secure Snowflake upload zone for files before loading or parsing. |
| Snowpark DataFrame | Lazy DataFrame executed inside Snowflake. |
| Cortex | Snowflake's managed suite of AI functions and search services. |
| `AI_PARSE_DOCUMENT` | Cortex function that extracts text and structure from documents. |
| `AI_SENTIMENT` | Cortex function returning categorical sentiment labels and aspects. |
| `AI_COMPLETE` | Cortex function that generates text with a supported LLM. |
| Streamlit in Snowflake | Internal Streamlit app running inside a Snowflake account. |
| Streamlit Community Cloud | Free hosting for GitHub-backed public or private Streamlit apps. |
| RBAC | Role-based access control governing users and data permissions. |
| Impact-effort matrix | Prioritization grid favoring high-impact, low-effort changes. |
| Prompt augmentation | Injecting relevant data into a prompt as context. |
| RAG | Retrieval-augmented generation grounded in retrieved facts. |
| Cortex Search | Snowflake managed hybrid search service for RAG. |
| Chunking | Splitting documents into smaller overlapping passages for retrieval. |
| Fine-tuning | Training a model to learn style or behavior for repeated tasks. |

---

## Formulas

- **MAP:** `Mission + Audience + Priorities`
- **MVP loop:** `Plan → Build → Test → Learn → Improve → Repeat`
- **Prototype threshold:** `done ≈ 80% of core workflow`
- **RAG answer:** `answer = generate(query, retrieve(query, corpus))`
- **Chunk step:** `step = chunk_size - overlap`
- **Impact-effort priority:** `priority ∝ impact / effort`
- **Feedback loop:** `feedback → prioritize → build → validate → repeat`

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
