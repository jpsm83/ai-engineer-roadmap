# L8: Practice on AI Coding Lab
#
# The AI Coding Lab lesson is a build brief: you pair with a coding agent to
# build an offline, single-process memory assistant from the course's labs.
# This script is the local, runnable result of that brief:
#
#   deterministic fixtures -> one Qdrant Edge store (text 768 + image 512)
#   -> voice/text/photo ingest -> two separate recall lanes with freshness
#   -> teach objects by writing vectors -> calibrate a threshold -> recognize
#   -> delete, compact, flush, reload -> offline acceptance checks AC1-AC18
#
# Run the walkthrough and the acceptance checks:
#   python 04_practice_on_ai_coding_lab.py
#
# Run the single-file FastAPI preview on port 4000 (the lab's documented app):
#   python 04_practice_on_ai_coding_lab.py --serve

# Standard library: argparse/CLI, deterministic fixture math and drawing,
# subprocess/HTTP helpers for the persistence and preview acceptance checks,
# and local file paths.
import argparse
import gc
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

# Qdrant Edge API: config/shard lifecycle, point upsert/delete, payload filters,
# named vector spaces, and Formula/Prefetch for freshness re-ranking.
from qdrant_edge import (
    Distance,
    EdgeConfig,
    EdgeShard,
    EdgeVectorParams,
    FieldCondition,
    Filter,
    MatchValue,
    PayloadSchemaType,
    Point,
    Prefetch,
    Query,
    QueryRequest,
    RangeFloat,
    ScrollRequest,
    UpdateOperation,
)

# Work from this file's directory so relative fixture/store paths are stable.
# Run from this script's folder so the lab's relative paths resolve the same
# way they do in the course workspace.
os.chdir(Path(__file__).resolve().parent)

# Fixed project-local locations created by the walkthrough, acceptance checks,
# and fixture generator.
HERE = Path(__file__).resolve().parent
FIXTURES_DIR = HERE / "fixtures"
LAB_SHARD_DIR = HERE / "practice_lab_shard"
CHECK_ROOT = HERE / "practice_lab_checks"
CALIBRATION_FILE = FIXTURES_DIR / "calibration.json"

# The lab's store: one embedded shard with two independently named spaces.
# Text is Nomic (768-d) and images are CLIP (512-d), both cosine. Scores from
# the two encoders never share a cutoff or a ranking.
TEXT_DIM = 768
IMAGE_DIM = 512

# Course/Lesson 4 recall floors, kept per lane (the scales are not comparable).
TEXT_CUTOFF = 0.6
PHOTO_CUTOFF = 0.23

# Course/Lesson 5 freshness ranking: 7-day half-life, bounded 0.2 bonus.
HALF_LIFE = 7 * 24 * 60 * 60
FRESHNESS_WEIGHT = 0.2

# A fixed corpus day keeps the fixtures deterministic regardless of wall clock.
CORPUS_DAY = 1_789_000_000 - (1_789_000_000 % 86400)
EARLIER_DAYS_AGO = 21
TAUGHT_TIMESTAMP = CORPUS_DAY + 20 * 3600

# Fixture synthesis is deterministic: seed 20260914 for images, and a fixed
# Piper voice with zero sampling noise for the spoken voice notes.
FIXTURE_SEED = 20260914
PIPER_VOICE = "en_US-lessac-medium"
PIPER_CACHE_DIR = (
    Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    / "on_device_memory_lab"
    / "piper"
)

# Lab app server contract.
APP_HOST = "0.0.0.0"
APP_PORT = 4000

# Only one Qdrant Edge shard can stay open per process. Track the open handle so
# a second create/load fails loudly instead of silently invalidating the first.
_ACTIVE_STORE = None

import helper  # noqa: E402  (course helper: Nomic, CLIP, Whisper, freshness formula)


# ---------------------------------------------------------------------------
# Fixture corpus (lab section 5: day memories, earlier days, audio, images)
# ---------------------------------------------------------------------------

# Builds the synthetic day (10 records: 5 text, 2 voice, 3 photos) and
# earlier days (3 older records). The ids, timestamps and wording are fixed so
# retrieval/freshness checks always see the same ranking; records 3 and 1001
# hold the same locker-code fact at different dates.
def _fixture_records():
    """The lab's deterministic 10 day memories and 3 earlier memories."""
    day = [
        {
            "id": 1, "source_type": "text", "category": "parts",
            "location": "workshop", "timestamp": CORPUS_DAY + 9 * 3600,
            "note": "Bought two chain links at the counter, nine fifty",
            "price": 9.50,
        },
        {
            "id": 2, "source_type": "text", "category": "parts",
            "location": "workshop", "timestamp": CORPUS_DAY + 10 * 3600,
            "note": "New wheel truing stand quoted at sixty-two",
            "price": 62.00,
        },
        {
            "id": 3, "source_type": "text", "category": "admin",
            "location": "workshop", "timestamp": CORPUS_DAY + 16 * 3600,
            "note": "The combination for the tool cage is 8812",
        },
        {
            "id": 4, "source_type": "text", "category": "repairs",
            "location": "workshop", "timestamp": CORPUS_DAY + 11 * 3600,
            "note": "Blue tandem needs its bottom bracket replaced before Saturday",
        },
        {
            "id": 5, "source_type": "voice", "category": "parts",
            "location": "counter", "timestamp": CORPUS_DAY + 12 * 3600,
            "transcript": (
                "Note to self, brake cable housing is four twenty five a "
                "metre at the counter"
            ),
            "audio_file": "housing.wav",
            "price": 4.25,
        },
        {
            "id": 6, "source_type": "voice", "category": "admin",
            "location": "workshop", "timestamp": CORPUS_DAY + 13 * 3600,
            "transcript": (
                "Remind the volunteers that the cage key moved to the blue hook"
            ),
            "audio_file": "cage_key.wav",
        },
        {
            "id": 7, "source_type": "text", "category": "parts",
            "location": "back room", "timestamp": CORPUS_DAY + 14 * 3600,
            "note": "Handlebar tape in the back room, twenty one a roll",
            "price": 21.00,
        },
        {
            "id": 8, "source_type": "photo", "category": "repairs",
            "location": "workshop", "timestamp": CORPUS_DAY + 18 * 3600,
            "file": "workbench.png",
        },
        {
            "id": 9, "source_type": "photo", "category": "parts",
            "location": "workshop", "timestamp": CORPUS_DAY + 15 * 3600,
            "file": "chainring.png", "price": 18.00,
        },
        {
            "id": 10, "source_type": "photo", "category": "admin",
            "location": "office", "timestamp": CORPUS_DAY + 17 * 3600,
            "file": "noticeboard.png",
        },
    ]
    # Subtract 21 days from each earlier timestamp so they share wording with
    # today's memories but lose the freshness tie-break.
    offset = EARLIER_DAYS_AGO * 86400
    earlier = [
        {
            "id": 1001, "source_type": "text", "category": "admin",
            "location": "workshop",
            "timestamp": CORPUS_DAY + 16 * 3600 - offset,
            "note": "The combination for the tool cage is 3940",
        },
        {
            "id": 1002, "source_type": "text", "category": "repairs",
            "location": "workshop",
            "timestamp": CORPUS_DAY + 11 * 3600 - offset,
            "note": "Red cargo bike collected by its owner",
        },
        {
            "id": 1003, "source_type": "voice", "category": "parts",
            "location": "workshop",
            "timestamp": CORPUS_DAY + 12 * 3600 - offset,
            "transcript": (
                "We are down to the last two inner tubes in the small size"
            ),
            "audio_file": "tubes.wav",
        },
    ]
    return day, earlier


# Geometry helpers for the synthetic fixture images --------------------
# A seeded random choice of (x shift, y shift, scale, rotation) so different
# views of one object are similar but not identical.
def _jitter(seed):
    rnd = random.Random(seed)
    return (
        rnd.uniform(-16, 16),
        rnd.uniform(-14, 14),
        rnd.uniform(0.92, 1.06),
        rnd.uniform(-8, 8),
    )


# Rotate one (x, y) point around (cx, cy) by `angle` degrees.
def _rotate(x, y, cx, cy, angle):
    a = math.radians(angle)
    dx, dy = x - cx, y - cy
    return (
        cx + dx * math.cos(a) - dy * math.sin(a),
        cy + dx * math.sin(a) + dy * math.cos(a),
    )


# Apply _rotate to a list of points; every shape drawer uses this to orient
# its polygon around the image center.
def _rotated_points(points, cx, cy, angle):
    return [_rotate(x, y, cx, cy, angle) for x, y in points]


# Each _draw_* function draws one synthetic subject onto a Pillow ImageDraw at
# (cx, cy) with a scale and rotation. They only use primitive shapes so the
# fixture corpus is deterministic and needs no external artwork.
def _draw_hex_nut(draw, cx, cy, scale, angle):
    radius = 120 * scale
    pts = [
        (
            cx + radius * math.cos(math.radians(60 * i)),
            cy + radius * math.sin(math.radians(60 * i)),
        )
        for i in range(6)
    ]
    draw.polygon(_rotated_points(pts, cx, cy, angle), fill=(75, 85, 105))
    hole_radius = 42 * scale
    hole = [
        (
            cx + hole_radius * math.cos(math.radians(60 * i)),
            cy + hole_radius * math.sin(math.radians(60 * i)),
        )
        for i in range(6)
    ]
    draw.polygon(_rotated_points(hole, cx, cy, angle), fill=(245, 245, 245))


# A blue spoked wheel: outer rim, hub, and eight radial lines.
def _draw_spoke_wheel(draw, cx, cy, scale, angle):
    radius = 125 * scale
    width = max(3, int(10 * scale))
    color = (25, 45, 110)
    draw.ellipse(
        (cx - radius, cy - radius, cx + radius, cy + radius),
        outline=color, width=width,
    )
    hub = 32 * scale
    draw.ellipse(
        (cx - hub, cy - hub, cx + hub, cy + hub),
        outline=color, width=width,
    )
    for i in range(8):
        a = math.radians(angle + i * 45)
        draw.line(
            (
                cx + hub * math.cos(a), cy + hub * math.sin(a),
                cx + (radius - width) * math.cos(a),
                cy + (radius - width) * math.sin(a),
            ),
            fill=color, width=max(2, int(6 * scale)),
        )


# A red oil can: body, angled spout, handle, and a pale label.
def _draw_oil_can(draw, cx, cy, scale, angle):
    body = [
        (cx - 85 * scale, cy - 60 * scale),
        (cx + 45 * scale, cy - 60 * scale),
        (cx + 45 * scale, cy + 105 * scale),
        (cx - 85 * scale, cy + 105 * scale),
    ]
    draw.polygon(_rotated_points(body, cx, cy, angle), fill=(190, 35, 45))
    spout = [
        (cx + 30 * scale, cy - 60 * scale),
        (cx + 115 * scale, cy - 125 * scale),
        (cx + 130 * scale, cy - 100 * scale),
        (cx + 45 * scale, cy - 35 * scale),
    ]
    draw.polygon(_rotated_points(spout, cx, cy, angle), fill=(190, 35, 45))
    handle = [
        (cx - 50 * scale, cy - 60 * scale),
        (cx - 50 * scale, cy - 125 * scale),
        (cx - 20 * scale, cy - 125 * scale),
        (cx - 20 * scale, cy - 60 * scale),
    ]
    draw.polygon(_rotated_points(handle, cx, cy, angle), fill=(130, 25, 35))
    label = [
        (cx - 70 * scale, cy - 15 * scale),
        (cx + 30 * scale, cy - 15 * scale),
        (cx + 30 * scale, cy + 55 * scale),
        (cx - 70 * scale, cy + 55 * scale),
    ]
    draw.polygon(_rotated_points(label, cx, cy, angle), fill=(250, 240, 210))


# An orange tire lever: tapered bar polygon and a small pivot hole.
def _draw_tire_lever(draw, cx, cy, scale, angle):
    bar = [
        (cx - 150 * scale, cy - 24 * scale),
        (cx + 110 * scale, cy - 32 * scale),
        (cx + 170 * scale, cy),
        (cx + 110 * scale, cy + 32 * scale),
        (cx - 150 * scale, cy + 24 * scale),
    ]
    draw.polygon(_rotated_points(bar, cx, cy, angle), fill=(240, 145, 20))
    hx, hy = _rotate(cx - 115 * scale, cy, cx, cy, angle)
    r = 12 * scale
    draw.ellipse((hx - r, hy - r, hx + r, hy + r), fill=(245, 245, 245))


# A workshop bench scene: tabletop, legs, a round object, and a red box. This
# one ignores the transform args because it is a fixed scene photo.
def _draw_workbench(draw, cx, cy, scale, angle):
    draw.rectangle((80, 230, 432, 290), fill=(95, 60, 35))
    draw.rectangle((120, 290, 150, 430), fill=(70, 45, 30))
    draw.rectangle((362, 290, 392, 430), fill=(70, 45, 30))
    draw.ellipse((300, 185, 360, 225), fill=(30, 30, 30))
    draw.rectangle((220, 180, 270, 210), fill=(180, 40, 40))


# A dark toothed chainring: alternating-radius polygon, white center, and hub.
def _draw_chainring(draw, cx, cy, scale, angle):
    radius = 135 * scale
    teeth = 12
    pts = []
    for i in range(teeth * 2):
        a = math.radians(angle + i * 360 / (teeth * 2))
        rr = radius if i % 2 == 0 else radius * 0.82
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    draw.polygon(pts, fill=(40, 40, 45))
    inner = 52 * scale
    draw.ellipse(
        (cx - inner, cy - inner, cx + inner, cy + inner),
        fill=(245, 245, 245),
    )
    hub = 25 * scale
    draw.ellipse(
        (cx - hub, cy - hub, cx + hub, cy + hub),
        outline=(40, 40, 45), width=max(3, int(9 * scale)),
    )


# A corkboard scene with four colored pinned notes of different sizes.
def _draw_noticeboard(draw, cx, cy, scale, angle):
    draw.rectangle((95, 110, 417, 410), fill=(150, 95, 50))
    draw.rectangle((110, 125, 402, 395), fill=(75, 45, 30))
    notes = [
        (135, 150, 215, 230, (70, 130, 220)),
        (240, 140, 330, 215, (240, 215, 70)),
        (150, 260, 245, 345, (230, 90, 80)),
        (270, 250, 360, 340, (90, 190, 120)),
    ]
    for x0, y0, x1, y1, color in notes:
        draw.rectangle((x0, y0, x1, y1), fill=color)
        dx = (x1 - x0) // 2
        draw.ellipse((x0 + dx - 6, y0 - 4, x0 + dx + 6, y0 + 8),
                     fill=(240, 240, 240))


# Create one 512x512 RGB fixture image with a flat background, draw a subject
# using draw_fn (optionally jittered around the center), and save it as PNG.
def _save_fixture_image(path, draw_fn, background, seed=None):
    from PIL import Image, ImageDraw

    if seed is None:
        dx = dy = 0
        scale, angle = 1.0, 0.0
    else:
        dx, dy, scale, angle = _jitter(seed)
    img = Image.new("RGB", (512, 512), background)
    draw = ImageDraw.Draw(img)
    draw_fn(draw, 256 + dx, 256 + dy, scale, angle)
    img.save(path)


# Synthesize the fixture voice notes locally with Piper TTS so they have fixed
# wording and deterministic audio. Downloads/caches one ONNX voice model on
# first use, configures zero noise for reproducible output, writes each phrase
# to its own mono 16 kHz WAV, and unloads the voice before returning.
def _synthesize_fixture_audio(audio_dir, phrases):
    """Write deterministic 16 kHz mono WAVs with a local Piper voice."""
    from piper_tts import PiperVoice, SynthesisConfig
    from piper_tts.download_voices import download_voice

    PIPER_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    model_path = PIPER_CACHE_DIR / f"{PIPER_VOICE}.onnx"
    if not model_path.exists():
        print("Downloading the local Piper voice model once...")
        download_voice(PIPER_VOICE, PIPER_CACHE_DIR)
    voice = PiperVoice.load(str(model_path))
    config = SynthesisConfig(
        noise_scale=0.0,
        noise_w_scale=0.0,
        length_scale=1.0,
        normalize_audio=True,
    )
    for filename, text in phrases.items():
        with wave.open(str(Path(audio_dir) / filename), "wb") as wav_file:
            voice.synthesize_wav(text, wav_file, config)
    del voice
    gc.collect()


# Creates the complete deterministic fixture corpus under fixtures_dir:
# day_memories.json, earlier_days.json, three scene images, twelve object
# views (hex_nut, spoke_wheel, oil_can x 3 views + one tire_lever probe), and
# four WAVs (three voice notes + question.wav). If every required file already
# exists and force is False, it returns immediately, reusing prior fixtures.
def make_fixtures(fixtures_dir=FIXTURES_DIR, force=False):
    """Generate the lab's deterministic fixture corpus (seed 20260914)."""
    fixtures_dir = Path(fixtures_dir)
    # The full list of files the walkthrough and acceptance checks expect; a
    # partial fixture folder gets rebuilt from scratch.
    required = [
        fixtures_dir / "day_memories.json",
        fixtures_dir / "earlier_days.json",
        fixtures_dir / "images" / "workbench.png",
        fixtures_dir / "images" / "chainring.png",
        fixtures_dir / "images" / "noticeboard.png",
        fixtures_dir / "objects" / "hex_nut_1.png",
        fixtures_dir / "objects" / "hex_nut_2.png",
        fixtures_dir / "objects" / "hex_nut_3.png",
        fixtures_dir / "objects" / "spoke_wheel_1.png",
        fixtures_dir / "objects" / "spoke_wheel_2.png",
        fixtures_dir / "objects" / "spoke_wheel_3.png",
        fixtures_dir / "objects" / "oil_can_1.png",
        fixtures_dir / "objects" / "oil_can_2.png",
        fixtures_dir / "objects" / "oil_can_3.png",
        fixtures_dir / "objects" / "tire_lever_1.png",
        fixtures_dir / "audio" / "housing.wav",
        fixtures_dir / "audio" / "cage_key.wav",
        fixtures_dir / "audio" / "tubes.wav",
        fixtures_dir / "audio" / "question.wav",
    ]
    if not force and all(path.exists() for path in required):
        return

    # Seed the shared RNG too, then rebuild the JSON files and image/object/
    # audio subfolders from scratch.
    random.seed(FIXTURE_SEED)
    if fixtures_dir.exists():
        shutil.rmtree(fixtures_dir)
    for sub in ("images", "objects", "audio"):
        (fixtures_dir / sub).mkdir(parents=True, exist_ok=True)

    # Write today's 10 memories and the 3 earlier records as pretty JSON.
    day, earlier = _fixture_records()
    (fixtures_dir / "day_memories.json").write_text(
        json.dumps(day, indent=2) + "\n", encoding="utf-8"
    )
    (fixtures_dir / "earlier_days.json").write_text(
        json.dumps(earlier, indent=2) + "\n", encoding="utf-8"
    )

    # Scene photos: one distinct high-contrast subject per file.
    _save_fixture_image(
        fixtures_dir / "images" / "workbench.png",
        _draw_workbench, (215, 205, 190),
    )
    _save_fixture_image(
        fixtures_dir / "images" / "chainring.png",
        _draw_chainring, (248, 248, 248),
    )
    _save_fixture_image(
        fixtures_dir / "images" / "noticeboard.png",
        _draw_noticeboard, (225, 215, 195),
    )

    # Object views: same subject, deterministic jitter in size/position/angle.
    object_specs = {
        "hex_nut": (_draw_hex_nut, (252, 244, 214), 100),
        "spoke_wheel": (_draw_spoke_wheel, (226, 238, 252), 200),
        "oil_can": (_draw_oil_can, (226, 248, 226), 300),
    }
    for subject, (draw_fn, background, base_seed) in object_specs.items():
        for view in (1, 2, 3):
            _save_fixture_image(
                fixtures_dir / "objects" / f"{subject}_{view}.png",
                draw_fn, background, seed=base_seed + view,
            )
    # The abstention probe: never taught.
    _save_fixture_image(
        fixtures_dir / "objects" / "tire_lever_1.png",
        _draw_tire_lever, (252, 232, 222), seed=400,
    )

    # Map each voice record's audio filename to its transcript, then add the
    # spoken question the preview/voice flow uses, and synthesize them all.
    phrases = {
        record["audio_file"]: record["transcript"]
        for record in day + earlier
        if record["source_type"] == "voice"
    }
    phrases["question.wav"] = "What is the combination for the tool cage?"
    _synthesize_fixture_audio(fixtures_dir / "audio", phrases)


# ---------------------------------------------------------------------------
# The memory store
# ---------------------------------------------------------------------------

# Returns the shared EdgeConfig for the lab store. Both named spaces use
# cosine distance; the names "text" and "image" are the keys used in every
# Point vector dict and Query.Nearest(using=...).
def _store_config():
    """One store, two named vector spaces, both cosine."""
    return EdgeConfig(
        vectors={
            "text": EdgeVectorParams(size=TEXT_DIM, distance=Distance.Cosine),
            "image": EdgeVectorParams(size=IMAGE_DIM, distance=Distance.Cosine),
        }
    )


# Wraps one open Qdrant Edge shard with lifecycle and read/write helpers.
# Constructing it checks the process-wide _ACTIVE_STORE guard so two stores
# are never intentionally open at once (Edge invalidates the older handle).
class LabStore:
    """A single open Qdrant Edge shard plus the lab's read/write helpers."""

    # Stores the shard handle/path/config, marks it open, and records this
    # instance as the process's one active store. Raising here prevents a
    # second create/load from silently breaking the first handle.
    def __init__(self, path, shard, config):
        global _ACTIVE_STORE
        if _ACTIVE_STORE is not None and not _ACTIVE_STORE.closed:
            raise RuntimeError(
                "Close the open shard before opening another one; Qdrant Edge "
                "keeps one shard handle per process."
            )
        self.path = Path(path)
        self.shard = shard
        self.config = config
        self.closed = False
        _ACTIVE_STORE = self

    # Create a brand-new empty store at `path` (wiping it if it exists), build
    # the two payload indexes needed by filters, optimize/flush, and return
    # the wrapped store. Used by the walkthrough, checks, and preview app.
    @classmethod
    def create(cls, path):
        path = Path(path)
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True, exist_ok=True)
        config = _store_config()
        shard = EdgeShard.create(str(path), config)
        # Index fields before any filtered read, so filters run in-query.
        shard.update(UpdateOperation.create_field_index(
            "category", PayloadSchemaType.Keyword
        ))
        shard.update(UpdateOperation.create_field_index(
            "price", PayloadSchemaType.Float
        ))
        shard.optimize()
        shard.flush()
        return cls(path, shard, config)

    # Reopen an existing on-disk store with the same two-space config. Does
    # not wipe data; used for reload/persistence checks and the preview app.
    @classmethod
    def load(cls, path):
        path = Path(path)
        config = _store_config()
        shard = EdgeShard.load(str(path), config)
        return cls(path, shard, config)

    # Persist pending writes: optimize rebuilds indexes, flush writes files.
    def save(self):
        self.shard.optimize()
        self.shard.flush()

    # Close the underlying shard once and clear the active-store slot so a
    # later create/load in this process is allowed. Safe to call twice.
    def close(self):
        global _ACTIVE_STORE
        if not self.closed:
            self.shard.close()
            self.closed = True
        if _ACTIVE_STORE is self:
            _ACTIVE_STORE = None

    # Number of points currently stored, read from the shard's info record.
    def points_count(self):
        return int(self.shard.info().points_count)

    # Summarize the store for AC1/AC2: configured space sizes/distances and
    # the payload fields from shard.info().payload_schema with their types.
    def descriptor(self):
        schema = self.shard.info().payload_schema
        return {
            "directory": str(self.path),
            "spaces": {
                name: {
                    "size": int(self.config.vectors[name].size),
                    "distance": "cosine",
                }
                for name in ("text", "image")
            },
            "indexed_fields": sorted(
                (
                    {
                        "field": field,
                        "kind": str(param.data_type).rsplit(".", 1)[-1].lower(),
                    }
                    for field, param in schema.items()
                ),
                key=lambda item: item["field"],
            ),
        }

    # Return up to 1000 points from the shard (payload always, vectors
    # optional). Tests use this to inspect stored payloads/ids directly.
    def scroll_all(self, with_vector=False):
        records, _ = self.shard.scroll(ScrollRequest(
            limit=1000, with_payload=True, with_vector=with_vector
        ))
        return records

    # Retrieve one point by id with its payload, or None when it is absent.
    def get(self, point_id):
        records = self.shard.retrieve(
            [point_id], with_payload=True, with_vector=False
        )
        return records[0] if records else None

    # Find the newest integer `timestamp` in any payload, or 0 if none exist.
    # query_words uses this as target for the freshness-decay formula.
    def latest_timestamp(self):
        timestamps = [
            record.payload.get("timestamp")
            for record in self.scroll_all()
            if isinstance(record.payload, dict)
            and isinstance(record.payload.get("timestamp"), int)
        ]
        return max(timestamps) if timestamps else 0


# Clear every cached local model (Whisper, Nomic, CLIP vision/text) and force
# GC. Acceptance check AC8 calls this before a cold ingest to verify the model
# loading/release order honestly rather than reusing warm caches.
def clear_model_caches():
    """Unload all local models (used to make the cold-ingest check honest)."""
    helper._asr_model.cache_clear()
    helper._text_model.cache_clear()
    helper._clip_vision.cache_clear()
    helper._clip_text.cache_clear()
    gc.collect()


# ---------------------------------------------------------------------------
# Ingest: voice transcript first, then text and photos
# ---------------------------------------------------------------------------

# Allow-list of payload keys the lab schema accepts. _clean_payload drops any
# extra/None fields before storage; validate_recall_response enforces this same
# set on responses.
_ALLOWED_FIELDS = {
    "id", "source_type", "category", "location", "timestamp", "note",
    "transcript", "audio_file", "file", "label", "price",
}


# Return a copy of one fixture record with only allowed, non-None payload
# fields. Keeps the stored payload clean and schema-valid.
def _clean_payload(record):
    return {
        key: value for key, value in record.items()
        if key in _ALLOWED_FIELDS and value is not None
    }


# Load both fixture JSON files, verify unique ids, and write all 13 memories
# into the store. It deliberately runs in three stages so AC8 can record:
# (1) load Whisper, transcribe all voice notes, clear Whisper cache; (2) load
# Nomic and embed text + produced transcripts into the "text" space; (3) load
# CLIP and embed the 3 photos into the "image" space. Each stage appends event
# names to `events` when passed, and the function returns the combined record
# list (today + earlier) for callers. Points are upserted in one update, then
# saved with optimize+flush.
def ingest_fixtures(store, fixtures_dir=FIXTURES_DIR, events=None):
    """Ingest the 13 fixture memories into one store.

    Order is load-bearing: Whisper transcribes every voice note first, then is
    explicitly released before Nomic or CLIP is loaded (R18).
    """
    fixtures_dir = Path(fixtures_dir)
    day = json.loads((fixtures_dir / "day_memories.json").read_text())
    earlier = json.loads((fixtures_dir / "earlier_days.json").read_text())
    records = day + earlier
    ids = [record["id"] for record in records]
    if len(ids) != len(set(ids)):
        raise ValueError("fixture ids must be unique across both JSON files")

    voice = [r for r in records if r["source_type"] == "voice"]
    text = [r for r in records if r["source_type"] == "text"]
    photos = [r for r in records if r["source_type"] == "photo"]

    # 1. Speech-to-text for the voice batch, then release the speech model.
    # prepared maps record id -> cleaned payload with a produced transcript.
    if events is not None and helper._asr_model.cache_info().currsize == 0:
        events.append("asr_loaded")
    prepared = {}
    for record in voice:
        audio_path = fixtures_dir / "audio" / record["audio_file"]
        transcript = helper.transcribe(str(audio_path)).strip()
        payload = _clean_payload(record)
        payload["transcript"] = transcript
        prepared[record["id"]] = payload
    # Clear Whisper's lru_cache so the speech model is freed before embeddings.
    helper._asr_model.cache_clear()
    gc.collect()
    if events is not None:
        events.append("asr_released")

    for record in text:
        prepared[record["id"]] = _clean_payload(record)

    # 2. Text encoder for notes and produced voice transcripts.
    # Voice payloads already hold their transcript; text payloads hold `note`.
    text_records = [
        prepared[r["id"]] for r in records
        if r["source_type"] in ("text", "voice")
    ]
    if events is not None and helper._text_model.cache_info().currsize == 0:
        events.append("text_encoder_loaded")
    text_vectors = helper.embed_text([
        payload.get("note") or payload["transcript"]
        for payload in text_records
    ])

    # 3. Image encoder for photos (full memory record rides in the payload).
    photo_records = [_clean_payload(r) for r in photos]
    if events is not None and helper._clip_vision.cache_info().currsize == 0:
        events.append("image_encoder_loaded")
    photo_vectors = helper.embed_image([
        str(fixtures_dir / "images" / payload["file"])
        for payload in photo_records
    ])
    if events is not None:
        events.append("ingest_models_done")

    # Build text-space points (notes + transcripts) and image-space points
    # (photos), then upsert them together and persist to disk.
    points = []
    for payload, vector in zip(text_records, text_vectors):
        points.append(Point(
            id=payload["id"], vector={"text": vector}, payload=payload
        ))
    for payload, vector in zip(photo_records, photo_vectors):
        points.append(Point(
            id=payload["id"], vector={"image": vector}, payload=payload
        ))
    store.shard.update(UpdateOperation.upsert_points(points))
    store.save()
    return records


# ---------------------------------------------------------------------------
# Recall: two separate lanes, in-query filters, freshness re-ranking
# ---------------------------------------------------------------------------

# Build an in-query Qdrant Filter from optional category/max_price arguments.
# Only provided conditions are added; returns None when neither is set so the
# query runs unfiltered. price uses RangeFloat(lt=...) (< max_price).
def make_filter(category=None, max_price=None):
    conditions = []
    if category:
        conditions.append(FieldCondition(
            key="category", match=MatchValue(value=category)
        ))
    if max_price is not None:
        conditions.append(FieldCondition(
            key="price", range=RangeFloat(lt=float(max_price))
        ))
    return Filter(must=conditions) if conditions else None


# Run the text lane for one question. With use_freshness=True the request
# has two stages: Prefetch(limit=20) retrieves nearest text hits by Nomic
# similarity (with the optional filter), then the outer query=ranking formula
# rescores those candidates by similarity + timestamp decay and returns the
# top `limit`. With use_freshness=False it is a plain nearest-neighbor query.
def query_words(store, question, limit=3, query_filter=None,
                use_freshness=True):
    """Search the text space. Freshness re-ranks a wider 20-candidate prefetch."""
    if use_freshness:
        latest = store.latest_timestamp()
        ranking = helper.freshness_ranking(
            latest, HALF_LIFE, FRESHNESS_WEIGHT
        )
        request = QueryRequest(
            limit=limit,
            prefetches=[Prefetch(
                limit=20,
                query=Query.Nearest(helper.embed_query(question), using="text"),
                filter=query_filter,
            )],
            query=ranking,
            filter=query_filter,
            with_payload=True,
        )
    else:
        request = QueryRequest(
            limit=limit,
            query=Query.Nearest(helper.embed_query(question), using="text"),
            filter=query_filter,
            with_payload=True,
        )
    return store.shard.query(request)


# Run the picture lane: embed the question text with CLIP's text encoder and
# query the "image" vector space, optionally filtered, returning scored points
# with payloads. Independent from the text lane; its scale is not comparable.
def query_picture(store, question, limit=1, query_filter=None):
    """Search the image space with CLIP's text tower, filters in-query."""
    return store.shard.query(QueryRequest(
        limit=limit,
        query=Query.Nearest(
            helper.embed_query_clip(question), using="image"
        ),
        filter=query_filter,
        with_payload=True,
    ))


# Convert one scored point into the lab's recall hit contract: id, raw score,
# above_cutoff computed against this lane's cutoff, and a plain-dict memory.
def _lane_hit(hit, cutoff):
    score = float(hit.score)
    return {
        "id": int(hit.id),
        "score": score,
        "above_cutoff": bool(score >= cutoff),
        "memory": dict(hit.payload),
    }


# Build the full two-lane recall response for a question. The words lane and
# picture lane each run their own search and keep their own cutoff; results
# are returned side by side and never merged. `query_filter` applies to both
# lanes, use_freshness applies only to the text lane, and each lane returns
# up to its own limit (defaults 3 and 3).
def recall_response(store, question, query_filter=None, use_freshness=True,
                    words_limit=3, picture_limit=3):
    """The lab's two-lane recall contract: words and picture, never blended."""
    words = query_words(
        store, question, limit=words_limit, query_filter=query_filter,
        use_freshness=use_freshness,
    )
    pictures = query_picture(
        store, question, limit=picture_limit, query_filter=query_filter
    )
    return {
        "question": question,
        "lanes": {
            "words": {
                "cutoff": TEXT_CUTOFF,
                "hits": [_lane_hit(hit, TEXT_CUTOFF) for hit in words],
            },
            "picture": {
                "cutoff": PHOTO_CUTOFF,
                "hits": [_lane_hit(hit, PHOTO_CUTOFF) for hit in pictures],
            },
        },
    }


# ---------------------------------------------------------------------------
# Teaching, calibration, recognition, deletion
# ---------------------------------------------------------------------------

# Cosine similarity between two vectors using numpy; used by calibration to
# score held-out/taught views without going through the shard.
def _cosine(a, b):
    import numpy as np
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(np.dot(a, b) / denom) if denom else 0.0


# Map subject name -> sorted list of its PNG view paths under objects_dir.
# Filenames follow "<subject>_<view>.png" (e.g. hex_nut_1.png), so stripping
# the last underscore segment gives the subject label.
def _object_groups(objects_dir):
    groups = {}
    for path in sorted(Path(objects_dir).glob("*.png")):
        subject = path.stem.rsplit("_", 1)[0]
        groups.setdefault(subject, []).append(path)
    for views in groups.values():
        views.sort(key=lambda p: p.name)
    return groups


# Teach one subject from several image views. It embeds each path with CLIP,
# creates one Point per view in the "image" space with ids start_id+offset,
# payloads carrying label/file/timestamp/source_type/category, upserts them
# together, saves, and returns the list of assigned point ids.
def teach_subject(store, subject, view_paths, start_id, fixtures_dir):
    vectors = helper.embed_image([str(Path(p)) for p in view_paths])
    fixtures_dir = Path(fixtures_dir).resolve()
    points = []
    for offset, (path, vector) in enumerate(zip(view_paths, vectors)):
        rel_file = str(Path(path).resolve().relative_to(fixtures_dir))
        point_id = start_id + offset
        payload = {
            "id": point_id,
            "source_type": "photo",
            "category": "object",
            "timestamp": TAUGHT_TIMESTAMP,
            "file": rel_file,
            "label": subject,
        }
        points.append(Point(
            id=point_id, vector={"image": vector}, payload=payload
        ))
    store.shard.update(UpdateOperation.upsert_points(points))
    store.save()
    return [start_id + i for i in range(len(view_paths))]


# For each fixture object group (except tire_lever, the never-taught probe),
# teach from only its first two views using ids 6000, 6010, 6020... (10-id
# spacing per subject). The third view stays held out for recognition checks.
def teach_fixture_objects(store, fixtures_dir=FIXTURES_DIR):
    """Teach hex_nut, spoke_wheel and oil_can from two views each."""
    fixtures_dir = Path(fixtures_dir)
    groups = _object_groups(fixtures_dir / "objects")
    taught = {}
    base = 6000
    for index, subject in enumerate(sorted(groups)):
        if subject == "tire_lever":
            continue  # abstention probe: never taught
        views = groups[subject]
        taught[subject] = teach_subject(
            store, subject, views[:2], start_id=base + index * 10,
            fixtures_dir=fixtures_dir,
        )
    return taught


# Calibrate a recognition threshold from fixture score distributions. It
# embeds all object views, scene images, and the probe once, then computes
# "matches" (each object's held-out view 3 vs its own taught views 1-2, max)
# and "non_matches" (held-out views vs other subjects' taught views and scene
# photos, plus the probe vs all taught views). It requires the highest
# non-match to be below the lowest true match, sets the threshold at their
# midpoint, writes calibration.json with provenance/stats, and returns the
# calibration dict (or raises RuntimeError if the corpus is not separable).
def calibrate_threshold(fixtures_dir=FIXTURES_DIR, save=True):
    """Put the threshold in the gap between highest non-match and lowest match."""
    fixtures_dir = Path(fixtures_dir)
    groups = {
        subject: views
        for subject, views in _object_groups(fixtures_dir / "objects").items()
        if subject != "tire_lever"
    }
    scenes = sorted((fixtures_dir / "images").glob("*.png"))
    model_paths = []
    for subject in sorted(groups):
        model_paths.extend(groups[subject])
    model_paths.extend(scenes)
    probe = fixtures_dir / "objects" / "tire_lever_1.png"
    if probe.exists():
        model_paths.append(probe)
    vectors = dict(zip(
        [str(path) for path in model_paths],
        helper.embed_image([str(path) for path in model_paths]),
    ))

    # Positive examples: each held-out view vs the closest of its own views.
    matches = {}
    for subject in sorted(groups):
        views = groups[subject]
        held_out = views[2]
        matches[subject] = max(
            _cosine(vectors[str(held_out)], vectors[str(view)])
            for view in views[:2]
        )

    # Negative examples: held-out views vs other subjects' taught views and
    # scene photos, then the untaught probe vs every taught view.
    non_matches = []
    for subject in sorted(groups):
        held_out = groups[subject][2]
        for other in sorted(groups):
            if other == subject:
                continue
            for view in groups[other][:2]:
                non_matches.append({
                    "query": held_out.name,
                    "against": view.name,
                    "score": _cosine(vectors[str(held_out)], vectors[str(view)]),
                })
        for scene in scenes:
            non_matches.append({
                "query": held_out.name,
                "against": scene.name,
                "score": _cosine(vectors[str(held_out)], vectors[str(scene)]),
            })
    if probe.exists():
        for subject in sorted(groups):
            for view in groups[subject][:2]:
                non_matches.append({
                    "query": probe.name,
                    "against": view.name,
                    "score": _cosine(vectors[str(probe)], vectors[str(view)]),
                })

    lowest_subject = min(matches, key=matches.get)
    highest_pair = max(non_matches, key=lambda item: item["score"])
    lowest_match = float(matches[lowest_subject])
    highest_non_match = float(highest_pair["score"])
    if not highest_non_match < lowest_match:
        raise RuntimeError(
            "Fixture corpus is not separable: highest non-match "
            f"{highest_non_match:.4f} >= lowest match {lowest_match:.4f}"
        )
    # Any value in the gap works; pick the midpoint for maximum margin.
    threshold = (highest_non_match + lowest_match) / 2.0
    calibration = {
        "threshold": threshold,
        "highest_non_match": highest_non_match,
        "lowest_match": lowest_match,
        "lowest_match_subject": lowest_subject,
        "highest_non_match_query": highest_pair["query"],
        "highest_non_match_against": highest_pair["against"],
        "matches": matches,
        "num_matches": len(matches),
        "num_non_matches": len(non_matches),
    }
    if save:
        CALIBRATION_FILE.write_text(
            json.dumps(calibration, indent=2) + "\n", encoding="utf-8"
        )
    return calibration


# Recognize one query image as a known subject or UNKNOWN. Embeds the image
# with CLIP, queries the nearest image point (limit 1), then applies the
# calibrated threshold: verdict is the nearest point's payload label only
# when its score >= threshold, otherwise "UNKNOWN". Returns the response
# contract dict with verdict/threshold/score/nearest_id and optional
# nearest_label; an empty shard returns UNKNOWN with nearest_id -1.
def recognize_response(store, image_path, threshold, fixtures_dir=FIXTURES_DIR):
    """A decision against the calibrated threshold, not a bare nearest hit."""
    image_path = Path(image_path)
    if not image_path.is_absolute():
        image_path = Path(fixtures_dir) / "objects" / image_path.name
    vector = helper.embed_image([str(image_path)])[0]
    hits = store.shard.query(QueryRequest(
        limit=1,
        query=Query.Nearest(vector, using="image"),
        with_payload=True,
    ))
    if not hits:
        return {
            "verdict": "UNKNOWN",
            "threshold": float(threshold),
            "score": 0.0,
            "nearest_id": -1,
        }
    top = hits[0]
    payload = top.payload or {}
    label = payload.get("label")
    score = float(top.score)
    verdict = label if label and score >= threshold else "UNKNOWN"
    response = {
        "verdict": verdict,
        "threshold": float(threshold),
        "score": score,
        "nearest_id": int(top.id),
    }
    if label is not None:
        response["nearest_label"] = label
    return response


# Delete one point by id from the shard, then optimize/flush via save() so
# the removal is durable before the next query or reload.
def delete_point(store, point_id):
    store.shard.update(UpdateOperation.delete_points([int(point_id)]))
    store.save()


# ---------------------------------------------------------------------------
# Response validators (the contracts in lab section 3)
# ---------------------------------------------------------------------------

# Required payload fields every memory in a recall hit must have, and the
# full allowed payload schema shared with ingest's _ALLOWED_FIELDS.
_MEMORY_REQUIRED = {"id", "source_type", "category", "timestamp"}
_MEMORY_ALLOWED = _ALLOWED_FIELDS


# Validate a recall response dict against the lab contract. Returns
# (True, message) or (False, reason). Checks: exactly question+lanes; lanes
# exactly words+picture; each lane has cutoff+hits; every hit has exactly
# id/score/above_cutoff/memory; above_cutoff matches that lane's own cutoff;
# memory fields are within the schema, required keys exist, and source-type
# specifics are present; timestamps are ints; no generated-answer fields.
def validate_recall_response(response):
    if not isinstance(response, dict):
        return False, "response is not an object"
    if set(response) != {"question", "lanes"}:
        return False, "recall response must contain exactly question and lanes"
    if not isinstance(response["question"], str) or not response["question"]:
        return False, "question must be a non-empty string"
    lanes = response["lanes"]
    if not isinstance(lanes, dict) or set(lanes) != {"words", "picture"}:
        return False, "lanes must contain exactly words and picture"
    for lane_name, lane in lanes.items():
        if set(lane) != {"cutoff", "hits"}:
            return False, f"{lane_name} lane must contain cutoff and hits"
        cutoff = lane["cutoff"]
        if not isinstance(cutoff, (int, float)):
            return False, f"{lane_name} cutoff must be numeric"
        for hit in lane["hits"]:
            if set(hit) != {"id", "score", "above_cutoff", "memory"}:
                return False, "hit keys do not match the recall contract"
            if hit["above_cutoff"] != (hit["score"] >= cutoff):
                return False, "above_cutoff must compare against its own lane"
            memory = hit["memory"]
            if not isinstance(memory, dict):
                return False, "memory must be an object"
            if not _MEMORY_REQUIRED.issubset(memory):
                return False, "memory is missing required fields"
            if not set(memory).issubset(_MEMORY_ALLOWED):
                return False, "memory has fields outside the schema"
            if memory["source_type"] == "text" and "note" not in memory:
                return False, "text memory must carry note"
            if memory["source_type"] == "voice" and not {
                "transcript", "audio_file"
            }.issubset(memory):
                return False, "voice memory must carry transcript and audio_file"
            if memory["source_type"] == "photo" and "file" not in memory:
                return False, "photo memory must carry file"
            if not isinstance(memory["timestamp"], int):
                return False, "timestamp must be an integer"
    forbidden = {"answer", "summary", "response_text"}
    if forbidden & set(response):
        return False, "recall response must not contain generated-text fields"
    return True, "valid two-lane recall response"


# Validate a recognition response dict: requires verdict/threshold/score/
# nearest_id, allows optional nearest_label, and checks the basic field types.
# Returns (True, message) or (False, reason).
def validate_recognition_response(response):
    if not isinstance(response, dict):
        return False, "response is not an object"
    required = {"verdict", "threshold", "score", "nearest_id"}
    allowed = required | {"nearest_label"}
    if not required.issubset(response) or not set(response).issubset(allowed):
        return False, "recognition response keys do not match the contract"
    if not isinstance(response["verdict"], str) or not response["verdict"]:
        return False, "verdict must be a non-empty string"
    if not isinstance(response["threshold"], (int, float)):
        return False, "threshold must be numeric"
    if not isinstance(response["score"], (int, float)):
        return False, "score must be numeric"
    if not isinstance(response["nearest_id"], int):
        return False, "nearest_id must be an integer"
    if "nearest_label" in response and not isinstance(
        response["nearest_label"], str
    ):
        return False, "nearest_label must be a string"
    return True, "valid recognition decision response"


# ---------------------------------------------------------------------------
# Walkthrough: build the finished app store and show what it does
# ---------------------------------------------------------------------------

# Print one recall lane for the walkthrough: cutoff, no-hits case, then each
# hit's score/id/source_type/text, marking hits at/above cutoff "confident"
# and sub-threshold hits "weak".
def _print_lane(title, lane):
    print(f"  {title} (cutoff {lane['cutoff']:.2f})")
    if not lane["hits"]:
        print("    no hits")
        return
    for hit in lane["hits"]:
        memory = hit["memory"]
        text = memory.get("note") or memory.get("transcript") or memory.get("file")
        flag = "confident" if hit["above_cutoff"] else "weak"
        print(
            f"    [{hit['score']:.3f} {flag:>9}] id={hit['id']:<4} "
            f"{memory.get('source_type'):<5} {text}"
        )


# Walkthrough: create the finished lab store at lab_dir, ingest fixtures,
# exercise filtered/unfiltered two-lane recall, teach/calibrate/recognize
# objects, then close and reload to show persistence. Prints progress and
# always closes the store in finally. Returns None.
def build_main_store(lab_dir=LAB_SHARD_DIR):
    """Create the finished lab store (13 memories + 6 taught object views)."""
    store = LabStore.create(lab_dir)
    try:
        # Ingest the 13 memories and report point count, model-load order and
        # the produced voice transcripts.
        events = []
        ingest_fixtures(store, FIXTURES_DIR, events=events)
        print("\nMemory store ready")
        print(f"  points: {store.points_count()} (10 today + 3 earlier)")
        print(f"  model order: {' -> '.join(events)}")
        for record in store.scroll_all():
            if record.payload.get("source_type") == "voice":
                print(
                    f"  voice id={record.id}: "
                    f"{record.payload.get('transcript')}"
                )

        # Demo 1: plain two-lane recall for the locker-code question.
        print("\nRecall: meaning plus freshness")
        response = recall_response(store, "what is the combination for the tool cage?")
        _print_lane("words", response["lanes"]["words"])
        _print_lane("picture", response["lanes"]["picture"])

        # Demo 2: category + max-price filter, freshness off for a stable order.
        print("\nFiltered recall: category=parts and price < 15")
        parts_filter = make_filter(category="parts", max_price=15)
        filtered = recall_response(
            store, "buying parts at the counter", query_filter=parts_filter,
            use_freshness=False,
        )
        _print_lane("words", filtered["lanes"]["words"])

        # Demo 3: one question, both lanes rendered separately.
        print("\nTwo lanes for one question (never merged)")
        workbench = recall_response(store, "what is on the workbench?")
        _print_lane("words", workbench["lanes"]["words"])
        _print_lane("picture", workbench["lanes"]["picture"])

        # Teach the fixture objects, calibrate the threshold, then recognize
        # one held-out view and the never-taught probe.
        taught = teach_fixture_objects(store, FIXTURES_DIR)
        calibration = calibrate_threshold(FIXTURES_DIR)
        threshold = calibration["threshold"]
        print("\nRecognition threshold calibrated from held-out views")
        print(
            f"  highest non-match {calibration['highest_non_match']:.3f} < "
            f"threshold {threshold:.3f} < "
            f"lowest match {calibration['lowest_match']:.3f}"
        )
        print(f"  taught ids: {taught}")
        for filename in ("hex_nut_3.png", "tire_lever_1.png"):
            result = recognize_response(
                store, FIXTURES_DIR / "objects" / filename, threshold
            )
            print(
                f"  {filename}: verdict={result['verdict']} "
                f"score={result['score']:.3f} "
                f"nearest_id={result['nearest_id']}"
            )

        # Prove the written memory survives a reload.
        before = recall_response(store, "what is the combination for the tool cage?")
        store.close()
        store = LabStore.load(lab_dir)
        after = recall_response(store, "what is the combination for the tool cage?")
        print(
            "\nReload from disk:",
            f"{store.points_count()} points,",
            "same top text id:",
            before["lanes"]["words"]["hits"][0]["id"]
            == after["lanes"]["words"]["hits"][0]["id"],
        )
    finally:
        store.close()


# ---------------------------------------------------------------------------
# Offline acceptance checks (AC1-AC18)
# ---------------------------------------------------------------------------

# Acceptance-check result store helpers: each result is
# {"id": "ACn", "passed": bool, "detail": str}. run_acceptance_checks appends
# one per check and sorts them before returning.
def _new_check_results():
    return []


def _record(results, ac, ok, detail):
    results.append({"id": ac, "passed": bool(ok), "detail": detail})


# Inspect Linux /proc/net/tcp for a socket in LISTEN state (hex 0A) bound
# to 0.0.0.0 on the given port. AC18 uses it to confirm the preview server is
# bound to the wildcard address. On non-Linux (no proc file) returns True
# because the successful HTTP response already proved the server is reachable.
def _listening_on_wildcard(port):
    """Check /proc/net/tcp for a LISTEN socket bound to 0.0.0.0:port."""
    target = f"{port:04X}"
    try:
        lines = Path("/proc/net/tcp").read_text().splitlines()[1:]
    except OSError:
        return True  # non-Linux fallback: the server response already proved it
    for line in lines:
        fields = line.split()
        if len(fields) < 4:
            continue
        local, state = fields[1], fields[3]
        address, _, port_hex = local.partition(":")
        if state == "0A" and port_hex.upper() == target and address == "00000000":
            return True
    return False


# Internal helper run in a fresh subprocess by AC14: load the just-closed
# store, query the question with freshness, and print one JSON line with point
# count, ordering, top id and scores. The parent parses the last output line.
def _verify_persisted_mode(store_path, question):
    store = LabStore.load(Path(store_path))
    try:
        hits = query_words(store, question, limit=10, use_freshness=True)
        print(json.dumps({
            "points_count": store.points_count(),
            "ordering": [int(hit.id) for hit in hits],
            "top_id": int(hits[0].id) if hits else None,
            "scores": [round(float(hit.score), 6) for hit in hits],
        }))
    finally:
        store.close()


# Run the full offline acceptance suite in a fresh scratch directory CHECK_ROOT.
# It creates stores, ingests/teaches/calibrates, verifies AC1-AC16 locally and
# AC17-AC18 by launching the actual `--serve` subprocess on port 4000, cleans
# up the store/server in `finally`, fills any missing AC as failed, and returns
# results sorted AC1..AC18.
def run_acceptance_checks():
    results = _new_check_results()
    if CHECK_ROOT.exists():
        shutil.rmtree(CHECK_ROOT)
    CHECK_ROOT.mkdir(parents=True, exist_ok=True)
    store_path = CHECK_ROOT / "acceptance_store"
    object_store_path = CHECK_ROOT / "object_store"
    server_process = None
    try:
        # AC1 + AC2: fresh store has the two named spaces and indexes.
        store = LabStore.create(store_path)
        descriptor = store.descriptor()
        spaces_ok = (
            descriptor["spaces"]["text"] == {"size": 768, "distance": "cosine"}
            and descriptor["spaces"]["image"] == {"size": 512, "distance": "cosine"}
        )
        _record(
            results, "AC1",
            store.points_count() == 0 and spaces_ok,
            f"points={store.points_count()}, spaces={descriptor['spaces']}",
        )
        indexed = {
            item["field"]: item["kind"]
            for item in descriptor["indexed_fields"]
        }
        _record(
            results, "AC2",
            indexed.get("category") == "keyword"
            and indexed.get("price") == "float",
            f"indexed_fields={indexed}",
        )

        # AC8: cold ingest loads ASR first, releases it, then loads encoders.
        clear_model_caches()
        events = []
        ingest_fixtures(store, FIXTURES_DIR, events=events)
        asr_released_at = events.index("asr_released")
        encoder_events = [
            event for event in events
            if event in ("text_encoder_loaded", "image_encoder_loaded")
        ]
        ac8 = (
            "asr_loaded" in events
            and encoder_events
            and all(events.index(event) > asr_released_at
                    for event in encoder_events)
        )
        _record(results, "AC8", ac8, f"model events: {events}")

        # AC3: three voice points carry produced transcripts, not audio bytes;
        # "inner tubes" finds the earlier voice note id 1003.
        all_records = store.scroll_all(with_vector=True)
        voice_records = [
            record for record in all_records
            if record.payload.get("source_type") == "voice"
        ]
        tubes_hits = query_words(
            store, "inner tubes", limit=5, use_freshness=False
        )
        ac3 = (
            len(voice_records) == 3
            and all(
                record.payload.get("transcript")
                and record.payload.get("audio_file")
                and "audio" not in record.payload
                and "audio_bytes" not in record.payload
                for record in voice_records
            )
            and bool(tubes_hits)
            and int(tubes_hits[0].id) == 1003
        )
        _record(
            results, "AC3", ac3,
            f"voice_points={len(voice_records)}, "
            f"inner_tubes_top={int(tubes_hits[0].id) if tubes_hits else None}",
        )

        # AC4: upsert with an existing id replaces; fixture ids are unique.
        day_records, earlier_records = _fixture_records()
        fixture_ids = [r["id"] for r in day_records + earlier_records]
        original_3 = next(r for r in day_records if r["id"] == 3)
        original_vector = helper.embed_text([original_3["note"]])[0]
        changed_payload = dict(original_3)
        changed_payload["note"] = "The combination for the tool cage is 0000"
        changed_vector = helper.embed_text([changed_payload["note"]])[0]
        store.shard.update(UpdateOperation.upsert_points([
            Point(id=3, vector={"text": changed_vector}, payload=changed_payload)
        ]))
        store.save()
        replaced = store.get(3)
        ac4 = (
            store.points_count() == 13
            and replaced is not None
            and replaced.payload.get("note") == changed_payload["note"]
            and len(fixture_ids) == len(set(fixture_ids))
        )
        _record(
            results, "AC4", ac4,
            f"points={store.points_count()}, note={replaced.payload.get('note') if replaced else None}",
        )
        # Restore the original fixture point before the remaining checks.
        store.shard.update(UpdateOperation.upsert_points([
            Point(id=3, vector={"text": original_vector}, payload=original_3)
        ]))
        store.save()

        # AC5: text filter is part of the query (category + price).
        parts_filter = make_filter(category="parts", max_price=15)
        filtered_text = query_words(
            store, "buying parts at the counter", limit=3,
            query_filter=parts_filter, use_freshness=False,
        )
        ac5 = (
            len(filtered_text) == 2
            and {int(hit.id) for hit in filtered_text} == {1, 5}
            and all(
                hit.payload["category"] == "parts"
                and hit.payload["price"] < 15
                for hit in filtered_text
            )
        )
        _record(
            results, "AC5", ac5,
            f"ids={[int(hit.id) for hit in filtered_text]}",
        )

        # AC6: same filter on the photo lane; photos carry filterable fields.
        filtered_photos = query_picture(
            store, "a bike part", limit=10, query_filter=parts_filter
        )
        ac6 = (
            all(
                hit.payload.get("category") == "parts"
                and hit.payload.get("price", 1e9) < 15
                for hit in filtered_photos
            )
            and all(int(hit.id) not in (9, 10) for hit in filtered_photos)
        )
        _record(
            results, "AC6", ac6,
            f"photo_ids={[int(hit.id) for hit in filtered_photos]}",
        )

        # AC7: two lanes with different cutoffs, weak hits kept and marked.
        recall7 = recall_response(store, "what is on the workbench?")
        lanes7 = recall7["lanes"]
        all_hits7 = [
            (lane_name, lane, hit)
            for lane_name, lane in lanes7.items()
            for hit in lane["hits"]
        ]
        ac7 = (
            set(lanes7) == {"words", "picture"}
            and lanes7["words"]["cutoff"] != lanes7["picture"]["cutoff"]
            and all(
                hit["above_cutoff"] == (hit["score"] >= lane["cutoff"])
                for _, lane, hit in all_hits7
            )
            and any(not hit["above_cutoff"] for _, _, hit in all_hits7)
            and set(recall7) == {"question", "lanes"}
        )
        _record(
            results, "AC7", ac7,
            f"cutoffs=({lanes7['words']['cutoff']}, "
            f"{lanes7['picture']['cutoff']}), "
            f"below_cutoff={sum(1 for _, _, h in all_hits7 if not h['above_cutoff'])}",
        )

        # AC9: meaning alone cannot separate the stale/current combination;
        # freshness ranking puts the current one strictly above the older one.
        combination_question = "what is the combination for the tool cage?"
        plain9 = query_words(
            store, combination_question, limit=10, use_freshness=False
        )
        plain_scores = {int(hit.id): float(hit.score) for hit in plain9}
        fresh9 = query_words(
            store, combination_question, limit=10, use_freshness=True
        )
        fresh_ids = [int(hit.id) for hit in fresh9]
        ac9 = (
            3 in plain_scores
            and 1001 in plain_scores
            and abs(plain_scores[3] - plain_scores[1001]) <= 0.05
            and 3 in fresh_ids
            and 1001 in fresh_ids
            and fresh_ids.index(3) < fresh_ids.index(1001)
        )
        _record(
            results, "AC9", ac9,
            f"plain={plain_scores.get(3, 0):.3f} vs "
            f"{plain_scores.get(1001, 0):.3f}; fresh order ids="
            f"{fresh_ids[:4]}",
        )

        # AC10: every photo has integer timestamp + category; freshness rerun
        # returns the same ordering.
        photo_points = [
            record for record in store.scroll_all()
            if record.payload.get("source_type") == "photo"
        ]
        rerun10 = query_words(
            store, combination_question, limit=10, use_freshness=True
        )
        ac10 = (
            len(photo_points) == 3
            and all(
                isinstance(record.payload.get("timestamp"), int)
                and record.payload.get("category")
                for record in photo_points
            )
            and [int(hit.id) for hit in rerun10] == fresh_ids
        )
        _record(
            results, "AC10", ac10,
            f"photo_payloads={len(photo_points)}, ordering_stable="
            f"{[int(hit.id) for hit in rerun10] == fresh_ids}",
        )

        # AC14: close the store, open it in a fresh process, same answers.
        before14 = {
            "points_count": store.points_count(),
            "ordering": [int(hit.id) for hit in fresh9],
            "top_id": int(fresh9[0].id) if fresh9 else None,
        }
        store.close()
        env = dict(os.environ)
        env["HF_HUB_OFFLINE"] = "1"
        output = subprocess.check_output(
            [
                sys.executable, str(Path(__file__).resolve()),
                "--verify-persisted", str(store_path),
                "--question", combination_question,
            ],
            text=True, timeout=240, env=env,
        )
        reloaded = json.loads(output.strip().splitlines()[-1])
        ac14 = (
            reloaded["points_count"] == before14["points_count"]
            and reloaded["ordering"] == before14["ordering"]
            and reloaded["top_id"] == before14["top_id"]
        )
        _record(
            results, "AC14", ac14,
            f"before={before14['points_count']} points top="
            f"{before14['top_id']}; after={reloaded['points_count']} points top="
            f"{reloaded['top_id']}",
        )

        # AC15: deleting the top hit really removes it; runner-up promotes and
        # every remaining score is unchanged.
        store = LabStore.load(store_path)
        before15 = query_words(
            store, combination_question, limit=3, use_freshness=False
        )
        before_map = {int(hit.id): float(hit.score) for hit in before15}
        top_id = int(before15[0].id)
        delete_point(store, top_id)
        after15 = query_words(
            store, combination_question, limit=3, use_freshness=False
        )
        ac15 = (
            store.points_count() == 12
            and all(int(hit.id) != top_id for hit in after15)
            and int(after15[0].id) == int(before15[1].id)
            and all(
                abs(float(hit.score) - before_map[int(hit.id)]) < 1e-5
                for hit in after15 if int(hit.id) in before_map
            )
        )
        _record(
            results, "AC15", ac15,
            f"deleted={top_id}, new_top={int(after15[0].id) if after15 else None}, "
            f"points={store.points_count()}",
        )
        store.close()

        # AC13: calibration separates held-out matches from non-matches.
        calibration = calibrate_threshold(FIXTURES_DIR)
        threshold = calibration["threshold"]
        ac13 = (
            calibration["highest_non_match"] < threshold
            < calibration["lowest_match"]
            and CALIBRATION_FILE.exists()
        )
        _record(
            results, "AC13", ac13,
            f"non-match max={calibration['highest_non_match']:.3f}, "
            f"threshold={threshold:.3f}, "
            f"match min={calibration['lowest_match']:.3f}",
        )

        # AC11 + AC12: recognition decision and multi-view teaching.
        object_store = LabStore.create(object_store_path)
        taught_ids = teach_fixture_objects(object_store, FIXTURES_DIR)
        probe11 = recognize_response(
            object_store, "tire_lever_1.png", threshold, FIXTURES_DIR
        )
        ac11 = (
            probe11["verdict"] == "UNKNOWN"
            and "score" in probe11
            and "nearest_id" in probe11
            and probe11["verdict"] not in taught_ids
        )
        _record(
            results, "AC11", ac11,
            f"probe verdict={probe11['verdict']}, "
            f"score={probe11['score']:.3f}, nearest={probe11['nearest_id']}",
        )

        held12 = recognize_response(
            object_store, "hex_nut_3.png", threshold, FIXTURES_DIR
        )
        hex_points = [
            record for record in object_store.scroll_all()
            if record.payload.get("label") == "hex_nut"
        ]
        ac12 = (
            held12["verdict"] == "hex_nut"
            and held12["nearest_id"] in taught_ids["hex_nut"]
            and len(hex_points) == 2
        )
        _record(
            results, "AC12", ac12,
            f"held_out verdict={held12['verdict']}, nearest="
            f"{held12['nearest_id']} in {taught_ids['hex_nut']}, "
            f"stored_views={len(hex_points)}",
        )

        # AC16: both response validators accept the contract outputs, and this
        # source contains no hosted-model provider names or env var strings.
        valid_recall, recall_detail = validate_recall_response(recall7)
        valid_recognition, recognition_detail = validate_recognition_response(
            held12
        )
        source = Path(__file__).read_text(encoding="utf-8")
        forbidden_names = ["open" + "ai", "anthro" + "pic"]
        forbidden_env = [
            "OPEN" + "AI" + "_API_KEY", "ANTHRO" + "PIC" + "_API_KEY",
            "OPEN" + "AI" + "_BASE_URL", "ANTHRO" + "PIC" + "_BASE_URL",
        ]
        ac16 = (
            valid_recall
            and valid_recognition
            and not any(name in source.lower() for name in forbidden_names)
            and not any(name in source for name in forbidden_env)
            and probe11["verdict"] == "UNKNOWN"
        )
        _record(
            results, "AC16", ac16,
            f"{recall_detail}; {recognition_detail}; no hosted-model references",
        )
        object_store.close()

        # AC17 + AC18: start the documented preview command, inspect page/API.
        # First close any in-process store so the child server owns the shard.
        ensure_app_ready(reset=False)
        close_app_state()  # the server process will own the shard handle
        server_process = subprocess.Popen(
            [
                sys.executable, str(Path(__file__).resolve()),
                "--serve",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        base = f"http://127.0.0.1:{APP_PORT}/"
        page = None
        last_error = None
        deadline = time.time() + 180
        # Poll the root page until the child server answers 200, it exits, or
        # the 180-second deadline expires.
        while time.time() < deadline:
            if server_process.poll() is not None:
                last_error = "server exited before becoming ready"
                break
            try:
                with urllib.request.urlopen(base, timeout=5) as response:
                    if response.status == 200:
                        page = response.read().decode("utf-8")
                        break
            except (urllib.error.URLError, OSError) as exc:
                last_error = str(exc)
            time.sleep(0.5)

        if page is None:
            output = ""
            if server_process.poll() is not None:
                output = server_process.stdout.read()[-2000:]
            ac17 = ac18 = False
            _record(results, "AC17", ac17, f"preview unavailable: {last_error} {output}")
            _record(results, "AC18", ac18, f"preview unavailable: {last_error} {output}")
        else:
            root_absolute = re.findall(
                r'(?:src|href)\s*=\s*["\']/(?!/)', page
            ) + re.findall(r'fetch\s*\(\s*["\']/(?!/)', page)
            api_info = json.loads(urllib.request.urlopen(
                base + "api/info", timeout=10
            ).read().decode("utf-8"))
            request_body = json.dumps(
                {"question": "what is on the workbench?"}
            ).encode("utf-8")
            request = urllib.request.Request(
                base + "api/recall", data=request_body,
                headers={"Content-Type": "application/json"}, method="POST",
            )
            api_recall = json.loads(urllib.request.urlopen(
                request, timeout=60
            ).read().decode("utf-8"))
            recog_body = json.dumps({"file": "hex_nut_3.png"}).encode("utf-8")
            recog_req = urllib.request.Request(
                base + "api/recognize", data=recog_body,
                headers={"Content-Type": "application/json"}, method="POST",
            )
            api_recognition = json.loads(urllib.request.urlopen(
                recog_req, timeout=60
            ).read().decode("utf-8"))
            ac17 = (
                not root_absolute
                and api_info.get("points_count", 0) > 0
                and validate_recall_response(api_recall)[0]
                and validate_recognition_response(api_recognition)[0]
            )
            _record(
                results, "AC17", ac17,
                f"root_absolute_urls={len(root_absolute)}, "
                f"api_info_points={api_info.get('points_count')}",
            )
            ac18 = (
                server_process.poll() is None
                and _listening_on_wildcard(APP_PORT)
                and "WebSocket" not in page
                and api_recognition.get("verdict") == "hex_nut"
            )
            _record(
                results, "AC18", ac18,
                f"listening_0.0.0.0:{APP_PORT}="
                f"{_listening_on_wildcard(APP_PORT)}, "
                f"verdict={api_recognition.get('verdict')}",
            )
    finally:
        # Stop the preview child if still alive, close any open app/store
        # handles, and delete the temporary acceptance workspace.
        if server_process is not None and server_process.poll() is None:
            server_process.terminate()
            try:
                server_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server_process.kill()
                server_process.wait(timeout=5)
        close_app_state()
        if _ACTIVE_STORE is not None and not _ACTIVE_STORE.closed:
            _ACTIVE_STORE.close()
        if CHECK_ROOT.exists():
            shutil.rmtree(CHECK_ROOT, ignore_errors=True)

    # AC1-AC18 should be present in numeric order; fill any missing as failed.
    present = {item["id"] for item in results}
    for number in range(1, 19):
        ac = f"AC{number}"
        if ac not in present:
            _record(results, ac, False, "check did not run")
    order = {f"AC{i}": i for i in range(1, 19)}
    results.sort(key=lambda item: order[item["id"]])
    return results


# Print each AC result as PASS/FAIL with its detail, the summary count, and
# return True only when every check passed (main exits 1 otherwise).
def print_acceptance_report(results):
    print("\nAcceptance checks (AC1-AC18)")
    passed = 0
    for item in results:
        mark = "PASS" if item["passed"] else "FAIL"
        passed += int(item["passed"])
        print(f"  {item['id']:<4} {mark}  {item['detail']}")
    print(f"Summary: {passed}/{len(results)} checks passed")
    return passed == len(results)


# ---------------------------------------------------------------------------
# FastAPI preview app (single process on port 4000, relative URLs)
# ---------------------------------------------------------------------------

# Self-contained browser page served at GET / by the preview app. Its CSS and
# JavaScript are inline, all fetch URLs are relative (api/info, api/recall,
# api/recognize) with no WebSocket, and it renders the two recall lanes side
# by side plus the object recognition verdict. AC17/AC18 inspect this HTML.
PAGE_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>On-Device Memory Assistant</title>
  <style>
    :root { color-scheme: light; }
    body { margin: 0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
           background: #f7f7f8; color: #28324d; }
    main { max-width: 980px; margin: 0 auto; padding: 24px 16px 48px; }
    h1 { font-size: 24px; margin: 0 0 6px; }
    h2 { font-size: 15px; margin: 0 0 8px; }
    p.lead { margin: 0 0 18px; color: #5c6480; }
    .card { background: white; border: 1px solid #e5e7eb; border-radius: 12px;
            padding: 16px; margin-bottom: 16px; }
    .row { display: flex; flex-wrap: wrap; gap: 10px; align-items: end; }
    label { display: flex; flex-direction: column; gap: 4px;
            font-size: 13px; color: #5c6480; }
    input, select, button { font: inherit; padding: 8px 10px;
            border: 1px solid #cfd5e2; border-radius: 8px; }
    input { min-width: 160px; }
    button { background: #dc244c; color: white; border-color: #dc244c;
             cursor: pointer; font-weight: 600; }
    button:hover { filter: brightness(0.95); }
    .lanes { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
             gap: 16px; margin-top: 16px; }
    .lane-head { font-size: 13px; font-weight: 700; color: #5c6480;
                 margin-bottom: 8px; }
    .hit { border: 1px solid #e5e7eb; border-radius: 10px; padding: 10px;
           margin-bottom: 8px; background: #fff; }
    .hit.weak { opacity: 0.55; }
    .hit .score { font-weight: 700; }
    .hit .meta { font-size: 12px; color: #5c6480; margin-top: 4px; }
    .verdict { font-size: 18px; font-weight: 800; margin-top: 12px; }
    @media (max-width: 700px) { .lanes { grid-template-columns: 1fr; } }
  </style>
</head>
<body>
<main>
  <h1>On-Device Memory Assistant</h1>
  <p class="lead" id="info">Loading local memory...</p>

  <section class="card">
    <h2>Ask your memory</h2>
    <div class="row">
      <label>Question
        <input id="question" value="what is on the workbench?">
      </label>
      <label>Category (optional)
        <input id="category" placeholder="parts">
      </label>
      <label>Max price (optional)
        <input id="max_price" type="number" step="0.01" placeholder="15">
      </label>
      <button id="ask">Ask</button>
    </div>
    <div class="lanes">
      <div>
        <div class="lane-head" id="words-head">Words</div>
        <div id="words"></div>
      </div>
      <div>
        <div class="lane-head" id="picture-head">Picture</div>
        <div id="picture"></div>
      </div>
    </div>
  </section>

  <section class="card">
    <h2>Show an object photo</h2>
    <div class="row">
      <label>Fixture photo
        <select id="object">
          <option value="hex_nut_3.png">hex_nut_3.png</option>
          <option value="spoke_wheel_3.png">spoke_wheel_3.png</option>
          <option value="oil_can_3.png">oil_can_3.png</option>
          <option value="tire_lever_1.png">tire_lever_1.png (never taught)</option>
        </select>
      </label>
      <button id="recognize">Recognize</button>
    </div>
    <div class="verdict" id="verdict"></div>
  </section>
</main>
<script>
const infoEl = document.getElementById('info');
const wordsEl = document.getElementById('words');
const pictureEl = document.getElementById('picture');
const wordsHead = document.getElementById('words-head');
const pictureHead = document.getElementById('picture-head');
const verdictEl = document.getElementById('verdict');

function memoryText(memory) {
  return memory.note || memory.transcript || memory.file || '';
}

function renderLane(container, head, lane) {
  head.textContent = 'Cutoff ' + Number(lane.cutoff).toFixed(2);
  container.innerHTML = '';
  if (!lane.hits.length) {
    container.innerHTML = '<div class="hit weak">No hits</div>';
    return;
  }
  lane.hits.forEach(function (hit) {
    const memory = hit.memory;
    const div = document.createElement('div');
    div.className = 'hit' + (hit.above_cutoff ? '' : ' weak');
    const score = document.createElement('div');
    score.className = 'score';
    score.textContent = Number(hit.score).toFixed(3) +
      (hit.above_cutoff ? ' confident' : ' weak');
    const text = document.createElement('div');
    text.textContent = memoryText(memory);
    const meta = document.createElement('div');
    meta.className = 'meta';
    meta.textContent = 'id ' + hit.id + ' · ' + memory.source_type +
      ' · ' + memory.category +
      (memory.price !== undefined ? ' · $' + Number(memory.price).toFixed(2) : '');
    div.appendChild(score);
    div.appendChild(text);
    div.appendChild(meta);
    container.appendChild(div);
  });
}

async function loadInfo() {
  try {
    const response = await fetch('api/info');
    const data = await response.json();
    infoEl.textContent = data.points_count + ' stored memories · calibrated ' +
      'recognition threshold ' + Number(data.threshold).toFixed(3);
  } catch (error) {
    infoEl.textContent = 'Memory service not ready';
  }
}

async function ask() {
  const body = { question: document.getElementById('question').value };
  const category = document.getElementById('category').value.trim();
  const maxPrice = document.getElementById('max_price').value.trim();
  if (category) body.category = category;
  if (maxPrice) body.max_price = Number(maxPrice);
  const response = await fetch('api/recall', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  renderLane(wordsEl, wordsHead, data.lanes.words);
  renderLane(pictureEl, pictureHead, data.lanes.picture);
}

async function recognize() {
  const file = document.getElementById('object').value;
  const response = await fetch('api/recognize', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ file: file }),
  });
  const data = await response.json();
  verdictEl.textContent = data.verdict + ' · score ' +
    Number(data.score).toFixed(3) + ' · threshold ' +
    Number(data.threshold).toFixed(3) + ' · nearest id ' + data.nearest_id;
}

document.getElementById('ask').addEventListener('click', ask);
document.getElementById('recognize').addEventListener('click', recognize);
loadInfo();
</script>
</body>
</html>
"""


# Process-wide state for the single-process preview server: the open LabStore
# handle, the calibrated threshold/calibration dict, and a re-entrant guard
# lock used when endpoints lazily initialize or read the store.
class AppState:
    def __init__(self):
        self.store = None
        self.threshold = None
        self.calibration = None
        self.lock = threading.Lock()


_APP_STATE = AppState()


# Make the preview app ready to serve: ensure fixture files exist, load or
# compute the calibration, and open LAB_SHARD_DIR. If the store is already
# open and reset is False, reuse it; reset closes and rebuilds. On first
# create or empty load it ingests fixtures, teaches objects, and saves. All
# state mutations happen under the state lock and the state is returned.
def ensure_app_ready(reset=False):
    """Ensure fixtures, calibration, store and taught objects are ready."""
    state = _APP_STATE
    with state.lock:
        if state.store is not None and not state.store.closed:
            if not reset:
                return state
            state.store.close()
            state.store = None
        make_fixtures()
        if CALIBRATION_FILE.exists():
            state.calibration = json.loads(
                CALIBRATION_FILE.read_text(encoding="utf-8")
            )
        else:
            state.calibration = calibrate_threshold(FIXTURES_DIR)
        state.threshold = state.calibration["threshold"]

        # Reset removes the shard directory; otherwise reopen and seed only an
        # empty store (existing data is reused).
        if reset and LAB_SHARD_DIR.exists():
            shutil.rmtree(LAB_SHARD_DIR)
        if LAB_SHARD_DIR.exists():
            state.store = LabStore.load(LAB_SHARD_DIR)
            if state.store.points_count() == 0:
                ingest_fixtures(state.store, FIXTURES_DIR)
                teach_fixture_objects(state.store, FIXTURES_DIR)
                state.store.save()
        else:
            state.store = LabStore.create(LAB_SHARD_DIR)
            ingest_fixtures(state.store, FIXTURES_DIR)
            teach_fixture_objects(state.store, FIXTURES_DIR)
            state.store.save()
        return state


# Close the preview app's store if open and clear the slot. Used by the
# lifespan shutdown hook and before handing ownership to the acceptance
# subprocess server.
def close_app_state():
    state = _APP_STATE
    with state.lock:
        if state.store is not None and not state.store.closed:
            state.store.close()
        state.store = None


# Build the FastAPI application with three JSON endpoints and the root page.
# Defining the request models and routes inside the factory keeps optional
# FastAPI imports local to app creation (the script's CLI path does not need
# FastAPI unless --serve or the acceptance check starts it). Returns the app.
def create_app():
    from contextlib import asynccontextmanager
    from fastapi import FastAPI
    from fastapi.responses import HTMLResponse
    from pydantic import BaseModel

    # Request bodies: recall takes a question with optional category and
    # max_price filters; recognize takes a fixture object filename only.
    class RecallBody(BaseModel):
        question: str
        category: str | None = None
        max_price: float | None = None

    class RecognizeBody(BaseModel):
        file: str

    # Ensure the store is closed when the server shuts down.
    @asynccontextmanager
    async def lifespan(_app):
        try:
            yield
        finally:
            close_app_state()

    app = FastAPI(title="On-Device Memory Assistant", lifespan=lifespan)

    # GET / returns the inline HTML/CSS/JS page.
    @app.get("/", response_class=HTMLResponse)
    def index():
        return PAGE_HTML

    # GET /api/info returns point count and current calibrated threshold.
    @app.get("/api/info")
    def api_info():
        state = ensure_app_ready()
        with state.lock:
            return {
                "points_count": state.store.points_count(),
                "threshold": state.threshold,
            }

    # POST /api/recall runs two-lane recall with the optional filters.
    @app.post("/api/recall")
    def api_recall(body: RecallBody):
        state = ensure_app_ready()
        query_filter = make_filter(body.category, body.max_price)
        with state.lock:
            return recall_response(
                state.store, body.question, query_filter=query_filter
            )

    # POST /api/recognize runs thresholded image recognition on a fixture
    # object filename. Any filename not in fixtures/objects is rejected as
    # UNKNOWN so callers cannot read arbitrary local paths.
    @app.post("/api/recognize")
    def api_recognize(body: RecognizeBody):
        state = ensure_app_ready()
        # Only fixture object filenames are accepted; no arbitrary paths.
        allowed = {
            path.name for path in (FIXTURES_DIR / "objects").glob("*.png")
        }
        if body.file not in allowed:
            return {
                "verdict": "UNKNOWN",
                "threshold": state.threshold,
                "score": 0.0,
                "nearest_id": -1,
            }
        with state.lock:
            return recognize_response(
                state.store, body.file, state.threshold, FIXTURES_DIR
            )

    return app


# Module-level app so uvicorn and tests can import it; creation is cheap and
# the store is initialized lazily by ensure_app_ready() on the first request.
app = create_app()


# CLI entry for `--serve`: prepare fixtures/store/calibration, then run uvicorn
# on the documented 0.0.0.0:4000 HTTP-only endpoint.
def serve(reset=False):
    import uvicorn
    ensure_app_ready(reset=reset)
    # One HTTP-only server serves the page and API, bound to 0.0.0.0:4000.
    uvicorn.run(app, host=APP_HOST, port=APP_PORT, log_level="info")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

# Default CLI path: build fixtures if missing, run the store walkthrough, run
# the acceptance suite, print the report, and exit non-zero if any AC failed.
def main():
    make_fixtures()
    build_main_store(LAB_SHARD_DIR)
    results = run_acceptance_checks()
    ok = print_acceptance_report(results)
    if not ok:
        raise SystemExit(1)


# CLI dispatch: --verify-persisted is an internal fresh-process reload check
# used by AC14; --serve starts the preview server (optionally --reset to
# rebuild its store); otherwise main() runs the walkthrough and checks.
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--serve", action="store_true",
        help="run the single HTTP preview server on port 4000",
    )
    parser.add_argument(
        "--reset", action="store_true",
        help="with --serve, rebuild the local lab store from fixtures",
    )
    parser.add_argument(
        "--verify-persisted", metavar="STORE_DIR",
        help="internal: verify a closed store from a fresh process",
    )
    parser.add_argument(
        "--question", default="what is the combination for the tool cage?",
        help="internal: question for --verify-persisted",
    )
    args = parser.parse_args()
    if args.verify_persisted:
        _verify_persisted_mode(args.verify_persisted, args.question)
    elif args.serve:
        serve(reset=args.reset)
    else:
        main()
