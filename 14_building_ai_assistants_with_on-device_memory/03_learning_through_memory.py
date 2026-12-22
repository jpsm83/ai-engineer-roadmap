# L5: Learning Through Memory
#
# In this lab, you'll teach it an object from a few photos, test it on a view
# it hasn't seen before, calibrate a recognition threshold, and combine meaning
# with recency to surface the right memories, all offline.

import base64
import os
import re
from html import unescape
from pathlib import Path

# Run from this script's folder so the tutorial's relative paths
# (object_shard/, assistant_shard/, ro_shared_data/) resolve the same way they
# do in the notebook.
os.chdir(Path(__file__).resolve().parent)


# Notebook display views carry HTML. Flatten one into terminal text: decode a
# single data-URI image to disk, replace multiple images with a placeholder,
# and turn table tags into tabs/newlines before stripping markup.
def _html_to_text(view):
    """Convert the notebook's HTML views into readable terminal output."""
    # IPython display objects store their markup on `.data`.
    markup = getattr(view, "data", None)
    if not markup:
        return str(view)

    # Replacement callback that saves one base64 data-URI image to a file.
    def save_image(match):
        header, data = match.group(1).split(",", 1)
        extension = "png" if "png" in header else "jpg"
        path = Path(f"retrieved_photo.{extension}")
        path.write_bytes(base64.b64decode(data))
        return f" [image saved to {path}] "

    # Keep one image as a saved file; collapse many images into placeholders.
    images = re.findall(r'<img[^>]+src="(data:image[^"]+)"[^>]*>', markup)
    if len(images) == 1:
        markup = re.sub(
            r'<img[^>]+src="(data:image[^"]+)"[^>]*>', save_image, markup
        )
    else:
        markup = re.sub(
            r'<img[^>]+src="data:image[^"]+"[^>]*>', " [photo] ", markup
        )
    # Table cell/row and block boundaries become tabs/newlines.
    markup = re.sub(r"</t[dh]>", "\t", markup)
    markup = re.sub(r"</tr>", "\n", markup)
    markup = re.sub(r"<br\s*/?>", "\n", markup)
    markup = re.sub(r"</div>|</figure>|</h[1-6]>|</p>", "\n", markup)
    # Strip remaining tags, decode entities, and tidy whitespace.
    text = unescape(re.sub(r"<[^>]+>", "", markup))
    lines = []
    for line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


# Local bubble for IPython's display: print HTML views as flattened text.
def display(view):
    """Print a notebook HTML view locally instead of rendering it in Jupyter."""
    print(_html_to_text(view))


# The notebook prints helper views automatically through IPython's display hook.
# Locally, route the helper's internal `show()` calls through the same renderer.
import helper

# Replace the helper's `show` with our renderer so helper views print locally.
helper.show = display

# Set up a memory store for objects
#
# Start by importing the helpers and creating a fresh memory store. This one
# only needs an image vector space, since you'll be teaching and recognizing
# objects from photos.

# The wildcard import supplies embed_image, recognize, seed_objects and the
# view builders; EdgeShard, Point and UpdateOperation are used directly below.
# Notebook: from helper import *
from helper import *  # noqa: E402,F403
from qdrant_edge import EdgeShard, Point, UpdateOperation  # noqa: E402

# new_shard creates an empty shard with one 512-d cosine "image" space.
object_shard = new_shard("./object_shard", image=512)


# Two small reusable functions will do most of the work here: `add_memory`
# stores a single point (an embedding plus its metadata), and `teach` calls it
# once per photo to add several views of the same object at once.

# add_memory builds a Point from an id, a dict of named vectors (e.g.
# {"image": vector}), and the payload, then upserts it into the shard.
def add_memory(shard, memory_id, vectors, payload):
    memory = Point(
        id=memory_id,
        vector=vectors,
        payload=payload,
    )
    shard.update(UpdateOperation.upsert_points([memory]))


# teach embeds every view path with CLIP, then stores each view as its own
# point sharing the same "label" and the path in "file". Consecutive ids start
# at start_id; optimize+flush persist the new points to disk.
def teach(shard, subject, view_paths, start_id):
    image_vectors = embed_image(view_paths)
    for i, (path, vector) in enumerate(zip(view_paths, image_vectors)):
        add_memory(
            shard,
            memory_id=start_id + i,
            vectors={"image": vector},
            payload={"label": subject, "file": path},
        )
    shard.optimize()
    shard.flush()


# Seed the store with a few unrelated objects first, for example, a bicycle,
# chess pieces, and a camera, so the assistant already has *something* stored
# before you teach it anything new.

# seed_objects writes three unrelated CLIP image points (ids 0-2) with label
# payloads so searches have some known objects to fall back to.
seed_objects(object_shard)


# Test, teach, test again
#
# The next few cells follow a simple loop: show the assistant something it
# hasn't learned, teach it, then show the same thing again and see whether
# recognition improves.
#
# Two images will be used to teach a new object, and a third, different view of
# the same object, will be used to test whether the assistant recognizes it
# afterward.

display(show_example_object())


# Optionally, upload your own photos here! Two to teach with, and one to test
# with. If you skip this, a rubber duck is used by default.
#
# Notebook: photo_uploader("teach")
# Notebook: photo_uploader("test")
# The upload boxes rely on Jupyter's Contents API, so locally we skip them and
# use the bundled rubber duck photos unless files are placed in my_photos/.
print("Using bundled rubber duck photos (Jupyter upload boxes skipped locally)")


# Show the test photo to the assistant before teaching it. Since it has never
# seen this object before, don't expect a correct answer. Watch instead for
# *what* it matches to. Retrieval always returns the closest memory it has,
# even when that memory isn't actually a good match.

# Note: this on-device engine only keeps one shard "open" at a time.
# Opening a second shard (e.g. assistant_shard, later in this notebook)
# silently invalidates any other shard still open in this process,
# using it afterward raises "Shard is not initialized".

# Fix: close the stale handle, then reload the shard from disk. Its
# data survives (seeded objects + anything taught) because the engine flushes on close.

# CAUTION: never re-run `new_shard(...)` to "fix" this. new_shard()
# wipes the directory and starts empty. Use EdgeShard.load(...) instead to recover without losing data.
# Closing releases the old handle; EdgeShard.load reopens the same on-disk
# shard without erasing its points. The try/except tolerates an already-closed
# handle on a re-run.
try:
    object_shard.close()
except Exception as e:
    print("close failed:", e)

object_shard = EdgeShard.load("./object_shard")

# object_photos("test") returns one held-out photo path (the bundled duck by
# default). recognize returns the nearest stored point; top_match carries
# .id, .score and .payload, and recognition_result renders it against the query.
test_photo = object_photos("test")
top_match = recognize(object_shard, test_photo)
display(recognition_result(test_photo, top_match))


# Now teach the assistant using the two reference photos, labeling them with a
# subject name. Behind the scenes, each photo is embedded and stored as its own
# point sharing that same label.

# Teach the assistant a new object using the photos you uploaded above, replace
# "rubber duck" (or the bundled rubber duck example if you skipped the upload).
# object_photos("teach") reads whatever's in the "Teach with these" box needs 2+
# photos, from different angles/places, of the SAME object.
# start_id=100 keeps these points clear of the seeded object ids 0-2.
SUBJECT = "rubber duck"
teach_photos = object_photos("teach")
teach(object_shard, SUBJECT, teach_photos, start_id=100)
display(show_taught_photos(teach_photos, SUBJECT))


# Show it the exact same test photo as before. This time, the closest memory
# should be one of the photos you just taught, with a noticeably higher
# similarity score than the earlier mismatch.

# Now test recognition against the "Test with this one" photo
# It should come back matching SUBJECT above, not "a bicycle".
top_match = recognize(object_shard, test_photo)
display(recognition_result(test_photo, top_match))


# Calibrate recognition
#
# A memory store will always return its closest match, no matter how weak
# (retrieval alone can't tell you whether that match is actually correct).
# Turning that into a real recognized-or-not decision requires a similarity
# threshold to compare the score against.
#
# To choose a sensible threshold, it helps to look at real score distributions
# rather than guess. Across a larger test set of 220 known non-matches and 6
# known matches, the lowest-scoring true match came in at 0.86 and the
# highest-scoring non-match came in at 0.74 — comfortably separated, with 0.80
# sitting right between them. Exactly where you set the threshold within that
# gap depends on how costly false positives and false negatives are for your
# use case.

# THRESHOLD sits between the highest non-match and lowest match scores;
# threshold_calibration plots those distributions with this value marked.
THRESHOLD = 0.80
threshold_calibration("./ro_shared_data/objects", "./ro_shared_data/images",
                      selected=THRESHOLD, current=(SUBJECT, top_match.score))

# recognize still returns the nearest hit and its score; recognition turns that
# into a known/unknown decision by comparing the score to THRESHOLD.
top_match = recognize(object_shard, test_photo)
is_known = top_match.score >= THRESHOLD
display(recognition_result(test_photo, top_match, is_known, threshold=THRESHOLD))


# Build the assistant's memory
#
# With recognition working, put everything together into one assistant: a fresh
# memory store that holds both text and image memories, seeded with a day's
# worth of notes and photos, plus the object you just taught.

# Opening this second shard replaces the single active handle in the process;
# object_shard is not used again after this point.
ASSISTANT_DIR = "./assistant_shard"
assistant_shard = new_shard(ASSISTANT_DIR, text=768, image=512)


# Load and store a day's worth of notes and photos into this new shard, the same
# way you did in the previous lesson.

# load_day_and_history returns (today's day memories, text+voice notes from
# today and earlier days, today's photos). store_day embeds notes with Nomic
# then photos with CLIP and upserts both into this one shard.
day, notes, photos = load_day_and_history()
store_day(assistant_shard, notes, photos)


# Now add the rubber duck memory into this same assistant shard. This time as a
# single point holding *both* an image vector and a text vector, along with a
# note about where it came from. Storing both together is what lets this one
# memory be found later by an image search, a text search, or either.

MY_NOTE = "Rubber duck for the bath, from the toy shop on Elm Street"

# One point can carry both vectors: CLIP embeds the photo into "image" and
# Nomic embeds the note into "text". Each embed helper returns a list, so [0]
# takes this single item's vector.
photo_vector = embed_image([teach_photos[0]])[0]
note_vector = embed_text([MY_NOTE])[0]

# add_memory upserts the dual-vector point under id 5000; save_shard then
# optimizes and flushes so it persists on disk.
add_memory(
    assistant_shard, memory_id=5000,
    vectors={"image": photo_vector, "text": note_vector},
    payload={"label": SUBJECT, "file": teach_photos[0], "note": MY_NOTE, },
)
save_shard(assistant_shard)

display(memory_receipt(assistant_shard, SUBJECT))


# Prefer recent memories
#
# Meaning alone isn't always enough. Ask about a gym locker code and you might
# get an older memory back ahead of a more recent one that actually holds the
# current code, pure similarity search has no sense of time.
#
# Try it: this question is designed to have two candidate answers from
# different dates. Notice which one search-by-meaning-alone ranks first and
# whether that's actually the one you'd want.

# text_search ranks only by Nomic similarity; no timestamp is consulted.
question = "what is my gym locker code?"

by_meaning = text_search(assistant_shard, question, limit=3)

display(results_table(
    by_meaning, "Meaning only",
    query=question, when=True, price=False,
))


# To fix this, add a **freshness weight**: a soft boost to more recent memories'
# scores, controlled by a half-life. Here a memory's freshness boost halves
# every 7 days, and `FRESHNESS_WEIGHT` caps how large that boost can ever get
# relative to the similarity score.

# LATEST_TIME anchors the decay at the newest stored memory; HALF_LIFE is in
# seconds so a timestamp one week older gets half the freshness bonus.
LATEST_TIME = max(m["timestamp"] for m in day)
HALF_LIFE = 7 * 24 * 60 * 60  # A memory is half as fresh a week later
FRESHNESS_WEIGHT = 0.2  # Maximum boost to the similarity score

# freshness_ranking returns a Qdrant Formula that adds the decayed timestamp
# bonus (up to FRESHNESS_WEIGHT) to each hit's own similarity `$score`.
ranking = freshness_ranking(LATEST_TIME, HALF_LIFE, FRESHNESS_WEIGHT)


# Run the same question again, now ranked by meaning *and* freshness. The more
# recent memory should jump to the top by a wide margin, freshness weighting
# doesn't replace similarity, it just breaks ties in favor of recency when
# meaning alone would leave things close.

# recent_text_search prefetches the 20 nearest text hits, then rescores them
# with `ranking` and returns the top `limit`.
by_freshness = recent_text_search(assistant_shard, question, ranking)

display(results_table(
    by_freshness, "Meaning + freshness",
    query=question, when=True, price=False,
))


# Ask your assistant
#
# Finally, close and reload the shard from disk, confirming everything you
# stored actually persisted, and ask it a handful of everyday questions,
# combining text search (with freshness) and image search for each one. No
# language model (LLM) is involved anywhere in this pipeline; every answer
# comes from pure retrieval over the memories you stored.

# Close flushes the shard to disk; EdgeShard.load reopens the same directory,
# proving the stored memories survive without being rebuilt.
assistant_shard.close()
assistant_shard = EdgeShard.load(ASSISTANT_DIR)

# Each question hits both lanes: recent_text_search returns the best text hit
# (already freshness-ranked), photo_search returns the best image hit. Both
# functions return lists, so [0] unwraps the single top result. The pairs are
# collected into (question, text_hit, photo_hit) rows for answers_table.
questions = ["what did I get at the toy shop?",
             "show me the bakery",
             "where did I have brunch",
             "what did the bike chain cost"]
answers = []
for question in questions:
    words = recent_text_search(assistant_shard, question, ranking, limit=1)[0]
    picture = photo_search(assistant_shard, question, limit=1)[0]
    answers.append((question, words, picture))
display(answers_table(answers, "./ro_shared_data/images"))


# Recap
#
# In this lab you taught your assistant to recognize a brand-new object from
# just two photos, calibrated a similarity threshold using real score
# distributions, and added recency weighting so newer memories can outrank
# older, equally-relevant ones. This same loop (teach, recognize, recall with
# freshness) is exactly what powers frame-by-frame object recognition on a
# physical robot; it's the same assistant code, just running continuously on
# live video instead of on a handful of stored photos.
