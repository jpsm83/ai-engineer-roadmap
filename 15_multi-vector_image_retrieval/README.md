# Multi-Vector Image Retrieval

Hands-on scripts for the DeepLearning.AI / Qdrant **Multi-vector Image Retrieval** course. The lessons progress from ColBERT late interaction to ColPali visual document retrieval, memory optimizations, MUVERA compression, and a multi-modal RAG pipeline.

All scripts are converted from the course notebooks into standalone Python files and adapted to run locally (in-memory Qdrant, browser-based visualizations, local sample data, and embedded helper functions).

## Files

| File | Lesson | What it covers |
| :--- | :--- | :--- |
| `01_multi-vector_text_retrieval_colBERT.py` | L1 — ColBERT | Token-level late interaction, ColBERT embeddings, MaxSim similarity matrices, and comparing ColBERT vs. dense retrieval in Qdrant. |
| `02_multi-vector_image_retrieval_colPali.py` | L2 — ColPali | How ColPali tokenizes images into patches, document/query embeddings, token-to-patch similarity maps, indexing pages in Qdrant, and visual document search. |
| `03_memory_optimization_techniques_for_colPali.py` | L3 — ColPali Optimizations | Vector quantization, row/column pooling, hierarchical token pooling, and comparing optimized vector representations. |
| `04_muvera_embeddings.py` | L4 — MUVERA | Compressing multi-vector ColPali embeddings into fixed-dimensional MUVERA encodings, comparing ColPali vs. MUVERA speed/precision, and two-stage prefetch retrieval. |
| `05_building_multi-modal_rag_with_colPali.py` | L5 — Multi-modal RAG | Full retrieval-augmented generation pipeline using ColPali, MUVERA, two-stage retrieval, reranking strategies, and an OpenAI vision model for answering with retrieved page images. |
| `helper.py` | Shared | Reference helper functions from the course (loading embeddings, displaying search results, optimization and MUVERA utilities). |
| `requirements.txt` | Dependencies | Pinned tutorial dependency versions. |
| `ro_shared_data/attention-is-all-you-need/` | Local data | Sample "Attention Is All You Need" page images and ColSmol embeddings used by lesson 2. |
| `ro_shared_data/pdfs/` | Local data | Local sample parquet fixtures used by lessons 3–5 (`colpali-embeddings-chunk-001.parquet`, `query-embeddings.parquet`). |

## Setup

```bash
cd 15_multi-vector_image_retrieval
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Some notes:

- The scripts insert `ro_shared_data/...` paths relative to the folder, so they can be run from any working directory.
- Qdrant runs in local `:memory:` mode (`QdrantClient(":memory:")`), so no Docker server is needed. Data inserted in a run is not persisted after the script exits.
- Plotly and similarity-map visualizations open in the browser; the lesson 2 similarity map is also saved as `similarity_map.png`.
- Lesson 5 uses `OPENAI_API_KEY` (from the repository root `.env`) for generated answers. Retrieval and visualization still run without a key.
- First runs may download model weights/caches from Hugging Face (ColBERT, ColSmol/ColPali) or fastembed.
- Lessons 3–5 include local fallbacks that create the expected sample parquet files from the lesson 2 attention embeddings when the private course dataset is absent.

## Run a lesson

```bash
source .venv/bin/activate
python 01_multi-vector_text_retrieval_colBERT.py
python 02_multi-vector_image_retrieval_colPali.py
python 03_memory_optimization_techniques_for_colPali.py
python 04_muvera_embeddings.py
python 05_building_multi-modal_rag_with_colPali.py
```

For notebook-style exploration, the original lessons live at [deeplearning.ai/courses/multi-vector-image-retrieval](https://www.deeplearning.ai/courses/multi-vector-image-retrieval).
