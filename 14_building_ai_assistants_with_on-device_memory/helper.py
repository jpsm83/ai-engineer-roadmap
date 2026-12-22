"""Helper functions for the course notebooks.

Plumbing for the lessons: the on-device embedding models, speech-to-text for
the voice notes, the result tables and charts the lessons print, and the stores
and searches the lessons repeat. Each Qdrant call is written out in the
notebook of the lesson that teaches it; after that, the repeat lives here.
"""
import gc
import json
import math
import os
import shutil
import socket
from collections import Counter
from functools import lru_cache
from pathlib import Path

import matplotlib.pyplot as plt
from qdrant_edge import DecayKind, Distance, EdgeConfig, EdgeShard
from qdrant_edge import EdgeVectorParams, Expression, Formula
from qdrant_edge import Point, Prefetch, Query, QueryRequest, ScrollRequest
from qdrant_edge import UpdateOperation


# The lessons open with `from helper import *`; this is what that hands them.
# Lessons do `from helper import *`; this explicit list decides which names
# that wildcard import exposes (models, store/search wrappers, views, uploads).
__all__ = [
    "answers_table", "cloud_client", "cloud_points", "day_notes",
    "day_photos", "day_summary", "embed_image", "embed_query",
    "embed_query_clip", "embed_text", "fetch_snapshot", "file_size",
    "fresh_start", "freshness_ranking", "latency_curve",
    "load_day_and_history",
    "load_image", "load_memories", "memories_table", "memory_inbox",
    "memory_receipt",
    "new_shard", "object_photos", "photo_search", "photo_uploader",
    "point_card", "push_note", "recall", "receipt_table",
    "recent_text_search",
    "recognition_result", "recognize", "results_table", "save_shard",
    "seed_objects", "show", "show_example_object", "show_images",
    "show_photo_results", "show_taught_photos",
    "store_day", "store_notes", "store_photo_memories", "store_photos",
    "text_search", "threshold_calibration", "transcribe",
    "transcribe_notes", "vector_preview"
]


# Embedding models: Nomic for text, CLIP for images --------------------
# These names and dimensions are shared by the lessons and must match the
# named vector spaces they create in each shard.
NOMIC_MODEL = "nomic-ai/nomic-embed-text-v1.5"
NOMIC_DIM = 768


# lru_cache builds the model once per process and reuses it, so repeated
# embed calls do not reload model weights. The loader is lazy; importing
# helper does not download or load anything until the first embed call.
@lru_cache(maxsize=1)
def _text_model():
    from fastembed import TextEmbedding
    return TextEmbedding(NOMIC_MODEL)


# Lessons call embed_text with a list of documents to store. FastEmbed returns
# an iterator of numpy arrays; `tolist()` turns each into a plain
# list[float], and the outer list has one vector per input string.
def embed_text(texts):
    """Embed documents for storage. Returns list[list[float]] (one per input)."""
    return [v.tolist() for v in _text_model().embed(list(texts))]


# Lessons call embed_query for a question. Nomic needs a different task
# prefix for queries than for stored documents, so FastEmbed's `query_embed`
# is used instead of `embed` and returns one 768-d list[float].
def embed_query(text):
    """Embed a single query string.

    Nomic uses different task prefixes for documents and queries; FastEmbed's
    `query_embed` applies the query prefix so retrieval scores line up.
    """
    return next(_text_model().query_embed([text])).tolist()


# CLIP: one shared text/image space, for cross-modal recall in L3 and later.
# Nomic and CLIP scores sit on different scales, so photos live in their own
# named vector and a text query is embedded twice, once per space.
CLIP_VISION_MODEL = "Qdrant/clip-ViT-B-32-vision"
CLIP_TEXT_MODEL = "Qdrant/clip-ViT-B-32-text"
CLIP_DIM = 512


# Two separately cached encoders: vision embeds stored photos, text embeds a
# plain-English description into the same 512-d space so a text query can
# search the "image" vector space.
@lru_cache(maxsize=1)
def _clip_vision():
    from fastembed import ImageEmbedding
    return ImageEmbedding(CLIP_VISION_MODEL)


@lru_cache(maxsize=1)
def _clip_text():
    from fastembed import TextEmbedding
    return TextEmbedding(CLIP_TEXT_MODEL)


# Lessons pass file paths to embed_image; returns one 512-d list[float] per
# path, in the same order as the input.
def embed_image(paths):
    """Embed image files with CLIP's vision encoder. Returns list[list[float]]."""
    return [v.tolist() for v in _clip_vision().embed(list(paths))]


# Lessons use this for both URL and local-path photo inputs. Local paths are
# returned unchanged; http(s) links are downloaded, decoded to RGB, and saved
# as a temp JPEG so the rest of the pipeline only deals with local files.
def load_image(url_or_path):
    """Return a local image path, fetching http(s) URLs to a temp JPEG first.

    A path to a file already on disk passes straight through, so the upload
    button and a filename typed by hand both land here.
    """
    if not str(url_or_path).startswith(("http://", "https://")):
        return url_or_path
    import io
    import os
    import tempfile
    import urllib.parse
    import urllib.request
    from PIL import Image

    # A search-results link points at a viewer page and carries the real
    # image URL in its imgurl parameter.
    query = urllib.parse.parse_qs(urllib.parse.urlparse(url_or_path).query)
    url = query.get("imgurl", [url_or_path])[0]

    # Fetch with a browser-like User-Agent; if the response is not an image
    # Pillow raises OSError and we turn that into an actionable message.
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = response.read()
        image = Image.open(io.BytesIO(data)).convert("RGB")
    except OSError:
        raise ValueError(
            f"No image came back from this link:\n  {url[:90]}\n"
            "Right-click the image itself and copy the image address (it "
            "ends in .jpg or .png), or use the upload button instead."
        ) from None
    # mkstemp returns an open fd and path; close the fd and let Pillow write.
    fd, path = tempfile.mkstemp(suffix=".jpg")
    os.close(fd)
    image.save(path, "JPEG")
    return path


# Lessons call embed_query_clip with a description and use the returned 512-d
# list[float] as a Query.Nearest vector against `using="image"`.
def embed_query_clip(text):
    """Embed a text query into CLIP's space, to search the image vector."""
    return next(_clip_text().query_embed([text])).tolist()


# Upload folders and bundled fallback used by L5's photo uploader. The lesson
# gets the bundled rubber duck when no files have been placed here.
EXAMPLE_OBJECT = "./ro_shared_data/objects/rubberduck_"
TEACH_DIR = "./my_photos/teach"
TEST_DIR = "./my_photos/test"
IMAGE_TYPES = (".jpg", ".jpeg", ".png", ".webp")
_UPLOADS_RESET = False


# Returns the image files in an upload folder sorted oldest-first; [] when the
# folder has not been created yet. Used by object_photos and the HTML status.
def _uploaded(folder):
    """Photos sitting in an upload folder, oldest first."""
    path = Path(folder)
    if not path.is_dir():
        return []
    files = [f for f in path.iterdir() if f.suffix.lower() in IMAGE_TYPES]
    return sorted(files, key=lambda f: f.stat().st_mtime)


# The browser upload script needs paths relative to the Jupyter server root,
# not the kernel's working directory, because it calls the Contents API.
def _server_root():
    """The Jupyter server's root directory (JUPYTER_SERVER_ROOT, or home)."""
    return Path(os.environ.get("JUPYTER_SERVER_ROOT", str(Path.home()))).resolve()


def _relative_to_server_root(folder):
    """Path to `folder`, relative to the server root, forward-slashed.

    The browser-side upload script talks to the Jupyter Contents API, whose
    paths are relative to the server root -- not to this kernel's cwd.
    """
    return Path(folder).resolve().relative_to(_server_root()).as_posix()


# Builds one upload card as an HTML/JS snippet. The returned string is
# displayed by photo_uploader; when the user picks files, the script base64-
# encodes each and PUTs it to the Jupyter Contents API. This avoids requiring
# the ipywidgets front-end extension.
def _upload_box(folder, heading, hint, box_id):
    """One labelled upload card that PUTs files into `folder` via HTML/JS.

    Built on plain HTML output and the Jupyter Contents REST API rather than
    ipywidgets' `FileUpload`: some proxied JupyterLab setups fail to load the
    ipywidgets front-end JS, so the widget silently falls back to a text repr
    instead of rendering. Plain HTML/JS output always renders -- it needs no
    extension -- and the Contents API is core Jupyter server functionality,
    so this works wherever the notebook itself loads.
    """
    Path(folder).mkdir(parents=True, exist_ok=True)
    rel_path = _relative_to_server_root(folder)
    existing = [f.name for f in _uploaded(folder)]

    return f"""
<div style="display:inline-block;vertical-align:top;width:330px;
            font-family:inherit;border:1px solid #999;border-radius:6px;
            padding:10px;margin:4px 8px 4px 0;box-sizing:border-box;">
  <b>{heading}</b><br><small>{hint}</small><br><br>
  <input type="file" id="{box_id}" accept="image/*" multiple>
  <div id="{box_id}-status" style="margin-top:6px;">
    {_upload_status(folder)}
  </div>
</div>
<script>
(function() {{
  const input = document.getElementById("{box_id}");
  const status = document.getElementById("{box_id}-status");
  const relPath = {rel_path!r};
  const uploaded = {existing!r};

  function baseUrl() {{
    const cfgEl = document.getElementById('jupyter-config-data');
    if (cfgEl) {{
      try {{
        const b = JSON.parse(cfgEl.textContent).baseUrl;
        if (b) return b.endsWith('/') ? b : b + '/';
      }} catch (e) {{}}
    }}
    const m = location.pathname.match(/^(.*?)(?:\\/lab|\\/notebooks|\\/tree)\\//);
    return m ? m[1] + '/' : '/';
  }}
  function xsrfToken() {{
    const m = document.cookie.match(/(?:^|; )_xsrf=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : '';
  }}
  function readAsBase64(file) {{
    return new Promise((resolve, reject) => {{
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(',')[1]);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    }});
  }}
  function render() {{
    status.innerHTML = uploaded.length
      ? '<small>' + uploaded.length + ' ready: ' + uploaded.join(', ') + '</small>'
      : '<small>Nothing uploaded yet.</small>';
  }}

  input.addEventListener('change', async () => {{
    const files = Array.from(input.files);
    status.innerHTML = '<small>Uploading\\u2026</small>';
    for (const file of files) {{
      const content = await readAsBase64(file);
      const path = relPath.split('/').map(encodeURIComponent).join('/')
                   + '/' + encodeURIComponent(file.name);
      try {{
        const resp = await fetch(baseUrl() + 'api/contents/' + path, {{
          method: 'PUT',
          headers: {{'Content-Type': 'application/json',
                     'X-XSRFToken': xsrfToken()}},
          body: JSON.stringify({{type: 'file', format: 'base64', content: content}}),
        }});
        if (resp.ok) {{
          uploaded.push(file.name);
        }} else {{
          console.error('upload failed:', file.name, resp.status, await resp.text());
        }}
      }} catch (e) {{
        console.error('upload error:', file.name, e);
      }}
    }}
    input.value = '';
    render();
  }});
}})();
</script>
"""


# Small HTML line listing how many photos are currently in an upload folder;
# embedded inside the upload card's initial status div.
def _upload_status(folder):
    files = _uploaded(folder)
    if not files:
        return "<small>Nothing uploaded yet.</small>"
    return f"<small>{len(files)} ready: {', '.join(f.name for f in files)}</small>"


# Clears both upload folders once per fresh kernel. The module-level flag
# prevents a re-run from deleting photos the student uploaded in this session.
def _reset_uploads_once():
    """Start each fresh kernel with empty upload folders.

    The flag keeps a same-kernel re-run of the first cell from deleting photos
    the student just uploaded. Restarting the kernel reloads this module,
    resets the flag, and clears the previous session's files.
    """
    global _UPLOADS_RESET
    if _UPLOADS_RESET:
        return
    for folder in (TEACH_DIR, TEST_DIR):
        path = Path(folder)
        if path.is_dir():
            for uploaded in path.iterdir():
                if uploaded.is_file() or uploaded.is_symlink():
                    uploaded.unlink()
    _UPLOADS_RESET = True


# Lesson 5 calls this inside Jupyter to show the appropriate upload card.
# kind selects the teach or test folder; HTML(box) is displayed by IPython.
def photo_uploader(kind):
    """Show the upload button for teaching photos or the held-out test photo."""
    from IPython.display import display, HTML

    _reset_uploads_once()
    if kind == "teach":
        box = _upload_box(
            TEACH_DIR, "Teach with these",
            "Two or more photos of one object, from different angles or "
            "in different places.", "upload-teach")
    elif kind == "test":
        box = _upload_box(
            TEST_DIR, "Test with this one",
            "One more photo of the same object. Keep it out of the teaching "
            "photos.", "upload-test")
    else:
        raise ValueError('kind must be "teach" or "test"')
    display(HTML(box))


# Lesson 5 calls this to obtain photo paths when not using Jupyter uploads.
# kind="teach" returns a list[str] of 2+ paths; kind="test" returns one path
# string. Empty upload folders fall back to the three bundled rubber duck
# photos; invalid counts raise ValueError so the lesson fails clearly.
def object_photos(kind):
    """Read teaching photos or the held-out photo, with a bundled fallback."""
    _reset_uploads_once()
    teach = [str(f) for f in _uploaded(TEACH_DIR)]
    test = [str(f) for f in _uploaded(TEST_DIR)]
    if kind == "teach":
        if not teach:
            print("Bundled example: 2 rubber duck photos")
            return [EXAMPLE_OBJECT + f"{i}.jpg" for i in (1, 2)]
        if len(teach) < 2:
            raise ValueError(
                f"Found {len(teach)} teaching photo(s). Upload two or more, "
                "or leave this empty for the bundled example."
            )
        print(f"{len(teach)} photos to teach with")
        return teach
    if kind == "test":
        if not test:
            print("Bundled example: 1 held-out rubber duck photo")
            return EXAMPLE_OBJECT + "3.jpg"
        if len(test) != 1:
            raise ValueError(
                f"Found {len(test)} test photos. Upload exactly one, or leave "
                "this empty for the bundled example."
            )
        print("1 photo held back to test")
        return test[0]
    raise ValueError('kind must be "teach" or "test"')


# Returns the HTML view of the three bundled duck photos (two for teaching,
# one held out); Lesson 5 displays it before the upload cells so the student
# sees the two-teach-one-test shape first.
def show_example_object():
    """Show the bundled rubber duck: two photos to teach with, one held out.

    This runs before the uploaders so the shape of the job is on screen
    first: a few views of one object, plus one more photo of it kept aside
    to test with. Upload your own object or run straight through with the
    duck; `object_photos` falls back to these files either way.
    """
    return show_images(
        [EXAMPLE_OBJECT + f"{i}.jpg" for i in (1, 2, 3)],
        captions=["teach with this", "teach with this",
                  "held out, to test with"],
        title='Bundled example: "rubber duck"',
    )


# Shard setup, the offline guard, and benchmark filler -----------------
# How much of a write to show back. Small: the recording frame is tall,
# not endless, and the point is what landed, not all of it.
PREVIEW_ROWS = 4
PREVIEW_PHOTOS = 6


# Lessons call this to get a list[dict] of memory records from a JSON file.
# With source_type set it keeps only matching records, e.g. "text" for L3.
def load_memories(path, source_type=None):
    """Read a memories JSON file, optionally keeping one source type."""
    memories = json.load(open(path))
    if source_type:
        memories = [m for m in memories if m["source_type"] == source_type]
    return memories


# Display names used in new_shard's "Memory bank ready" line.
MODEL_NAME = {"text": "Nomic", "image": "CLIP"}


# Lessons call new_shard to get a fresh Qdrant Edge shard handle. Only the
# size arguments that are non-None create a named space ("text"/"image"), all
# with cosine distance. fresh_start wipes any old directory first; the lesson
# receives a live EdgeShard whose vectors must be dicts keyed by those names.
def new_shard(directory, text=None, image=None):
    """Create an empty shard on a clean directory, one named vector space
    per width given: `new_shard("./day_shard", text=768, image=512)`.

    Lesson 3 writes this out in full, an `EdgeConfig` holding one
    `EdgeVectorParams` per named vector and then `EdgeShard.create`. After
    that first time the repeat lives here. The widths stay arguments, so a
    lesson still says on screen which spaces it has and how wide they are.
    """
    sizes = {name: size for name, size in
             (("text", text), ("image", image)) if size}
    config = EdgeConfig(vectors={
        name: EdgeVectorParams(size=size, distance=Distance.Cosine)
        for name, size in sizes.items()
    })
    shard = EdgeShard.create(fresh_start(directory), config)
    print("Memory bank ready:", ", ".join(
        f"{name} {size}-d ({MODEL_NAME[name]})"
        for name, size in sizes.items()))
    return shard


# Lessons call store_notes after new_shard. Nomic embeds each note's "note"
# (or a voice record's "transcript"), then Point(id, vector={"text": v},
# payload=record) is upserted into the shard's text space. Returns nothing;
# prints or shows a short preview of what was written.
def store_notes(shard, notes, preview=True):
    """Embed text and voice notes with Nomic and store one point per note.

    The write this wraps is taught in Lesson 3: embed the note, build a
    Point with the note as payload, upsert. A voice note embeds its
    transcript.
    """
    vectors = embed_text([m.get("note") or m["transcript"] for m in notes])
    shard.update(UpdateOperation.upsert_points([
        Point(id=m["id"], vector={"text": v}, payload=m)
        for m, v in zip(notes, vectors)
    ]))
    if preview:
        show(memories_table(notes[:PREVIEW_ROWS],
                            f"Stored {len(notes)} notes"))
    else:
        print(f"Stored {len(notes)} notes")


# L3 calls store_photos on a folder of .jpg scene photos. CLIP embeds each
# file into the "image" space with generated ids start_id+i. optimize() builds
# the index after the batch, and the helper shows the first few photos.
def store_photos(shard, folder, start_id=1000, preview=True):
    """Embed a folder of photos with CLIP and store them in the image vector."""
    photos = sorted(Path(folder).glob("*.jpg"))
    vectors = embed_image([str(p) for p in photos])
    shard.update(UpdateOperation.upsert_points([
        Point(id=start_id + i, vector={"image": v},
              payload={"file": p.name, "source_type": "photo"})
        for i, (p, v) in enumerate(zip(photos, vectors))
    ]))
    shard.optimize()
    if preview:
        show(show_images([str(p) for p in photos[:PREVIEW_PHOTOS]],
                         captions=[p.name for p in photos[:PREVIEW_PHOTOS]],
                         per_row=6,
                         title=f"Stored {len(photos)} photos · "
                               f"{shard.info().points_count} memories"))
    else:
        print(f"Stored {len(photos)} photos · "
              f"{shard.info().points_count} memories")


# L4 calls store_photo_memories for the day's photo records: each record's
# "file" is loaded from `folder` and embedded with CLIP; id and payload are
# kept from the record so later searches can return the day's metadata.
def store_photo_memories(shard, photos, folder, preview=True):
    """Embed photo memories with CLIP and store one point per photo."""
    vectors = embed_image([f"{folder}/{m['file']}" for m in photos])
    shard.update(UpdateOperation.upsert_points([
        Point(id=m["id"], vector={"image": v}, payload=m)
        for m, v in zip(photos, vectors)
    ]))
    shard.optimize()
    if preview:
        show(day_photos(photos[:PREVIEW_PHOTOS], folder,
                        f"Stored {len(photos)} photos · "
                        f"{shard.info().points_count} memories"))
    else:
        print(f"Stored {len(photos)} photos · "
              f"{shard.info().points_count} memories")


# L5 calls store_day to load the assistant's seed day into a fresh shard: it
# simply runs the two writes above in order (notes/transcripts then photos)
# without the verbose previews.
def store_day(shard, notes, photos, folder="./ro_shared_data/images"):
    """Load a day's notes and photos into one shard, notes then photos.

    Both writes are taught in Lessons 3 and 4; this is the repeat, so the
    lesson that builds the assistant only shows the memory it adds itself.
    """
    store_notes(shard, notes, preview=False)
    store_photo_memories(shard, photos, folder, preview=False)


# L5 calls save_shard to persist writes. optimize() compacts/builds indexes;
# flush() writes the shard's files to disk so data survives process exit.
def save_shard(shard):
    """Compact the shard and write it to disk.

    `optimize` builds the index over what was just written, `flush` puts it
    on disk, so a taught memory survives the device losing power.
    """
    shard.optimize()
    shard.flush()


# Returns a two-row receipt HTML view summarizing the taught subject and the
# shard's current point count; L5 displays it with `display(memory_receipt(...))`.
def memory_receipt(shard, subject):
    """Confirm what the assistant now holds: the new memory, and the total."""
    return receipt_table([
        ("taught", f"{subject}: photo + note"),
        ("total", f"{shard.info().points_count} memories"),
    ], title="Assistant memory ready")


# Lessons call text_search expecting a list of scored point records with
# payloads. Query.Nearest embeds the question with Nomic and searches only the
# `using="text"` space; `filter` is an optional Filter applied in the query.
def text_search(shard, query, query_filter=None, limit=4):
    """Embed a query with Nomic and return the nearest text memories.

    Lesson 3 teaches both halves in the open: the raw nearest query, then
    `query_filter` narrowing it.
    """
    return shard.query(QueryRequest(
        query=Query.Nearest(embed_query(query), using="text"),
        filter=query_filter,
        limit=limit,
        with_payload=True,
    ))


# Like text_search but uses CLIP's text encoder and the `using="image"` space,
# so a plain description finds photos. Returns scored point records.
def photo_search(shard, description, limit=1):
    """Embed a description with CLIP and return the nearest photos.

    The raw cross-modal call is taught in Lesson 3.
    """
    return shard.query(QueryRequest(
        query=Query.Nearest(embed_query_clip(description), using="image"),
        limit=limit,
        with_payload=True,
    ))


# L5/script 04 call freshness_ranking to build a Qdrant Formula. The Decay
# expression scores each point's `timestamp` column against target=latest_time
# (score 1 there, 0.5 half_life seconds earlier). Sum adds `$score` (the original
# similarity) plus weight * freshness; defaults sets timestamp for points that
# lack one. Returns the Formula object to use as a query's `query=`.
def freshness_ranking(latest_time, half_life, weight):
    """Build a ranking formula: similarity plus a bonus for recent memories.

    `Expression.Decay` turns a memory's `timestamp` into a freshness score
    between 0 and 1: 1 at `latest_time`, half of that `half_life` seconds
    earlier, fading from there. `weight` is the most that freshness can add
    to the similarity score, so meaning still leads and recency breaks ties.
    Memories with no timestamp are treated as current rather than dropped.
    """
    freshness = Expression.Decay(
        DecayKind.Exp,
        Expression.Variable("timestamp"),
        target=Expression.Constant(latest_time),
        midpoint=0.5,
        scale=half_life,
    )
    return Formula(
        Expression.Sum([
            Expression.Variable("$score"),
            Expression.Mult([Expression.Constant(weight), freshness]),
        ]),
        defaults={"timestamp": latest_time},
    )


# L5/script 04 call recent_text_search to get meaning + freshness ranking in
# one request: the inner Prefetch retrieves the 20 nearest text hits, then the
# outer `query=ranking` Formula rescores those candidates and returns `limit`.
def recent_text_search(shard, question, ranking, limit=3):
    """Search text memories by meaning, then re-rank with `ranking`.

    Two steps in one request: the prefetch pulls a wider set of candidates
    by meaning, and the formula from `freshness_ranking` rescores just those
    and keeps the top `limit`.
    """
    return shard.query(QueryRequest(
        limit=limit,
        prefetches=[Prefetch(
            limit=20,
            query=Query.Nearest(embed_query(question), using="text"),
        )],
        query=ranking,
        with_payload=True,
    ))


# Scripts 04/helper users call recall to get a dict of three sections, each a
# list of scored points split by payload["source_type"]. It performs two
# separate searches (text with Nomic, photos with CLIP) and never blends their
# scores; the extra retrieval limits keep one modality from crowding the other.
def recall(shard, question):
    """One question, two lanes: text memories by Nomic, photos by CLIP.

    Lesson 4 builds this in the open; later lessons import it. Extra text
    hits are fetched so one lane cannot crowd out the other.
    """
    text_hits = text_search(shard, question, limit=10)
    photo_hits = photo_search(shard, question, limit=3)
    return {
        "Photos": [h for h in photo_hits
                   if h.payload.get("source_type") == "photo"][:1],
        "Voice Notes": [h for h in text_hits
                        if h.payload.get("source_type") == "voice"][:3],
        "Text Notes": [h for h in text_hits
                       if h.payload.get("source_type") == "text"][:3],
    }


# L5 calls recognize to get the single nearest image point for a query photo.
# It embeds the photo with CLIP and queries `using="image"`; `[0]` unwraps the
# one-hit list, so the caller always gets a point with .score and .payload.
def recognize(shard, photo):
    """Return the closest stored photo.

    Nearest search always returns a match. The notebook applies the decision
    threshold separately.
    """
    top_match = shard.query(QueryRequest(
        query=Query.Nearest(embed_image([photo])[0], using="image"),
        limit=1,
        with_payload=True,
    ))[0]
    return top_match


# L5 calls seed_objects before teaching anything new. The three known objects
# are embedded with CLIP and upserted as image points at ids 0, 1, 2 with
# `label` and `file` payloads, then optimize+flush persists them. The helper
# also shows the seeded photos as a view.
def seed_objects(shard, folder="./ro_shared_data/bank"):
    """Store three known objects and show them, one photo each at ids 0-2.

    Writes exactly what Lesson 5's `teach` writes: the photo's CLIP vector
    with the label as payload, flushed to disk so a taught memory survives
    a power cut.
    """
    seeds = {"a bicycle": "bicycle.jpg",
             "chess pieces": "chess_set.jpg",
             "a camera": "camera.jpg"}
    paths = [f"{folder}/{f}" for f in seeds.values()]
    vectors = embed_image(paths)
    shard.update(UpdateOperation.upsert_points([
        Point(id=i, vector={"image": v},
              payload={"label": label, "file": p})
        for i, (label, p, v) in enumerate(zip(seeds, paths, vectors))
    ]))
    shard.optimize()
    shard.flush()
    show(show_images(paths, captions=list(seeds)))


# L5 calls load_day_and_history to get a 3-tuple: all of today's memories
# (including photos), the text+voice notes from today plus recent_days.json
# (which supplies older timestamps for the freshness demo), and today's photos.
def load_day_and_history(folder="./ro_shared_data"):
    """The assistant's full memory: today's captures plus the earlier days.

    Returns today's memories, text and voice notes from all days, and today's
    photos.
    """
    day = load_memories(f"{folder}/memories.json")
    history = load_memories(f"{folder}/recent_days.json")
    notes = [m for m in day + history
             if m["source_type"] in ("text", "voice")]
    photos = [m for m in day if m["source_type"] == "photo"]
    return day, notes, photos


# Optional Qdrant Cloud appendix helpers. Lessons call cloud_client only when
# QDRANT_URL/QDRANT_API_KEY are set; it returns None when either is empty or
# the collection already exists, so no cloud code runs by default.
def cloud_client(collection, text=768, image=512):
    """Connect to the cluster in QDRANT_URL / QDRANT_API_KEY, collection ready.

    Pasting credentials is how a student opts in, so there is no second
    switch to forget: returns a ready qdrant_client.QdrantClient with the
    collection created, or None when either variable is empty. A collection
    that already exists is left alone and None comes back, because the
    course never deletes one. None means every memory stays on the device,
    and the calling cell says so.

    The server's vectors_config is the twin of the `EdgeConfig` Lesson 3
    writes out, so it lives here rather than repeating on screen.
    """
    import os
    if not (os.getenv("QDRANT_URL") and os.getenv("QDRANT_API_KEY")):
        return None
    from qdrant_client import QdrantClient, models
    client = QdrantClient(url=os.environ["QDRANT_URL"],
                          api_key=os.environ["QDRANT_API_KEY"])
    if client.collection_exists(collection):
        print(f"{collection} already exists on the cluster.",
              "Delete it there first, or rename the collection here.")
        return None
    client.create_collection(collection, vectors_config={
        "text": models.VectorParams(size=text,
                                    distance=models.Distance.COSINE),
        "image": models.VectorParams(size=image,
                                     distance=models.Distance.COSINE),
    })
    return client


# Converts every point in a local Edge shard into server-side PointStruct
# objects (same id, vector dict, payload) ready for client.upsert.
def cloud_points(shard, limit=1000):
    """Every point in a shard, in the shape a Qdrant server takes.

    Same ids, same vectors, same payloads: the format does not change on
    the way up. Reading them back is the `ScrollRequest` the appendix
    shows in the open one cell earlier.
    """
    from qdrant_client import models
    records, _ = shard.scroll(ScrollRequest(limit=limit, with_payload=True,
                                            with_vector=True))
    return [models.PointStruct(id=r.id, vector=r.vector, payload=r.payload)
            for r in records]


# Writes one extra text note directly on the cloud collection using the local
# Nomic model, simulating a write coming from another device.
def push_note(client, collection, point_id, note):
    """Store one text note straight onto the cluster, as another device would.

    Used where the write belongs to some other device in the fleet. A write
    the student makes themselves stays in the notebook.
    """
    from qdrant_client import models
    client.upsert(collection, points=[models.PointStruct(
        id=point_id,
        vector={"text": embed_text([note])[0]},
        payload={"source_type": "text", "note": note},
    )])


# Downloads the collection's shard snapshot to `dest`; with a manifest sent by
# EdgeShard.snapshot_manifest it requests a partial snapshot over POST instead.
def fetch_snapshot(collection, dest, manifest=None):
    """Download a shard snapshot from the cluster in QDRANT_URL to a file.

    With a manifest (from `EdgeShard.snapshot_manifest`), asks the server
    for a partial snapshot holding only what this shard is missing.
    """
    import os
    import urllib.request
    base_url = os.environ["QDRANT_URL"]
    headers = {"api-key": os.getenv("QDRANT_API_KEY") or ""}
    if manifest is None:
        url = f"{base_url}/collections/{collection}/shards/0/snapshot"
        req = urllib.request.Request(url, headers=headers)
    else:
        url = (f"{base_url}/collections/{collection}"
               "/shards/0/snapshot/partial/create")
        headers["Content-Type"] = "application/json"
        req = urllib.request.Request(
            url, data=json.dumps(manifest).encode(),
            headers=headers, method="POST")
    with urllib.request.urlopen(req) as response, open(dest, "wb") as f:
        f.write(response.read())
    return dest


# Formats a downloaded snapshot's byte size as KB or MB for display.
def file_size(path):
    """A downloaded snapshot's size, in whichever unit reads better."""
    import os
    kb = os.path.getsize(path) / 1024
    return f"{kb / 1024:.1f} MB" if kb >= 1024 else f"{kb:.0f} KB"


# Lessons call fresh_start (directly in L3 or through new_shard) to get a clean
# directory path. Before deleting, it scans the notebook namespace for live
# EdgeShard objects and closes them, preventing a destructor panic when files
# are removed; it then GCs, removes the tree, recreates it, and returns the
# original directory string.
def fresh_start(directory):
    """Delete any previous run's shard directory and recreate it empty.

    A shard the notebook still has bound holds its files open, and Edge flushes
    when that object is dropped. Deleting the files first makes the flush fail
    inside a destructor, which surfaces as a Rust panic rather than a Python
    error. So close any shard the notebook still holds before removing
    anything: that makes re-running a setup cell in a live kernel safe,
    instead of only working on a clean top-to-bottom run.

    The notebook's own namespace is `__main__`, whatever the call depth, so
    this works whether a lesson calls it directly or `new_shard` does.

    Only a directory that already holds a shard can have one open on it, so
    the sweep is skipped for a directory that does not exist yet. Without
    that guard, opening a second shard closes the first, which is exactly
    what a lesson holding two shards at once needs not to happen.
    """
    import sys
    if any(Path(directory).glob("*")):
        notebook = vars(sys.modules.get("__main__", None)) or {}
        for value in list(notebook.values()):
            if isinstance(value, EdgeShard):
                try:
                    value.close()
                except Exception:
                    pass
    gc.collect()
    shutil.rmtree(directory, ignore_errors=True)
    Path(directory).mkdir(parents=True, exist_ok=True)
    return directory


# The views the lessons print ------------------------------------------
# Shared palette and modality labels for the HTML tables, cards, and plots.
QDRANT_RED = "#DC244C"
INK = "#28324D"
MUTED = "#6B7280"
LINE = "#E5E7EB"
FONT = "font-family:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif"
FIG_W = 8.0        # recording frame is 8 wide by 9 high

MODALITY_COLOR = {"photo": QDRANT_RED, "voice": "#8547FF", "text": INK}
MODALITY_EMOJI = {"photo": "📷", "voice": "🎙️", "text": "📝"}


# Helper functions call show(view) to display a view mid-cell. Lessons replace
# helper.show with their local terminal `display` in script versions; in
# Jupyter this delegates to IPython's display.
def show(view):
    """Put a view on screen from inside a helper, mid-cell."""
    from IPython.display import display
    display(view)


# Wraps an HTML string as an IPython HTML display object (the return value
# every view builder below hands to `display`).
def _html(markup):
    from IPython.display import HTML
    return HTML(markup)


# Escapes a value for safe insertion into HTML text or attributes.
def _esc(value):
    import html
    return html.escape(str(value))


# Builds the score <td> with a red bar scaled against `peak`. peak=None is
# used for cross-modality tables where bars would compare unrelated scales.
def _score_cell(score, peak):
    """A score with a proportional bar behind it, still selectable as text.

    Pass `peak=None` where the column mixes score scales: a bar would invite
    a comparison between a CLIP score and a Nomic one, which means nothing.
    """
    pct = max(0.0, min(1.0, score / peak)) * 100 if peak else 0
    return (f'<td style="text-align:right;font-variant-numeric:tabular-nums;'
            f'font-weight:700;color:{QDRANT_RED};'
            f'background:linear-gradient(to left,rgba(220,36,76,.14) {pct:.0f}%,'
            f'transparent {pct:.0f}%)">{score:.3f}</td>')


# Assembles an HTML table from headers, prebuilt <td> row strings, and optional
# title/caption/widths; used by all table builders below.
def _table(headers, rows, title=None, caption=None, widths=None, above=""):
    """Render a table as HTML. `rows` holds ready-made <td> strings.

    `widths` is one CSS width per column. Without it the browser sizes every
    column by its content, which lets a three-character Price column sit on
    top of Category and squeezes the memory itself into what is left. The
    memory is what the reader came to read, so it gets most of the width.
    """
    cols = ("<colgroup>"
            + "".join(f'<col style="width:{w}">' for w in widths)
            + "</colgroup>") if widths else ""
    layout = "table-layout:fixed;" if widths else ""
    head = "".join(
        f'<th style="text-align:left;padding:6px 10px;font-size:12px;'
        f'letter-spacing:.04em;text-transform:uppercase;color:{MUTED};'
        f'border-bottom:2px solid {QDRANT_RED}">{_esc(h)}</th>'
        for h in headers)
    body = "".join(
        f'<tr style="background:{"#FFFFFF" if i % 2 else "#FAFAFB"}">{r}</tr>'
        for i, r in enumerate(rows))
    parts = [f'<div style="{FONT};max-width:760px">']
    if title:
        parts.append(f'<div style="font-weight:800;font-size:15px;color:{INK};'
                     f'margin-bottom:6px">{_esc(title)}</div>')
    parts.append(above)
    parts.append(f'<table style="border-collapse:collapse;width:100%;'
                 f'{layout}font-size:13.5px;color:{INK}">{cols}'
                 f'<thead><tr>{head}</tr></thead>'
                 f'<tbody>{body}</tbody></table>')
    if caption:
        parts.append(f'<div style="font-size:12px;color:{MUTED};'
                     f'margin-top:6px">{_esc(caption)}</div>')
    parts.append("</div>")
    return "".join(parts)


# Builds one escaped <td> with shared cell styling; table builders below
# concatenate these strings into rows.
def _cell(value, align="left", color=INK, weight=400, size=13.5,
          nowrap=False):
    return (f'<td style="padding:6px 10px;text-align:{align};color:{color};'
            f'font-weight:{weight};font-size:{size}px;'
            f'{"white-space:nowrap;" if nowrap else ""}'
            f'border-bottom:1px solid {LINE}">{_esc(value)}</td>')


# Picks the display text for a memory payload: note (text), transcript
# (voice), or file (photo), falling back to an empty string.
def _memory_text(payload):
    """The words of a memory: its note, its transcript, or its filename."""
    return payload.get("note") or payload.get("transcript") or payload.get("file", "")


# Formats the optional price payload as dollars without cents, or "-".
def _price(payload):
    return f"${payload['price']:.0f}" if payload.get("price") is not None else "-"


# Lessons use this to decide whether a Price column is meaningful for a set
# of memories; True if at least one payload has a non-None price.
def _has_price(payloads):
    """Whether the price column is worth a column at all."""
    return any(p.get("price") is not None for p in payloads)


# Renders one search hit as a row of <td> strings: score (with bar against
# peak), category, optional price, optional date, and the memory's words.
def _result_row(hit, peak, price=True, when=False):
    """One table row for a search hit: score, category, price, the memory."""
    p = hit.payload
    return (_score_cell(hit.score, peak)
            + _cell(p.get("category", "-"), color=MUTED)
            + (_cell(_price(p), align="right", color=MUTED) if price else "")
            + (_cell(_hhmm(p["timestamp"], "%b %d") if p.get("timestamp")
                     else "-", color=MUTED, nowrap=True) if when else "")
            + _cell(_memory_text(p)))


# Lessons call results_table(hits, ...) with the list returned by shard.query
# and receive an IPython HTML view. Each hit's .score/.payload become a row;
# an empty hit list still returns a view saying nothing is stored yet.
def results_table(hits, title=None, caption=None, query=None,
                  when=False, price=None):
    """Show search hits as a table: score, category, price, and the memory.

    `query` puts the question above the answers, where a reader looks for it.
    An empty result renders as the same view with nothing in it, so asking
    before and after storing reads as one picture with a row count.
    `when` adds the memory's date, for the lessons that rank by it.
    `price` defaults to showing the column when a memory carries one.
    """
    asked = _query_block(query) if query else ""
    if not hits:
        return _html(
            f'<div style="{FONT};max-width:760px">'
            f'<div style="font-weight:800;font-size:15px;color:{INK};'
            f'margin-bottom:6px">{_esc(title or "No memories found")}</div>'
            + asked
            + f'<div style="border:1px dashed {LINE};border-radius:8px;'
            f'padding:18px;text-align:center;color:{MUTED};font-size:13.5px">'
            f'Nothing stored yet.</div>'
            + (f'<div style="font-size:12px;color:{MUTED};margin-top:6px">'
               f'{_esc(caption)}</div>' if caption else '') + '</div>')
    peak = max((h.score for h in hits), default=1.0)
    if price is None:
        price = _has_price([h.payload for h in hits])
    rows = [_result_row(h, peak, price=price, when=when) for h in hits]
    headers = (["Score", "Category"] + (["Price"] if price else [])
               + (["When"] if when else []) + ["Memory"])
    widths = {(True, True): ("10%", "12%", "9%", "10%", "59%"),
              (True, False): ("10%", "13%", "9%", "68%"),
              (False, True): ("10%", "13%", "11%", "66%"),
              (False, False): ("10%", "14%", "76%")}[(price, when)]
    return _html(_table(headers, rows, title, caption, widths, above=asked))


# Like results_table but for raw stored memory dicts (no score); used to
# preview what was loaded or just written.
def memories_table(memories, title=None):
    """Show stored memories, which carry no score: category, price, words."""
    price = _has_price(memories)
    rows = [_cell(m.get("category", "-"), color=MUTED)
            + (_cell(_price(m), align="right", color=MUTED) if price else "")
            + _cell(_memory_text(m)) for m in memories]
    headers = ["Category"] + (["Price"] if price else []) + ["Memory"]
    widths = ("14%", "9%", "77%") if price else ("15%", "85%")
    return _html(_table(headers, rows, title, widths=widths))


# Turns (label, value) pairs into a two-column HTML table; memory_receipt
# uses it for the assistant's summary card.
def receipt_table(rows, title="Restart receipt"):
    """Render a list of (label, value) pairs as a two-column table."""
    cells = [_cell(label, color=MUTED)
             + _cell(value, weight=700) for label, value in rows]
    return _html(_table(["", ""], cells, title))


# Builds an inline base64 JPEG data URI for an image file, resized to at most
# `size` pixels; lets view HTML embed a thumbnail without a separate file URL.
def _thumb_data_uri(path, size=120):
    """Return a base64 data URI for a small thumbnail of an image file."""
    import base64
    import io
    from PIL import Image
    img = Image.open(path).convert("RGB")
    img.thumbnail((size, size))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


# L3 displays the closest photo returned by a CLIP description search. The
# first hit is rendered large with its filename and score; no other hits are
# shown because the search always returns something.
def show_photo_results(hits, image_dir, query):
    """Show the photo a description retrieved, large, with its score.

    Only the closest match is shown: the search always returns something, and
    a big single answer says that more clearly than a row of runners-up.
    """
    hero = hits[0]
    uri = _thumb_data_uri(Path(image_dir) / hero.payload["file"], size=420)
    return _html(
        f'<div style="{FONT};max-width:460px">'
        f'<div style="font-size:12px;color:{MUTED};text-transform:uppercase;'
        f'letter-spacing:.04em">closest photo</div>'
        f'<div style="font-size:17px;font-weight:700;color:{INK};'
        f'margin:2px 0 8px">"{_esc(query)}"</div>'
        f'<img src="{uri}" style="width:100%;border-radius:10px;display:block">'
        f'<div style="margin-top:8px;font-size:13.5px;color:{INK}">'
        f'{_esc(hero.payload["file"])} · similarity '
        f'<span style="color:{QDRANT_RED};font-weight:700">'
        f'{hero.score:.3f}</span></div></div>')


# Renders the question string as a highlighted block shown above a results
# table; results_table calls it when passed `query=`.
def _query_block(text):
    """The question, shown above its answers rather than captioned under them."""
    return (f'<div style="font-size:13.5px;color:{INK};background:#FAFAFB;'
            f'border-left:3px solid {QDRANT_RED};padding:8px 10px;'
            f'margin-bottom:10px">{_esc(text)}</div>')


# Pure-Python cosine similarity for the calibration script; matches the score
# semantics of the shard's cosine spaces for two equal-length vector lists.
def _cosine(a, b):
    """Cosine similarity between two embeddings, the score a search returns."""
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a))
                  * math.sqrt(sum(y * y for y in b)))


# Formats a payload value for point_card; timestamps stay epoch ints but get
# a readable UTC date/time beside them.
def _payload_value(key, value):
    """A payload value as stored, glossed where the raw number is unreadable.

    A timestamp is an epoch integer on disk and stays one here, with the time
    it stands for beside it: the point of the card is what was really stored.
    """
    if key == "timestamp" and isinstance(value, (int, float)):
        return f"{value}  ({_hhmm(value, '%b %d, %H:%M')})"
    return value


# L3 calls this with one note and its 768-d vector to show that one string
# became one vector made of many coordinates; displays the first 8 values and
# the total dimension count.
def vector_preview(text, vector, shown=8):
    """One memory beside the start of the vector it became.

    The caption names the vector and counts its dimensions, because those are two
    different things and the lesson leans on the difference: one note becomes
    one vector, and that vector is a list of coordinates.
    """
    numbers = ", ".join(f"{x:+.3f}" for x in vector[:shown])
    return _html(
        f'<div style="{FONT};max-width:760px">'
        f'<div style="font-size:13.5px;color:{INK};margin-bottom:6px">'
        f'"{_esc(text)}"</div>'
        f'<div style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;'
        f'font-size:12.5px;color:{QDRANT_RED};background:#FAFAFB;'
        f'border:1px solid {LINE};border-radius:8px;padding:10px">'
        f'[{numbers}, ...]</div>'
        f'<div style="font-size:12px;color:{MUTED};margin-top:6px">'
        f'{len(vector)} dimensions'
        f'</div></div>')


# L3 passes the Point it just upserted to show id, named vector preview, and
# every payload field. Works on Point or retrieved record because both expose
# `.id`, `.vector[vector_name]`, and `.payload`.
def point_card(record, vector_name="text", shown=6):
    """One point in full: its id, its vector, and its payload.

    Takes anything carrying `.id`, `.vector`, and `.payload`, so it renders a
    `Point` the lesson just built as readily as a record read back off disk.
    """
    vector = record.vector[vector_name]
    # shown=0 where the cell above already printed the vector in full:
    # the card is then about the point's shape, not its values twice.
    values = ", ".join(f"{x:+.3f}" for x in vector[:shown])
    rows = [_cell(k, color=MUTED, nowrap=True) + _cell(_payload_value(k, v))
            for k, v in record.payload.items()]
    return _html(
        f'<div style="{FONT};max-width:760px">'
        f'<div style="font-weight:800;font-size:15px;color:{INK}">'
        f'Point {_esc(record.id)}</div>'
        f'<div style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;'
        f'font-size:12.5px;color:{QDRANT_RED};background:#FAFAFB;'
        f'border:1px solid {LINE};border-radius:8px;padding:10px;'
        f'margin:8px 0">{_esc(vector_name)}: '
        f'{f"[{values}, ...] " if shown else ""}'
        f'<span style="color:{MUTED}">{len(vector)} dimensions</span></div>'
        + _table(["Field", "Value"], rows,
                  widths=("20%", "80%")) + '</div>')


# Format an epoch timestamp as UTC text; day views and tables use it to make
# stored integer timestamps readable.
def _hhmm(ts, fmt="%H:%M"):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ts, timezone.utc).strftime(fmt)


# L4 calls day_summary right after load_memories to print one line with total
# captures and a count per source_type (text, photo, voice).
def day_summary(memories):
    """One line: how many captures the day holds, by source type."""
    counts = Counter(m["source_type"] for m in memories)
    print(len(memories), "captures:",
          ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))


# L4 calls day_photos to render the day's photo memories in timestamp order as
# a wrapping strip of thumbnails with time/location captions. Returns HTML.
def day_photos(memories, image_dir, title=None):
    """A wrapping strip of the day's photos, each stamped with its time."""
    photos = sorted((m for m in memories if m.get("file")),
                    key=lambda m: m["timestamp"])
    cards = "".join(
        f'<figure style="margin:0;width:104px">'
        f'<img src="{_thumb_data_uri(Path(image_dir) / m["file"], 200)}" '
        f'style="width:104px;height:104px;object-fit:cover;'
        f'border-radius:8px;display:block">'
        f'<figcaption style="font-size:11px;color:{MUTED};margin-top:3px">'
        f'{_hhmm(m["timestamp"])} · {_esc(m.get("store") or m.get("location", ""))}'
        f'</figcaption></figure>' for m in photos)
    return _html(
        f'<div style="{FONT};max-width:760px">'
        f'<div style="font-weight:800;font-size:15px;color:{INK};'
        f'margin-bottom:8px">📷 {_esc(title) if title else f"{len(photos)} photos, in time order"}</div>'
        f'<div style="display:flex;flex-wrap:wrap;gap:10px">{cards}</div></div>')


# L4 calls day_notes to render voice and text memories (anything without a
# photo `file`) as a time/kind/note table. `limit` caps rows for the frame but
# the title still reports the total; returns HTML.
def day_notes(memories, limit=10):
    """The day's voice and text notes as a table: time, kind, and words.

    Shows the earliest `limit` notes, because a whole day of them runs off
    the bottom of the recording frame. Pass a bigger number for more, or
    `limit=None` for the lot. The title says how many there are either way.
    """
    notes = sorted((m for m in memories if not m.get("file")),
                   key=lambda m: m["timestamp"])
    total = len(notes)
    if limit is not None:
        notes = notes[:limit]
    # A couple of notes are stamped the evening before, so the date is shown
    # whenever the set spans more than one day.
    spans_days = len({_hhmm(m["timestamp"], "%j") for m in notes}) > 1
    fmt = "%b %d · %H:%M" if spans_days else "%H:%M"
    rows = []
    for m in notes:
        kind = m["source_type"]
        rows.append(_cell(_hhmm(m["timestamp"], fmt), color=MUTED,
                          nowrap=True)
                    + _cell(f'{MODALITY_EMOJI.get(kind, "")} {kind}',
                            color=MODALITY_COLOR.get(kind, INK), weight=600,
                            nowrap=True)
                    + _cell(_memory_text(m)))
    title = (f"{total} voice and text notes" if len(notes) == total
             else f"First {len(notes)} of {total} voice and text notes")
    return _html(_table(["Time", "Kind", "Note"], rows, title,
                        widths=("15%", "12%", "73%")))


# L5 displays the final Q&A pair list. Each tuple is (question, text_hit,
# photo_hit); the text and photo scores are shown in separate columns with no
# comparison bar because Nomic and CLIP score scales differ. A marker notes
# when both lanes reach the same point id.
def answers_table(answers, image_dir=None, title="Ask your assistant"):
    """Questions answered from both lanes at once: the words and the picture.

    `answers` is a list of (question, text_hit, photo_hit). The two scores sit
    in their own columns and carry no bars because they come from different
    retrieval lanes and do not compare. When both lanes land on the same
    point, the row says so: one memory, reached two ways.
    """
    rows = []
    for question, words, photo in answers:
        p = words.payload
        when = ("you taught this" if p.get("label")
                else _hhmm(p["timestamp"], "%b %d") if p.get("timestamp")
                else "-")
        same = photo is not None and photo.id == words.id
        file = photo.payload.get("file", "") if photo is not None else ""
        if file and "/" not in file and image_dir:
            file = str(Path(image_dir) / file)
        thumb = (f'<img src="{_thumb_data_uri(file, 180)}" style="width:88px;'
                 f'height:66px;object-fit:cover;border-radius:6px;display:block">'
                 if file else "")
        tag = ('<div style="font-size:11px;color:#009688;font-weight:700;'
               'white-space:nowrap">✅ same memory</div>' if same else "")
        photo_cell = (f'<td style="padding:6px 10px;border-bottom:1px solid '
                      f'{LINE}">{thumb}<div style="font-size:11px;'
                      f'color:{QDRANT_RED};font-weight:700;margin-top:3px">'
                      f'{photo.score:.3f}</div>{tag}</td>'
                      if photo is not None else _cell("-"))
        rows.append(_cell(question, weight=600)
                    + _cell(_memory_text(p))
                    + _score_cell(words.score, None)
                    + _cell(when, color=MUTED, nowrap=True)
                    + photo_cell)
    return _html(_table(["You asked", "It remembered", "Words", "When",
                         "Photo"], rows, title))


# L4 wraps recall()'s dict of section title -> scored hits in this view. Each
# section is its own column; a hit's score is checked against the matching
# modality cutoff only to dim weak cards, never to hide them. Returns HTML.
def memory_inbox(sections, image_dir, min_text_score=None,
                 min_photo_score=None):
    """One question's answers as side-by-side lanes, never one blended list.

    `sections` maps a lane title to a list of ScoredPoint, and each lane is a
    column ranked best first. Columns rather than a wrapping row because the
    lanes are the point: a reader compares down one lane and across three,
    and a wrap would put two lanes' cards on the same line. Every lane is
    drawn even when empty. Scores below their model's cutoff are dimmed.
    """
    # Build one card from a scored point: photo bytes are inlined as a
    # thumbnail, notes show their words, and the chosen modality cutoff marks
    # sub-threshold hits as "weaker" (lower opacity).
    def card(h):
        p = h.payload
        cutoff = min_photo_score if p.get("file") else min_text_score
        weak = cutoff is not None and h.score < cutoff
        ctx = " · ".join(x for x in [_hhmm(p["timestamp"]) if p.get("timestamp") else "",
                                     p.get("store"), p.get("location"),
                                     _price(p) if p.get("price") is not None else ""]
                         if x)
        if p.get("file"):
            uri = _thumb_data_uri(Path(image_dir) / p["file"], 260)
            body = (f'<img src="{uri}" style="width:100%;height:130px;'
                    f'object-fit:cover;border-radius:8px;display:block;'
                    f'margin-top:6px">')
        else:
            body = (f'<div style="font-size:13px;margin-top:6px;'
                    f'color:{INK}">{_esc(_memory_text(p))}</div>')
        tag = ('<span style="font-size:11px;color:#B0088A"> · weaker</span>'
               if weak else '')
        head = (f'<div style="font-size:11px;color:{MUTED}">{_esc(ctx)}</div>'
                if ctx else '')
        return (f'<div style="border:1px solid {LINE};border-radius:10px;'
                f'padding:9px;margin-bottom:8px;background:#fff;'
                f'{"opacity:.5" if weak else ""}">'
                f'{head}'
                f'{body}<div style="font-size:12.5px;margin-top:6px">'
                f'<span style="color:{QDRANT_RED};font-weight:700">'
                f'{h.score:.3f}</span>{tag}</div></div>')

    lanes = []
    for title, hits in sections.items():
        ranked = sorted(hits, key=lambda h: h.score, reverse=True)
        inner = ("".join(card(h) for h in ranked) if ranked else
                 f'<div style="font-size:13px;color:{MUTED};font-style:italic">'
                 f'No matches</div>')
        lanes.append(
            f'<div style="flex:1 1 0;min-width:0">'
            f'<div style="font-weight:700;font-size:13px;color:{INK};'
            f'border-bottom:2px solid {QDRANT_RED};margin-bottom:8px;'
            f'padding-bottom:3px">{_esc(title)}</div>{inner}</div>')
    return _html(
        f'<div style="{FONT};background:#F7F7F8;border-radius:12px;'
        f'padding:14px 16px;max-width:760px">'
        f'<div style="display:flex;gap:12px;align-items:flex-start">'
        f'{"".join(lanes)}</div></div>')


# L5 calls threshold_calibration to plot real score distributions and show
# where `selected` sits. It embeds every object view and scene with CLIP,
# treats each object's last view as held out, and computes: `same` (best
# cosine of a held-out view to its own taught views) and `different`
# (cosine of held-out/scene photos to views of other objects). It draws the
# gap between the highest non-match and lowest match plus the selected line.
def threshold_calibration(object_dir, scene_dir, selected, current=None):
    """Calibrate image recognition on held-out and unrelated photos.

    Each bundled object keeps its last view out of the teaching set. Positive
    scores compare that held-out view with its own taught views. Negative
    scores compare held-out and scene photos with taught views of a different
    object. `current` may be `(label, score)` for the student's held-out photo.
    """
    # Group filenames by subject prefix (e.g. rubberduck_1.jpg -> rubberduck).
    groups = {}
    for path in sorted(Path(object_dir).glob("*.jpg")):
        groups.setdefault(path.stem.rsplit("_", 1)[0], []).append(path)

    # Last view per object is the held-out query; earlier views are taught.
    taught = {label: views[:-1] for label, views in groups.items()}
    held_out = {label: views[-1] for label, views in groups.items()}
    scenes = sorted(Path(scene_dir).glob("*.jpg"))
    paths = [p for views in groups.values() for p in views] + scenes
    vectors = dict(zip(paths, embed_image([str(p) for p in paths])))

    # Collect positive scores (held-out vs own taught views) and negative
    # scores (held-out vs other subjects, and scenes vs any taught views).
    same = []
    different = []
    for label, query in held_out.items():
        same.append(max(_cosine(vectors[query], vectors[p])
                        for p in taught[label]))
        different.extend(
            _cosine(vectors[query], vectors[p])
            for other, views in taught.items() if other != label
            for p in views)
    different.extend(
        _cosine(vectors[scene], vectors[p])
        for scene in scenes for views in taught.values() for p in views)

    same_min = min(same)
    different_max = max(different)
    fig, ax = plt.subplots(figsize=(FIG_W, 3.2))

    # Hundreds of negative dots hide the boundary that matters. Show their
    # tested range and hardest example instead, then keep each positive test.
    different_min = max(0.4, min(different))
    ax.hlines(0, different_min, different_max, color="#C8CEDD",
              linewidth=12, alpha=0.65)
    ax.scatter([different_max], [0], s=70, color="#8F98B2",
               edgecolors="white", linewidths=0.8, zorder=3)
    same_y = [0.96 + 0.04 * (i % 3) for i in range(len(same))]
    ax.scatter(same, same_y, s=58, color="#009688",
               edgecolors="white", linewidths=0.8, zorder=3)
    # Shade the separation gap and mark the student's chosen threshold.
    if different_max < same_min:
        ax.axvspan(different_max, same_min, color="#009688", alpha=0.09)
    ax.axvline(selected, color=QDRANT_RED, lw=2, ls="--")
    ax.annotate(f"highest {different_max:.3f}",
                xy=(different_max, 0), xytext=(-5, 14),
                textcoords="offset points", ha="right", color=MUTED,
                fontsize=9)
    ax.annotate(f"lowest {same_min:.3f}",
                xy=(same_min, 1), xytext=(5, -18),
                textcoords="offset points", ha="left", color="#00796B",
                fontsize=9)
    if current:
        ax.scatter([current[1]], [1.25], marker="*", s=170,
                   color=QDRANT_RED, edgecolors="white", linewidths=0.8,
                   zorder=4)
        ax.annotate(f"your view {current[1]:.3f}",
                    xy=(current[1], 1.25), xytext=(7, 0),
                    textcoords="offset points", va="center",
                    color=QDRANT_RED, fontsize=9, fontweight="bold")
    ax.set_xlim(0.4, 1.0)
    ax.set_ylim(-0.35, 1.50)
    ax.set_yticks([0, 1])
    ax.set_yticklabels([f"{len(different)} non-matches",
                        f"{len(same)} held-out matches"])
    ax.set_xlabel("similarity to nearest taught view")
    ax.set_title("Where should the threshold go?", loc="left")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
    fig.tight_layout()
    plt.show()


# Measured by .build/measure_latency.py on Apple M5 Pro, CPU only,
# Python 3.14.6, 300 queries per size, median reported. The lesson draws
# this curve rather than timing anything live: a 250,000-vector store does
# not fit in the course container, and a number timed on a shared sandbox
# moves on every re-run. Re-measure and paste if the model or Edge changes.
LOOKUP_LATENCY = [
    (1_000, 0.054),
    (5_000, 0.179),
    (25_000, 0.526),
    (100_000, 1.439),
    (250_000, 2.646),
]
QUERY_EMBED_MS = 5.50
MEASURED_ON = "Apple M5 Pro, CPU only, median of 300 queries per size"


# L3 calls latency_curve to draw the stored LOOKUP_LATENCY measurements on a
# log x-axis plus a horizontal line for the fixed query-embedding cost.
def latency_curve(points=LOOKUP_LATENCY, embed_ms=QUERY_EMBED_MS):
    """Vector lookup time as the store grows, against the cost of embedding.

    Two local costs make up one answer. Embedding the question is a fixed
    price the encoder charges whatever the store holds, so it draws as a
    flat line. The lookup grows with the number of vectors, so it draws as
    a curve. Both stay on the device, which keeps this a breakdown of where
    the time goes and never a comparison against a server.
    """
    sizes = [n for n, _ in points]
    times = [ms for _, ms in points]
    fig, ax = plt.subplots(figsize=(FIG_W, 3.5))

    # Flat reference line for embedding; curve for lookup; label each point.
    ax.axhline(embed_ms, color="#8F98B2", lw=2, ls="--")
    ax.annotate(f"query embedding · {embed_ms:.1f} ms",
                xy=(sizes[0], embed_ms), xytext=(0, 7),
                textcoords="offset points", color="#5C6480", fontsize=9.5)
    ax.plot(sizes, times, color=QDRANT_RED, lw=2.2, marker="o",
            markersize=6, markerfacecolor="white",
            markeredgecolor=QDRANT_RED, markeredgewidth=2, zorder=3)
    for n, ms in points:
        ax.annotate(f"{ms:.2f} ms", xy=(n, ms), xytext=(0, 11),
                    textcoords="offset points", ha="center", va="bottom",
                    color=QDRANT_RED, fontsize=9.5, fontweight="bold")

    ax.set_xscale("log")
    ax.set_xticks(sizes)
    ax.set_xticklabels([f"{n:,}" for n in sizes])
    ax.minorticks_off()
    ax.set_xlabel("memories (log scale)")
    ax.set_ylabel("milliseconds")
    ax.set_ylim(0, max(embed_ms, max(times)) * 1.35)
    ax.set_title("Vector lookup as memory grows", loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    # One provenance line, kept shorter than the figure: a wider line makes
    # matplotlib grow the whole figure past the recording frame.
    fig.subplots_adjust(bottom=0.24)
    fig.text(0.012, 0.03, MEASURED_ON, fontsize=9.5, color="#4E5366")
    plt.show()


# Lessons call show_images with file paths and get an HTML row of fixed-size
# photo boxes with optional captions; also used by seed_objects and
# show_example_object, where `show` displays the returned view.
def show_images(paths, captions=None, per_row=None, title=None, height=170):
    """A row of photos with a caption under each, sized to the video frame.

    Every photo gets the same box, whatever its shape, so a row reads as a row
    rather than a ragged stack. `contain` keeps the whole subject visible,
    which matters when the photo is the evidence.
    """
    paths = list(paths)
    # Fill the row with what there is, rather than leaving a hole for photos
    # that were never uploaded.
    per_row = per_row or min(len(paths), 4) or 1
    gap = 14
    cards = []
    for i, path in enumerate(paths):
        caption = captions[i] if captions and i < len(captions) else ""
        cards.append(
            f'<figure style="margin:0;flex:0 0 auto;'
            f'width:calc((100% - {gap * (per_row - 1)}px) / {per_row})">'
            f'<img src="{_thumb_data_uri(path, 460)}" style="width:100%;'
            f'height:{height}px;object-fit:contain;background:#FAFAFB;'
            f'border-radius:10px;display:block">'
            f'<figcaption style="font-size:12.5px;font-weight:600;color:{INK};'
            f'margin-top:6px;overflow:hidden;text-overflow:ellipsis;'
            f'white-space:nowrap">{_esc(caption)}</figcaption></figure>')
    head = (f'<div style="font-weight:800;font-size:15px;color:{INK};'
            f'margin-bottom:8px">📷 {_esc(title)}</div>' if title else '')
    return _html(f'<div style="{FONT};max-width:760px">{head}'
                 f'<div style="display:flex;flex-wrap:wrap;gap:{gap}px">'
                 f'{"".join(cards)}</div></div>')


# L5 calls show_taught_photos after teach() to display the photos that were
# just stored, titled with the subject label and count.
def show_taught_photos(paths, subject):
    """Show the photos used to teach one subject."""
    return show_images(
        paths,
        title=f'Taught "{subject}" from {len(paths)} photos',
    )


# L5 displays one recognition result: the query photo beside the closest
# stored photo. `top_match` is the point returned by recognize(); when
# is_known is None it just reports the closest label, otherwise it shows the
# known label or UNKNOWN and compares top_match.score to the threshold.
def recognition_result(query_photo, top_match, is_known=None, image_dir=None,
                       threshold=None):
    """The photo you showed beside the closest memory, with the verdict.

    `is_known=None` shows the nearest memory without making a decision.
    Otherwise it says whether the score cleared the threshold. Both photos
    get the same box so the pair reads as a comparison.
    """
    stored = top_match.payload["file"]
    if image_dir:
        stored = str(Path(image_dir) / stored)
    label = top_match.payload.get("label", "UNKNOWN")
    if is_known is None:
        verdict, color, mark = f"Closest memory: {label}", INK, ""
    elif is_known:
        verdict, color, mark = label, "#009688", "✅"
    else:
        verdict, color, mark = "UNKNOWN", MUTED, "❓"

    # Build one captioned image pane; both query and match use the same box.
    def pane(path, caption):
        return (f'<figure style="margin:0;width:290px">'
                f'<img src="{_thumb_data_uri(path, 460)}" style="width:100%;'
                f'height:210px;object-fit:contain;background:#FAFAFB;'
                f'border-radius:10px;display:block">'
                f'<figcaption style="font-size:13px;color:{MUTED};'
                f'margin-top:6px">{_esc(caption)}</figcaption></figure>')

    detail = ""
    if is_known is not None and threshold is not None:
        if is_known:
            detail = (f'{top_match.score:.3f} clears the '
                      f'{threshold:.3f} threshold.')
        else:
            detail = (f'{top_match.score:.3f} is below the '
                      f'{threshold:.3f} threshold.')
        detail = (f'<div style="font-size:13px;color:{color};font-weight:650;'
                  f'margin:0 0 10px">{_esc(detail)}</div>')

    heading = f"{mark} " if mark else ""
    score_detail = (f" · closest: {_esc(label)} · similarity "
                    f"{top_match.score:.3f}" if is_known is False else
                    f" · similarity {top_match.score:.3f}")
    return _html(
        f'<div style="{FONT};max-width:620px">'
        f'<div style="font-size:19px;font-weight:800;color:{color};'
        f'margin-bottom:10px">{heading}{_esc(verdict)}'
        f'<span style="font-size:14px;font-weight:600;color:{MUTED}">'
        f'{score_detail}</span></div>{detail}'
        f'<div style="display:flex;gap:16px">'
        + pane(query_photo, "the photo you showed it")
        + pane(stored, f"closest memory: {label}")
        + '</div></div>')


# Speech to text for the voice notes -----------------------------------
# L4/script 04 use it locally with onnx-asr's Whisper base model on CPU.
# Loading is lazy and cached once per process; transcribe_notes clears the
# cache afterward so the speech model is not kept alongside the embedders.
WHISPER_MODEL = "whisper-base"


@lru_cache(maxsize=1)
def _asr_model():
    import onnx_asr
    return onnx_asr.load_model(WHISPER_MODEL, providers=["CPUExecutionProvider"])


# Returns the stripped transcript text for one audio file path.
def transcribe(audio_path):
    """Transcribe one audio file to text with a local Whisper model."""
    return _asr_model().recognize(audio_path).strip()


# L4 calls this with the day's memory list and audio folder. It filters to
# voice records, writes each m["transcript"] in place (so it can later be
# embedded and searched as text), clears the cached Whisper model, and returns
# only the updated voice-note list. The audio itself is never stored.
def transcribe_notes(memories, audio_dir):
    """Transcribe every voice note in place, then free the speech model.

    Releasing Whisper before the embedding models load keeps the notebook
    inside the 4 GB sandbox budget.
    """
    voice = [m for m in memories if m["source_type"] == "voice"]
    for m in voice:
        m["transcript"] = transcribe(f"{audio_dir}/{m['audio_file']}")
    _asr_model.cache_clear()
    return voice
