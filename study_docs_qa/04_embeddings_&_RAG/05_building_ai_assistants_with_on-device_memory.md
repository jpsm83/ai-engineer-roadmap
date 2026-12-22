# Building AI Assistants with On-Device Memory — Q&A

Fast-reference notes for Dylan Couzon's *Building AI Assistants with On-Device Memory* (DeepLearning.AI).
**On-device memory loop → text and image embeddings → local vector shards → filtering and forgetting → voice and multimodal recall → recognition thresholds → freshness ranking → local deployment → hybrid cloud sync.**

---

## Part 1 — On-device memory

### The memory lifecycle

**Question: What is on-device memory, and why keep it on the device?**
**On-device memory** is a persistent store of experiences captured, embedded, indexed, and queried on the same device; its loop is capture, encode, store with metadata, recall, and forget. Keeping it local allows offline use, avoids network round trips, and keeps private data off cloud servers without an account or API key. The tradeoff is limited compute and storage; sync to the cloud only to share or back up memories.

**Question: What does an embedding do in an assistant's memory?**
An **embedding** is a vector of numbers representing the meaning of text, an image, or a transcript. Stored memories and the query are embedded with the same model, and **retrieval** returns the closest stored vectors, with closer vectors scoring higher.

**Question: How can a device search images using words?**
A **multimodal embedding model** such as CLIP has an image encoder and a text encoder that map both inputs into one shared vector space. Embed stored photos with the image encoder and a text query with the text encoder to retrieve visually similar photos; comparing a new image vector with taught image vectors also enables recognition.

**Question: What is stored in a memory's payload?**
A **payload** is metadata attached to a vector point, such as a name, source type, timestamp, location, or file path. Vectors find memories by similarity, while payload fields supply returned context and support exact filters and score adjustments.

---

## Part 2 — Assistant architecture

### Device components and processing boundary

**Question: How is an on-device assistant device organized?**
It combines sensors such as a camera or microphone, a processor, local storage, and an interface, while embedding models, speech recognition, and the vector engine all run inside the application process. The memory shard is a local directory, not a separate database server, and the same architecture runs on laptops, embedded boards, or appliance hardware.

**Question: How does a camera observation become a searchable memory or a recognition?**
A detector and tracker isolate an object from the frame, and the crop is embedded as an image vector. Recognition searches the taught image vectors and compares the nearest score with a threshold; teaching also transcribes the spoken name, embeds the text, and stores the image vector, text vector, and payload together.

---

## Part 3 — Building the memory

### Creating and querying a local shard

**Question: How do you create a Qdrant Edge shard in Python?**
Install `qdrant-edge-py`, define an `EdgeConfig` with one `EdgeVectorParams` per named vector and its model dimension, and call `EdgeShard.create(path, config)`; reopen existing data with `EdgeShard.load(path)`. Qdrant Edge is in beta, so pin a version for production, and keep only one open shard handle per directory.

```python
from qdrant_edge import Distance, EdgeConfig, EdgeShard, EdgeVectorParams

config = EdgeConfig(vectors={
    "text": EdgeVectorParams(size=TEXT_DIM, distance=Distance.Cosine),
    "image": EdgeVectorParams(size=IMAGE_DIM, distance=Distance.Cosine),
})
shard = EdgeShard.create("./memory_shard", config)
```

**Question: How do you store a memory in the shard?**
Embed the content with the matching model, build a `Point` with an ID, a vector dictionary keyed by the named vector, and a payload, then call `shard.update(UpdateOperation.upsert_points([...]))`. Batch writes and call `shard.optimize()` afterward; Edge has no background optimizer, so index building and cleanup happen only when invoked. Flush when a write must survive immediate power loss.

**Question: How do you search memories by meaning?**
Embed the query with the same model and named space, then call `shard.query(QueryRequest(query=Query.Nearest(query_vector, using="text"), limit=k, with_payload=True))`. Use `query_embed` for queries and `embed` or `passage_embed` for stored text when the model defines distinct query and document prefixes.

**Question: How do you narrow a vector search with metadata filters?**
Create a payload index with `UpdateOperation.create_field_index(field, PayloadSchemaType.Keyword)` or `PayloadSchemaType.Float`, then pass a `Filter` of `FieldCondition`s such as `MatchValue`, `MatchAny`, or `RangeFloat` in `QueryRequest(filter=...)`. Filters restrict which points compete; vector similarity ranks the remaining candidates.

**Question: How do you update or forget a memory?**
Use `UpdateOperation.delete_points` or `delete_points_by_filter` to remove memories, `set_payload` or `set_payload_by_filter` to change metadata without re-embedding, and `update_vectors` to replace vectors. Call `optimize()` after bulk deletions to reclaim storage, and `flush()` or `close()` to persist changes.

**Question: How does local lookup scale as the store grows?**
Question embedding is a roughly fixed cost per query, while vector lookup grows with the number of stored memories. After `optimize()` indexes the segments, search uses the vector index instead of scanning every point; newly written vectors are searchable before optimization but remain unindexed, shown when `indexed_vectors_count` stays below `points_count`.

---

## Part 4 — Voice and multimodal assistant

### Combining text, photos, and speech

**Question: How are voice notes stored and searched?**
Transcribe the recording locally with an automatic speech recognition model such as Whisper through `onnx-asr`, then embed the transcript with the text model; the transcript is the stored memory, not the audio itself. Once stored, a voice note is retrieved the same way as a text note.

**Question: How do you combine text notes, voice notes, and photos in one assistant?**
Keep named vector spaces in one shard: text and voice transcripts use the text vector, while photos use the image vector and are queried with a CLIP text embedding. Run a separate retrieval lane for each space, fetch enough candidates so one does not crowd out another, and present or threshold each lane on its own score scale.

**Question: Why not compare text and image similarity scores directly?**
Different embedding models place scores on different scales, so one blended ranking or single cutoff across text and image scores is not meaningful. Retrieve the best candidates per lane and apply model-specific thresholds or present lanes separately.

**Question: How does the assistant answer a spoken question without an LLM?**
Local speech recognition turns the question into text, which is embedded and searched against stored memories. The answer comes from retrieved payload fields such as a note, timestamp, place, or photo rather than from a language model generating new text.

---

## Part 5 — Learning through memory

### Teaching, recognition, and freshness

**Question: How can an assistant recognize a new object without retraining a model?**
Store example views as points with image vectors and a label payload. At inference, embed the new view and search taught image vectors; model weights never change—only stored examples and vectors do.

**Question: Why teach an object from several views instead of one photo?**
Each taught view adds another point to the image vector space instead of replacing the previous one, and recognition compares the new view with all taught points. Varied angles, distances, or lighting make the nearest example more likely to match in the field.

**Question: What is the difference between retrieving a nearest memory and recognizing an object?**
Nearest-neighbor search always returns its closest result regardless of match quality. **Recognition** applies a calibrated **similarity threshold** to that top score: a score at or above the threshold accepts the label, while a lower score returns unknown.

**Question: How do you calibrate a recognition threshold, and what if score ranges overlap?**
Hold out views from each taught object and compare their scores against their own taught views with scores of unrelated objects or scenes against taught objects. Choose a threshold between the non-match and match ranges; a cosine similarity cutoff is not a confidence percentage. If the ranges overlap, no threshold separates them cleanly, so improve views, lighting, or cropping and weigh false positives against false negatives.

**Question: How do you rank memories by both meaning and freshness?**
Use a vector search as a `Prefetch` to gather semantically similar candidates, then rescore them with a `Formula` that adds an exponential decay term based on the memory's timestamp. Set a half-life so older memories lose boost predictably and a weight that controls how much freshness can move a semantic score.

```python
from qdrant_edge import (
    DecayKind, Expression, Formula, Prefetch, Query, QueryRequest,
)

freshness = Expression.Decay(
    DecayKind.Exp,
    Expression.Variable("timestamp"),
    target=Expression.Constant(NEWEST_TS),
    midpoint=0.5,
    scale=HALF_LIFE,
)
recency = Formula(Expression.Sum([
    Expression.Variable("$score"),
    Expression.Mult([Expression.Constant(WEIGHT), freshness]),
]))

hits = shard.query(QueryRequest(
    limit=3,
    prefetches=[Prefetch(limit=20, query=Query.Nearest(qv, using="text"))],
    query=recency,
    with_payload=True,
))
```

---

## Part 6 — Running on a local computer

### Setup and daily use

**Question: What is needed to run the assistant on an ordinary computer?**
A Windows, macOS, or Linux computer with Python 3.12+, `uv`, a webcam, a microphone, and disk space for model files. Install dependencies with `uv sync`, copy `.env.example` to `.env`, and start with `uv run python -m robot.app`; constrained hardware can use a smaller model or lower frame rate.

**Question: How do you configure hardware and recognition settings?**
The `.env` file holds the recognition threshold and camera or microphone settings, and command-line flags can override some values. The first run downloads detection, embedding, and speech models into a cache; keep it so later runs work offline, and recalibrate the threshold whenever the camera, rotation, crop, or lighting changes.

**Question: How do you inspect or correct what the assistant remembers?**
The memory interface lists taught objects with their views, sightings, timestamps, and places. Rename an object by updating its payload label, drop one view or sighting, or forget the object; reloading the shard from disk confirms persistence.

---

## Part 7 — Hybrid on-device and cloud memory

### Synchronization patterns

**Question: When should an on-device memory also use Qdrant Cloud?**
Use a cloud collection when memories must be shared across devices, backed up, aggregated, or indexed with more compute than the device has. The device keeps its local shard for offline work, and since Edge has no single built-in sync call, the application implements the push and pull path.

**Question: How do you push local memories to a cloud collection and seed another device?**
Read the local shard with `scroll(ScrollRequest(..., with_vector=True, with_payload=True))`, convert each record to a server `PointStruct` with the same ID, vectors, and payload, and upsert it with `qdrant-client`. Seed a new device from a server shard snapshot: download it, call `EdgeShard.unpack_snapshot`, then `EdgeShard.load`.

**Question: How do you pull only memories that changed since the last sync?**
Call `shard.snapshot_manifest()`, send that manifest to the server's partial-snapshot endpoint, then apply the downloaded snapshot with `shard.update_from_snapshot(path)`. Keep Edge and server versions compatible for partial snapshots; otherwise use a full snapshot.

**Question: How should a device handle local writes while mirroring shared memory?**
Use two shards: a mutable local shard accepts new points, and an immutable mirror is refreshed from server snapshots. Write each local change to the mutable shard and queue a dual-write to the server; query both shards and deduplicate by point ID.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| On-device memory | Local persistent store of embedded experiences and metadata. |
| Qdrant Edge | Embedded vector search engine running inside the application process. |
| Edge shard | Self-contained directory holding vectors, payloads, and indexes. |
| Embedding | Numeric vector representing meaning across text, images, or transcripts. |
| Named vector | Separate vector space with its own model dimension and metric. |
| Payload | Metadata attached to a point for context, filtering, and scoring. |
| Point | Stored memory combining ID, vectors, and payload. |
| Upsert | Insert a new point or update an existing point by ID. |
| Prefetch | Retrieval stage whose candidates a later query refines. |
| Optimize | Builds indexes and reclaims deleted data on demand. |
| Flush | Persists pending shard changes to disk. |
| Multimodal embedding | Model mapping text and images into one vector space. |
| CLIP | Image and text encoders used for cross-modal search and recognition. |
| Transcript | Text from a voice note stored as the searchable memory. |
| Whisper | Local speech recognition model family runnable through `onnx-asr`. |
| Retrieval | Returning stored points nearest to a query vector. |
| Recognition threshold | Calibrated cutoff accepting a nearest match as known. |
| Freshness decay | Time-based boost that lowers older memories' scores. |
| Half-life | Time after which freshness decay falls to half its value. |
| Formula query | Rescoring expression over prefetch scores and payload fields. |
| Snapshot | Server copy of a collection or shard used to seed a device. |
| Partial snapshot | Snapshot containing only segments the device does not hold. |
| Dual-shard sync | Mutable local shard for writes plus immutable mirror from snapshots. |

---

## Formulas

- **Cosine similarity:** `cos(a, b) = (a · b) / (‖a‖ · ‖b‖)`
- **Recognition decision:** `accept label if top_score >= threshold`
- **Exponential freshness decay:** `decay(x) = exp(ln(midpoint) · |x - target| / scale)`
- **Half-life case:** at `midpoint=0.5` and `scale=half_life`, decay is `0.5^(|x - target| / scale)`
- **Freshness-adjusted score:** `score' = score + weight · decay(timestamp)`

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
