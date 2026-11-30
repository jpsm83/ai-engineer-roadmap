# LangChain: Chat with Your Data — Course Examples

This folder holds the coding examples for *LangChain: Chat with Your Data*
(DeepLearning.AI / LangChain). The scripts keep the course's lesson flow,
updated to the current LangChain packages (`langchain-core`,
`langchain-openai`, `langchain-classic`, `langchain-chroma`,
`langchain-text-splitters`, `langchain-pymupdf4llm`), one file per lesson.
Together they go from loading documents, through splitting, embeddings, and
retrieval, to a one-shot question chain and a chat UI over your own files.

- `01_documentation_loading.py` — turn a source into `Document` objects
  (`page_content` plus `metadata`). The active example loads the first CS229
  lecture with `PyMuPDF4LLMLoader`, then fetches a GitHub handbook page with
  `requests` and BeautifulSoup and prints the first 500 characters. YouTube
  audio plus Whisper, and the Notion markdown walk, sit in triple-quoted
  blocks.
- `02_document_splitting.py` — `CharacterTextSplitter`,
  `RecursiveCharacterTextSplitter`, `TokenTextSplitter`, and
  `MarkdownHeaderTextSplitter`. It splits toy strings, the first lecture,
  and the Notion export. Nothing is printed; the return values only show in
  a notebook or REPL.
- `03_vectorstores_and_embedding.py` — embed three short sentences, then
  build a Chroma index of the three CS229 lectures (lecture 01 is loaded
  twice on purpose). The active example searches "regression in the third
  lecture" and prints each hit's metadata plus the fifth chunk.
- `04_retrieval.py` — reloads that index and compares similarity search,
  maximum marginal relevance, a metadata filter, a self-query retriever,
  and contextual compression. The active example ranks lecture 01 with a
  local `SVMRetriever` and a local `TFIDFRetriever` and prints the first hit
  of each.
- `05_question_answering.py` — `RetrievalQA` over the Chroma index. The
  active example asks whether probability is a class topic, then asks a
  follow-up with no memory, and prints both answers. A custom prompt,
  `map_reduce`, and `refine` are built; their invokes are commented out.
- `06_chat.py` — the same retrieval chain, then a local
  `ConversationBufferMemory` and `ConversationalRetrievalChain`. The active
  example opens a Panel UI (`ChatWithYourData_Bot`) over lecture 01, with
  tabs for the conversation, the database lookup, chat history, and loading
  another PDF.
- `docs/cs229_lectures/` — `MachineLearning-Lecture01.pdf`,
  `MachineLearning-Lecture02.pdf`, and `MachineLearning-Lecture03.pdf`.
- `docs/Notion_DB/` — a Markdown export of Blendle's employee handbook,
  read by `01` (commented) and `02`.
- `docs/chroma/` — the local Chroma index. `03` deletes and rebuilds it;
  `04`, `05`, and `06` reload it.
- `docs/youtube/` — directory `01` creates. The download into it is
  commented out, so the folder stays empty.

Fast-reference Q&A for the same course:
[study_docs_qa/03_prompting_and_integration/07_langchain_chat_with_your_data.md](../study_docs_qa/03_prompting_and_integration/07_langchain_chat_with_your_data.md).

For a beginner-friendly study reference about `.venv/`, `__pycache__/`, and
the `__init__` method, see
[PYTHON_REFERENCE.md](../PYTHON_REFERENCE.md) at the repository root. It applies
to every Python folder in this repository.

## Project layout

```
08_langchain_chat_with_your_data/
├── .venv/                                 # local virtual environment (gitignored)
├── __pycache__/                           # compiled bytecode, if Python created it (gitignored)
├── README.md
├── requirements.txt                       # pinned dependencies for this folder
├── 01_documentation_loading.py
├── 02_document_splitting.py
├── 03_vectorstores_and_embedding.py
├── 04_retrieval.py
├── 05_question_answering.py
├── 06_chat.py
└── docs/
    ├── chroma/                            # Chroma index written by 03, read by 04–06
    ├── cs229_lectures/                    # three lecture PDFs
    ├── Notion_DB/                         # Blendle handbook Markdown export
    └── youtube/                           # created by 01; the download is commented out
```

Each folder that has its own Python code can have its own `.venv/`. The
repository root `.gitignore` ignores every `.venv/` and `__pycache__/`, so
neither is committed.

Credentials live in a single `.env` at the **repository root** (one level above
this folder), so every script in the repository shares it:

```
ai-engineer-roadmap/
├── .env                                    # real credentials (gitignored)
└── 08_langchain_chat_with_your_data/
    └── 01_documentation_loading.py
```

## First-time setup

This folder works with the system Python (here, 3.14). Check your version:

```bash
python3 --version
```

Then:

```bash
cd ~/code/ai-engineer-roadmap/08_langchain_chat_with_your_data
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### What each step does

**`cd ~/code/ai-engineer-roadmap/08_langchain_chat_with_your_data`** moves
into the folder that contains the scripts. The environment is created here,
next to the code it is used for.

**`python3 -m venv .venv`** creates a self-contained virtual environment in
`.venv/`, so packages are installed for this project without modifying your
system Python.

**`source .venv/bin/activate`** makes `python` and `pip` point into `.venv/`.
You will usually see `(.venv)` in your prompt.

**`pip install -r requirements.txt`** installs the pinned packages into
`.venv/`:

- `python-dotenv==1.2.4` — loads `OPENAI_API_KEY` from `.env`.
- `openai==3.60.0` — OpenAI Python client. `01` and `02` construct
  `OpenAI()`. `03` through `06` set `openai.api_key` from the environment;
  the chat and embedding calls go through `ChatOpenAI` and
  `OpenAIEmbeddings`.
- `langchain-core==1.8.5` — `Document`, `PromptTemplate`, retriever base
  classes, and `InMemoryVectorStore` (the chatbot store in `06`).
- `langchain-text-splitters==1.2.0` — character, recursive, token, and
  Markdown-header splitters.
- `langchain-openai==1.8.5` — `OpenAIEmbeddings` and `ChatOpenAI`.
- `langchain-chroma==1.2.0` — the local Chroma vector store.
- `langchain-classic==1.1.0` — `RetrievalQA`,
  `ConversationalRetrievalChain`, `SelfQueryRetriever`,
  `ContextualCompressionRetriever`, and the memory base class.
- `langchain-pymupdf4llm==1.28.0` — `PyMuPDF4LLMLoader`, one Markdown
  document per PDF page.
- `scikit-learn==1.9.1` — the linear SVM and TF-IDF retrievers in
  `04_retrieval.py`.
- `lark==1.3.1` — parses the filter `SelfQueryRetriever` builds in `04`.
- `tiktoken==0.14.0` — token counts for `TokenTextSplitter` in `02`.
- `requests==2.34.2` — downloads the handbook page in `01`.
- `beautifulsoup4==4.15.0` — turns that HTML into text.
- `yt-dlp==2026.11.23` and `yt-dlp-ejs==0.8.0` — YouTube audio download in
  the commented block of `01`.
- `panel==1.11.1` — the `ChatWithYourData_Bot` UI in `06_chat.py`.

`numpy` is imported by `03` and `04` and comes in with `scikit-learn`.
`pydantic` is imported by `04` and `06` and comes in with LangChain.
`param` is imported by `06` and comes in with `panel`. They are not pinned
on their own lines in `requirements.txt`.

`requirements.txt` is the Python equivalent of `package.json` in a Node
project: it records the exact versions this folder needs, so the environment can
be recreated elsewhere.

> `os`, `sys`, `datetime`, `warnings`, `shutil`, `pathlib`, `typing`, and
> `concurrent.futures` are part of Python's standard library, so they are
> **not** installed with `pip`. Importing them always works.

## Credentials: keep them secret

The scripts read one environment variable:

- `OPENAI_API_KEY`

This is a **critical secret**. It can be used to call OpenAI and bill your
account, so it must never be committed, pasted into chat, or shared.

It lives in a single `.env` file at the **repository root**. Create or edit it:

```bash
cd ~/code/ai-engineer-roadmap
nano .env
```

Add this line (alongside any other keys this repo already uses):

```dotenv
OPENAI_API_KEY=your-secret-key
```

Rules for this file:

- `.env` is listed in the repository-root `.gitignore`, so Git ignores it.
- There is no committed template: never put real keys in a tracked file.
- If you ever commit a key by accident, rotate it immediately in OpenAI.
- The scripts load `.env` with `load_dotenv(find_dotenv())`, which walks up
  from the current working directory. Run them from this folder or
  elsewhere inside the repository so they can find the root `.env`.

## Running the scripts

Every time you open a **new terminal**, activate the environment first:

```bash
cd ~/code/ai-engineer-roadmap/08_langchain_chat_with_your_data
source .venv/bin/activate

python 01_documentation_loading.py
python 02_document_splitting.py
python 03_vectorstores_and_embedding.py
python 04_retrieval.py
python 05_question_answering.py
python 06_chat.py
```

Run `03` before `04`, `05`, and `06`. Those three reload `docs/chroma/`
instead of embedding the lectures again. Paths are relative, so run every
script from this folder.

By default each file runs its last uncommented example; earlier ones sit in a
triple-quoted block or behind `#`. Uncomment one block at a time if you want
to replay a specific step.

`01_documentation_loading.py` loads lecture 01 and does not print it. It
then requests the Basecamp handbook page and prints the first 500 characters
of the extracted text. `OpenAI()` runs at import, so the key must be set
even though the Whisper block is commented out. Uncommenting that block
downloads audio with `yt-dlp` into `docs/youtube/` and transcribes it with
`whisper-1`.

`02_document_splitting.py` also constructs `OpenAI()` and then only splits
text. From the terminal the file finishes with no output. `len(...)`,
`split_text`, and `md_header_splits[0]` show a value in a notebook or REPL.

`03_vectorstores_and_embedding.py` deletes `docs/chroma/` and embeds every
chunk of the three lectures (lecture 01 twice). That is the expensive step
in this folder. It also embeds the three dog/weather sentences. The prints
that remain are the metadata of the five regression hits and the text of
`docs[4]`.

`04_retrieval.py` embeds a three-sentence mushroom example into a second,
in-memory Chroma, then runs similarity search, MMR, and a metadata filter
on the lecture index. Those results are not printed. It builds a
`SelfQueryRetriever` (the `invoke` is in a triple-quoted block) and two
compression retrievers (their invokes are commented out). The part that
prints loads lecture 01 again, embeds its chunks for `SVMRetriever`, ranks
the same chunks with TF-IDF, and prints the top document from each.

`05_question_answering.py` embeds the question while it searches, then
calls the chat model. The prompt-template chain runs and its prints are
commented out, so that call still happens. `map_reduce` and `refine` are
only constructed. The two printed answers are "Is probability a class
topic?" and the follow-up "why are those prerequesites needed?". The second
question has no chat history, so it is searched as written.

`06_chat.py` embeds one question against the Chroma index, builds
`RetrievalQA` and `ConversationalRetrievalChain`, and leaves those invokes
commented out. `cbfs()` then loads lecture 01, embeds it into
`InMemoryVectorStore`, and `dashboard.show()` starts a local Panel server
and opens `ChatWithYourData_Bot`. Leave that process running while you
chat. A follow-up uses the history stored on the page. Configure can load
another PDF (saved as `temp.pdf` in this folder). Ctrl+C stops the server.
The diagram on the Configure tab points at `./img/convchain.jpg`, which is
not in this folder, so that image stays blank.

You can tell the environment is active because `(.venv)` appears at the start of
your prompt. To check which Python is being used:

```bash
which python
```

It should print a path inside `08_langchain_chat_with_your_data/.venv/bin/`.

`__pycache__/` is created by Python when it compiles a local module. You do
not create it by hand. Running these files as the main program often does
not write a cache for that file; that is normal. Deleting `__pycache__/` is
safe. Python regenerates it when needed.

## When you are done

```bash
deactivate
```

This restores your terminal to the system Python. It does **not** delete the
environment or uninstall anything, so you can activate it again later.

## Coming back later

You do **not** need to reinstall anything:

```bash
cd ~/code/ai-engineer-roadmap/08_langchain_chat_with_your_data
source .venv/bin/activate
python 01_documentation_loading.py
deactivate
```

## Virtual environment rules

- A virtual environment contains **absolute paths**. It cannot be moved or
  renamed. If it is in the wrong folder, delete it and create it again.
- Only one environment can be active in a terminal at a time. Run `deactivate`
  before activating a different one.
- Activation is per terminal. A new terminal starts with the system Python, so
  activate the environment again.

## Course notes that differ from the original notebooks

The notebooks used `langchain.document_loaders`, `langchain.text_splitter`,
`langchain.vectorstores`, `langchain.chat_models.ChatOpenAI`,
`langchain.chains`, and `langchain.memory`, with `gpt-3.5-turbo` and
`temperature=0`. This folder splits those imports across `langchain_core`,
`langchain_openai`, `langchain_classic`, `langchain_chroma`,
`langchain_text_splitters`, and `langchain_pymupdf4llm`. Chains are called
with `invoke`. Until 2028-01-01, `05` and `06` set `llm_model` to
`gpt-5-nano` (`gpt-6-luna` after that date). `04` hardcodes `gpt-5-nano`.

PDFs load with `PyMuPDF4LLMLoader` (one document per page) instead of
`PyPDFLoader`. The URL example uses `requests` and BeautifulSoup instead of
`WebBaseLoader`. Notion is a `Path.glob` over `docs/Notion_DB/**/*.md`
instead of `NotionDirectoryLoader`. The YouTube block uses `yt-dlp` plus
`client.audio.transcriptions.create` instead of `YoutubeAudioLoader` and
`OpenAIWhisperParser`.

Chroma comes from `langchain_chroma`. Passing `persist_directory` to
`Chroma.from_documents` writes `docs/chroma/`; there is no `vectordb.persist()`.
`03` deletes that directory before each rebuild. The chatbot store in `06`
is `InMemoryVectorStore`, not `DocArrayInMemorySearch`.

`04` keeps the course's retrievers as local classes: `ChromaTranslator` for
self-query filters, `SVMRetriever`, and `TFIDFRetriever`. `06` keeps a local
`ConversationBufferMemory` (a message list on `BaseMemory`) instead of the
deprecated `langchain.memory` class. The Panel chat bubble uses `styles=`.

The chat chain inside `load_db` still passes `temperature=0`. `gpt-5-nano`
accepts only the default temperature (`1`). A question in the Panel UI can
fail with `BadRequestError` until that argument is `1` or omitted.

## Troubleshooting

- `ModuleNotFoundError: No module named 'langchain_core'` /
  `'langchain_openai'` / `'langchain_classic'` / `'langchain_chroma'` /
  `'langchain_text_splitters'` / `'langchain_pymupdf4llm'`: the environment
  is not activated, or the packages were installed elsewhere. Activate it
  and run `pip install -r requirements.txt`.
- `ModuleNotFoundError: No module named 'dotenv'`: install with
  `pip install python-dotenv` inside the activated environment, or
  `pip install -r requirements.txt`.
- `ModuleNotFoundError: No module named 'openai'` / `'bs4'` / `'sklearn'` /
  `'lark'` / `'tiktoken'` / `'panel'`: install with
  `pip install -r requirements.txt` inside the activated environment.
- `FileNotFoundError` for a lecture PDF, or an empty Chroma collection:
  the scripts use paths relative to this folder. `cd` here before running
  them. If `04`, `05`, or `06` cannot search the lectures, run
  `03_vectorstores_and_embedding.py` once so it rebuilds `docs/chroma/`.
- `KeyError: 'OPENAI_API_KEY'`: `03` through `06` read
  `os.environ['OPENAI_API_KEY']`. The variable was never set.
- `OpenAIError` / `AuthenticationError` / `401` from `01` or `02`:
  `OpenAI()` found no key. Put `OPENAI_API_KEY` in the root `.env` and run
  from this folder so `find_dotenv()` can walk up to it.
- `01_documentation_loading.py` fails in `requests.get`: the GitHub URL is
  unreachable. Retry when you have a network connection.
- `02_document_splitting.py` exits immediately and prints nothing: that is
  the current file. The split results are not passed to `print`.
- `BadRequestError: 'temperature' does not support 0 with this model`:
  the Panel chain in `06_chat.py` passes `temperature=0`. `gpt-5-nano`
  accepts only `1`.
- `06_chat.py` sits for a while before a browser opens: `cbfs()` embeds
  lecture 01 before `dashboard.show()`. Leave the terminal open.
- `06_chat.py` exits before a browser opens: Panel could not bind a port,
  or the process was interrupted. Run it from this folder with the
  environment activated.
- The Configure tab has a blank image: `./img/convchain.jpg` is not in
  this folder. The chat still works.

## Managing dependencies

`requirements.txt` in this folder lists the packages this example needs, pinned
to exact versions. It plays the same role as `package.json` in a Node project:
it is the record of what must be installed.

To install (or reinstall) everything into an activated environment:

```bash
cd ~/code/ai-engineer-roadmap/08_langchain_chat_with_your_data
source .venv/bin/activate
pip install -r requirements.txt
```

If you add a package you intend to keep, add its pinned version to
`requirements.txt` by hand. Prefer a short list of **direct** imports
(`python-dotenv`, `openai`, `langchain-core`, `langchain-text-splitters`,
`langchain-openai`, `langchain-chroma`, `langchain-classic`,
`langchain-pymupdf4llm`, `scikit-learn`, `lark`, `tiktoken`, `requests`,
`beautifulsoup4`, `yt-dlp`, `yt-dlp-ejs`, `panel`) over `pip freeze`, which
also dumps transitive packages.
