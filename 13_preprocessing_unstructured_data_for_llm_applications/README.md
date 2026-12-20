# Preprocessing Unstructured Data for LLM Applications

Local, runnable Python ports of the five coding lessons in DeepLearning.AI's
[Preprocessing Unstructured Data for LLM Applications](https://learn.deeplearning.ai/courses/preprocessing-unstructured-data-for-llm-applications)
course (lessons L2–L6). The scripts stay close to the tutorial notebooks; only
the notebook UI helpers and environment-specific details were adapted for local
execution.

## Scripts

| Script | Lesson | What it demonstrates |
| --- | --- | --- |
| `01_normalizing_the_content.py` | L2: Normalizing the Content | Parses `medium_blog.html`, `msft_openai.pptx`, and `CoT.pdf`, then prints the normalized Unstructured elements. The PDF goes through the Unstructured API with `hi_res` parsing and table-structure inference. |
| `02_metadata_extraction_and_chuncking.py` | L3: Metadata Extraction and Chunking | Extracts chapter titles and `parent_id` metadata from `winter-sports.epub`, loads the elements into a local ChromaDB collection with chapter metadata, runs a chapter-filtered query, and chunks the document with `chunk_by_title`. |
| `03_processing_pdfs_and_images.py` | L4: Preprocessing PDFs and Images | Compares local HTML parsing of `el_nino.html` with local fast PDF parsing of `el_nino.pdf`, then runs document layout detection (`hi_res` + `yolox`) through the Unstructured API and prints element categories/counts. |
| `04_extracting_tables.py` | L5: Extracting Tables | Extracts a table from `embedded-images-tables.pdf`, reads its `Table` text and `text_as_html`, pretty-prints the HTML with `lxml`, and summarizes it with a LangChain chain and OpenAI. |
| `05_build_your_own_rag_bot.py` | L6: Build Your Own RAG Bot | Builds a RAG bot over the Donut paper, slide deck, and README: extracts and filters the PDF table/references/headers, chunks all documents with `chunk_by_title`, stores them in Chroma with OpenAI embeddings, and answers questions with source-aware `ConversationalRetrievalChain`, including a source-filtered README question. |

## Project layout

```text
13_preprocessing_unstructured_data_for_llm_applications/
├── 01_normalizing_the_content.py
├── 02_metadata_extraction_and_chuncking.py
├── 03_processing_pdfs_and_images.py
├── 04_extracting_tables.py
├── 05_build_your_own_rag_bot.py
├── README.md
├── requirements.txt
├── example_files/       # input documents used by the scripts
├── images/              # notebook reference screenshots (not loaded by scripts)
├── chroma_tmp/          # created by script 02 for its local ChromaDB client
└── .venv/               # local Python environment (not committed)
```

### Example files

- `medium_blog.html`, `msft_openai.pptx`, `CoT.pdf` — lesson 01 inputs.
- `winter-sports.epub` (plus the PDF preview) — lesson 02 input.
- `el_nino.html`, `el_nino.pdf` — lesson 03 inputs.
- `embedded-images-tables.pdf` — lesson 04 input.
- `donut_paper.pdf`, `donut_slide.pptx`, `donut_readme.md` — lesson 05 inputs.

The files in `images/` mirror the visual aids referenced in the tutorial
notebooks; the corresponding `Image(...)` display cells are left as comments in
the scripts.

## Setup

The local `.venv/` uses Python 3.14. To recreate the environment:

```bash
cd 13_preprocessing_unstructured_data_for_llm_applications
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` pins the packages needed by all five scripts, including the
Unstructured parsers, ChromaDB, `pdfplumber`/`lxml`, and the LangChain packages.

## Environment variables

The scripts load a `.env` file from this folder or a parent folder (including
the repository root) via `python-dotenv`. Example:

```dotenv
OPENAI_API_KEY=your_openai_key

# Optional: needed for the Unstructured API sections.
# The scripts also accept UNSTRUCTURED_API_KEY as an alias.
DLAI_API_KEY=your_unstructured_key

# Optional API URL overrides (defaults to https://api.unstructured.io/).
# DLAI_API_URL=https://api.unstructured.io/
# UNSTRUCTURED_API_URL=https://api.unstructured.io/
```

- `OPENAI_API_KEY` is required for lesson 04 summarization and for embeddings
  and chat answers in lesson 05. Lesson 04 skips summarization cleanly if it is
  missing.
- An Unstructured API key is optional locally: the API sections that have local
  fallbacks run without it, while lesson 01's PDF API example and lesson 03's
  layout-detection API example are skipped with a message.

## Running

Run each script from this folder (the scripts also `chdir` to their own folder
so `example_files/` paths resolve correctly):

```bash
python 01_normalizing_the_content.py
python 02_metadata_extraction_and_chuncking.py
python 03_processing_pdfs_and_images.py
python 04_extracting_tables.py
python 05_build_your_own_rag_bot.py
```

## Local adaptations

- The hosted notebook `Utils.py` and `panel` upload widgets are replaced with
  direct `.env` loading, `print()` output, and a listing of `example_files/`.
- The scripts use the current Unstructured SDK request shape:
  `operations.PartitionRequest(partition_parameters=req)`.
- When no Unstructured API key is configured (or an API call fails), local
  fallbacks keep the lessons runnable:
  - Lesson 02 parses the EPUB with `partition_epub`.
  - Lesson 04 extracts the table from page 1 with `pdfplumber` and wraps it in
    an Unstructured `Table` element with `text_as_html`.
  - Lesson 05 parses the Donut paper locally with `partition_pdf(strategy="fast")`,
    restores the `References` heading as a `Title`, and adds a `pdfplumber`
    table element for the affiliation table.
- Lesson 05 filters complex nested metadata with `filter_complex_metadata`
  before loading documents into Chroma.
- Legacy LangChain chains and prompts are imported from `langchain_classic`
  (the tutorial's `langchain.chains` / `langchain.prompts` paths are removed on
  current LangChain / Python 3.14), and the Chroma vector-store wrapper comes
  from `langchain_community`.
- The deprecated tutorial OpenAI models (`gpt-3.5-turbo-1106` and
  `gpt-3.5-turbo-instruct`) are replaced with `gpt-4o-mini`.
- `tokenizers==0.22.2` is pinned because ChromaDB 1.5.9's default ONNX embedder
  fails with `tokenizers==1.0.0`.
