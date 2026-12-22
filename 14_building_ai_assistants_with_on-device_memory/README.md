# Building AI Assistants with On-Device Memory

Local Python script versions of the DeepLearning.AI course
*Building AI Assistants with On-Device Memory* (Qdrant). The scripts follow the
course notebooks and helpers closely, with the notebook-only display/upload
cells adapted for terminal execution. Everything runs offline on-device on
Qdrant Edge shards using FastEmbed (Nomic for text, CLIP for images) and
`onnx-asr` (Whisper) for speech-to-text — no LLM and no API keys are involved.

## Files

| File | Description |
| --- | --- |
| `01_building_the_memory.py` | L3: Building the Memory. Creates an empty Qdrant Edge shard with named `text` (768-d) and `image` (512-d) cosine spaces, embeds and upserts notes from `ro_shared_data/memories.json`, searches by similarity, builds payload indexes and runs filtered queries (category + price), stores/retrieves photos with CLIP, deletes a point with `delete_points`, and plots the lookup latency curve. |
| `02_building_the_voice_assistant.py` | L4: Building the Voice Assistant. Loads a day of text notes, photos, and voice memos from `ro_shared_data/`, transcribes the audio locally with Whisper, stores text and voice transcripts in the text space and photos in the image space, and exposes a `recall(question)` with separate `Photos`, `Voice Notes`, and `Text Notes` sections plus per-lane score thresholds. Also transcribes a spoken `question.wav` and adds a brand-new memory that can be recalled immediately. |
| `03_learning_through_memory.py` | L5: Learning Through Memory. Seeds unrelated objects, tests and then teaches a new object (`rubber duck`) from example photos as image vectors (no retraining), calibrates a recognition threshold (`0.80`) from score distributions via `threshold_calibration`, builds a combined text+image assistant shard with a taught object note, and adds freshness re-ranking (7-day half-life, 0.2 weight) so newer memories can outrank older ones. Ends by reloading the shard from disk and answering everyday questions with text + photo retrieval. |
| `04_practice_on_ai_coding_lab.py` | L8: Practice on AI Coding Lab. The self-contained, runnable result of the lab's build brief: deterministic local fixtures → one Qdrant Edge shard → voice/text/photo ingest → two separate recall lanes with freshness and in-query filters → teaching, threshold calibration, and recognition → delete/reload persistence → offline acceptance checks AC1–AC18. Also serves a single-file FastAPI preview app on port `4000`. |
| `helper.py` | Shared course helpers: embedding models (Nomic, CLIP), Whisper transcription, shard/setup and store/search wrappers, freshness formula, tables/views and plots, uploader fallbacks, plus optional Qdrant Cloud sync helpers (`cloud_client`, `cloud_points`, `push_note`, `fetch_snapshot`). Imported as `from helper import *` by the lesson scripts. |
| `requirements.txt` | Pinned Python dependencies for all scripts. |

## Project layout

```text
14_building_ai_assistants_with_on-device_memory/
├── 01_building_the_memory.py
├── 02_building_the_voice_assistant.py
├── 03_learning_through_memory.py
├── 04_practice_on_ai_coding_lab.py
├── helper.py
├── README.md
├── requirements.txt
├── ro_shared_data/              # read-only course data shared by the lessons
│   ├── memories.json            # 42 memories: 20 text, 17 photo, 5 voice
│   ├── recent_days.json         # 102 older notes, for history/freshness demos
│   ├── images/                  # 17 day photos + CREDITS.json
│   ├── bank/                    # 165 bank photos for CLIP image search (L3)
│   ├── audio/                   # 5 voice memos + question.wav + README.md
│   ├── objects/                 # object photos (rubber duck, etc.) + README/credits
│   └── notes_on_shared_data.txt
└── .venv/                       # local Python environment (not committed)
```

Generated at runtime (not committed):

- `mem_shard/` — shard written by `01_building_the_memory.py`
- `day_shard/` — shard written by `02_building_the_voice_assistant.py`
- `object_shard/`, `assistant_shard/` — shards written by `03_learning_through_memory.py`
- `fixtures/` — deterministic synthetic corpus created by `04_practice_on_ai_coding_lab.py` (images, objects, audio, `day_memories.json`, `earlier_days.json`, `calibration.json`)
- `practice_lab_shard/`, `practice_lab_checks/` — lab store and check workspace created by script 04
- `retrieved_photo.jpg` — the last single photo shown/retrieved by a lesson
- `my_photos/` — optional local uploads for the L5 uploader (falls back to bundled rubber duck photos)

## Setup

Requires Python 3.12 or newer (validated with Python 3.14.6).

```bash
cd ~/code/ai-engineer-roadmap/14_building_ai_assistants_with_on-device_memory
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The first run downloads the local models (Nomic text embedder, CLIP
vision/text encoders, Whisper base via `onnx-asr`, and for script 04 a Piper
voice used only when building the fixture audio). After that they are cached
and the scripts work offline, including with no API keys or `.env` file.

## Running

Run each script from this folder (they also `chdir` to their own directory so
relative `ro_shared_data/` paths resolve the same way they do in the notebooks):

```bash
python 01_building_the_memory.py
python 02_building_the_voice_assistant.py
python 03_learning_through_memory.py
python 04_practice_on_ai_coding_lab.py
```

Script 04 has additional entry points:

```bash
# Run walkthrough + acceptance checks AC1-AC18 (exits non-zero on failure)
python 04_practice_on_ai_coding_lab.py

# Serve the FastAPI preview app at http://localhost:4000
python 04_practice_on_ai_coding_lab.py --serve

# Rebuild the lab store from fixtures before serving
python 04_practice_on_ai_coding_lab.py --serve --reset
```

The preview app (single process, HTTP-only, bound to `0.0.0.0:4000`) exposes
`GET /`, `GET /api/info`, `POST /api/recall` (question, optional category and
`max_price`), and `POST /api/recognize` (fixture object filename only).

## Lesson mechanics worth remembering

- **One open shard per process.** Qdrant Edge keeps one shard handle open at a
  time. In script 03, opening `assistant_shard` later would invalidate the
  earlier `object_shard` handle, so the script closes it and reopens it with
  `EdgeShard.load(...)`. Never call `new_shard(...)` to "fix" a stale handle —
  it wipes the directory; `EdgeShard.load` preserves data.
- **Per-lane scores.** Nomic text similarity and CLIP image similarity live on
  different scales, so the assistant keeps separate retrieval lanes and
  thresholds (`min_text_score=0.6`, `min_photo_score=0.23`) rather than
  blending scores into a single ranking.
- **Recognition vs. retrieval.** Nearest-neighbor search always returns its
  closest point; recognition turns that into a known/unknown decision by
  comparing the top score against a threshold calibrated between the highest
  non-match and lowest match distributions.
- **Freshness ranking.** Meaning alone has no sense of time. Scripts 03 and 04
  add a `Formula`/`Prefetch` freshness boost (exponential decay, 7-day
  half-life, 0.2 weight) so recent memories can outrank older, equally
  relevant ones.
- **Optional cloud sync.** `helper.py` also includes Qdrant Cloud helpers
  (`cloud_client`, `cloud_points`, `push_note`, `fetch_snapshot`) for the
  course appendix; the lessons themselves run fully locally without them.

## Local adaptations

- Notebook rich HTML output is rendered to readable terminal text via the
  `display` / `_html_to_text` helpers in each script; single retrieved photos
  are written to `retrieved_photo.<ext>`.
- Jupyter upload boxes (`photo_uploader`, `object_photos`) are skipped locally
  and fall back to the bundled rubber duck photos unless files are placed in
  `my_photos/teach` and `my_photos/test`.
- `display(Audio(...))` prints `[audio: <file>]` instead of playing audio.
- Latency in `01_building_the_memory.py` is plotted from the course's
  pre-measured reference curve rather than timing a 250k-vector store live.
- Script 04 generates its own deterministic fixture corpus (seeded images and
  Piper-synthesized voice memos, fixed corpus day) so results reproduce
  exactly without depending on wall-clock time or external downloads beyond
  the first model/fixture setup.

Fast-reference Q&A for the same course:
[study_docs_qa/04_embeddings_&_RAG/05_building_ai_assistants_with_on-device_memory.md](../study_docs_qa/04_embeddings_&_RAG/05_building_ai_assistants_with_on-device_memory.md).
