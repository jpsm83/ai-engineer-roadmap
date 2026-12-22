# L4: Building the Voice Assistant
#
# In this lab, you'll bring photos, voice notes, and text into one on-device
# memory, search it with typed or spoken questions, and add a new memory you
# can recall immediately.

import base64
import os
import re
from html import unescape
from pathlib import Path

# Run from this script's folder so the tutorial's relative paths
# (day_shard/, ro_shared_data/) resolve the same way they do in the notebook.
os.chdir(Path(__file__).resolve().parent)


# The notebook's display views are HTML; flatten one into terminal text for
# local runs. A single data-URI image is decoded and saved to disk, multiple
# images are replaced with a placeholder, and table tags become tabs/newlines.
def _html_to_text(view):
    """Convert the notebook's HTML views into readable terminal output."""
    # IPython display objects expose their HTML on `.data`; plain values fall
    # back to their string form.
    markup = getattr(view, "data", None)
    if not markup:
        return str(view)

    # Callback that base64-decodes one data-URI image into a local file and
    # returns the placeholder text to leave in its place.
    def save_image(match):
        header, data = match.group(1).split(",", 1)
        extension = "png" if "png" in header else "jpg"
        path = Path(f"retrieved_photo.{extension}")
        path.write_bytes(base64.b64decode(data))
        return f" [image saved to {path}] "

    # Save the only retrieved photo; when there are several, just note them.
    images = re.findall(r'<img[^>]+src="(data:image[^"]+)"[^>]*>', markup)
    if len(images) == 1:
        markup = re.sub(
            r'<img[^>]+src="(data:image[^"]+)"[^>]*>', save_image, markup
        )
    else:
        markup = re.sub(
            r'<img[^>]+src="data:image[^"]+"[^>]*>', " [photo] ", markup
        )
    # Turn table/row boundaries into whitespace before stripping remaining tags.
    markup = re.sub(r"</t[dh]>", "\t", markup)
    markup = re.sub(r"</tr>", "\n", markup)
    markup = re.sub(r"<br\s*/?>", "\n", markup)
    markup = re.sub(r"</div>|</figure>|</h[1-6]>|</p>", "\n", markup)
    # Strip markup, decode entities, and collapse runs of spaces per line.
    text = unescape(re.sub(r"<[^>]+>", "", markup))
    lines = []
    for line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


# Local replacement for IPython display: HTML views are flattened as above,
# while audio views (which carry a `.filename`) print a simple placeholder.
def display(view):
    """Print a notebook HTML/audio view locally instead of rendering in Jupyter."""
    filename = getattr(view, "filename", None)
    if filename is not None:
        print(f"[audio: {filename}]")
    else:
        print(_html_to_text(view))


# The notebook prints helper views automatically through IPython's display hook.
# Locally, route the helper's internal `show()` calls through the same renderer.
import helper

# Swap the helper's `show` function for our local renderer so every helper
# that displays a table or photo prints terminal output here.
helper.show = display

# Load a day's memories
#
# Start by importing the helper and loading a full day's worth of memories, a
# mix of photos, text notes, and voice notes captured throughout the day.
# Running the cell below prints a quick breakdown of how many memories of each
# type you're working with.

# The wildcard import brings in the embedding/search/store wrappers and view
# builders; Audio is used only to show which audio file a step refers to.
# Notebook: from helper import *
from helper import *  # noqa: E402,F403
from IPython.display import Audio  # noqa: E402

# load_memories returns the raw JSON records without source_type filtering.
memories = load_memories("./ro_shared_data/memories.json")
day_summary(memories)


# See the day at a glance
#
# Before searching anything, it helps to see what actually happened during the
# day. The photos below are the same images your assistant will later search
# over, and the notes underneath were written (or spoken) alongside them.

display(day_photos(memories, "./ro_shared_data/images"))

display(day_notes(memories))


# Some of the day's notes were captured as short voice memos rather than typed
# text. Here, a local Whisper model transcribes those audio files into text
# entirely on-device.
#
# Note: Only the resulting transcript gets stored as a memory, not the original
# audio, which is what lets a spoken note be searched later using exactly the
# same text-search pipeline as a typed one.

# transcribe runs the local Whisper model on one file and returns the text.
# transcribe_notes does the same for each voice memory, writing its
# "transcript" field in place, and returns only the voice-note records.
spoken = transcribe("./ro_shared_data/audio/question.wav")
voice = transcribe_notes(memories, "./ro_shared_data/audio")

first = voice[0]
print("Transcript:", first["transcript"])
print(len(voice), "voice notes transcribed on-device")

# Audio(...) is a notebook player; local display() prints its filename instead.
display(Audio(f"./ro_shared_data/audio/{first['audio_file']}"))


# Store the day
#
# Now that everything is loaded, put it all into a single memory store the same
# way you did in the previous lesson (l3): create a shard, then embed and
# upsert each memory with its `source_type` (text, voice, or photo) attached as
# metadata.

# new_shard wraps fresh_start + EdgeShard.create with one named vector space
# per size argument; here "text" is 768-d and "image" is 512-d, both cosine.
shard = new_shard("./day_shard", text=768, image=512)

# Note: Text notes and voice-note transcripts are stored the same way.

# Select text and voice records, then store_notes embeds each one with Nomic
# (using `note` for text and `transcript` for voice) and upserts it into the
# "text" space.
texts = [m for m in memories if m["source_type"] in ("text", "voice")]
store_notes(shard, texts)

# Note: Photos are stored separately, into the image vector space you set up
# when creating the shard.

# store_photo_memories embeds each photo file with CLIP and upserts it into
# the "image" space using the same record id and payload.
photos = [m for m in memories if m["source_type"] == "photo"]
store_photo_memories(shard, photos, "./ro_shared_data/images")


# Recall your day
#
# With everything stored, build a single `recall` function that searches across
# all three memory types at once: text notes, voice-note transcripts (which live
# in the same text vector space), and photos, and organizes the results by
# type.

# recall runs two independent searches for one question: text_search embeds
# with Nomic and returns the top 10 text-space hits (both text and voice notes
# live there), while photo_search embeds with CLIP and returns the closest
# image-space hit. It then splits text hits by their source_type payload into
# separate sections. `shard` and the helper functions come from module scope.
def recall(question):
    text_hits = text_search(shard, question, limit=10)
    photo_hits = photo_search(shard, question, limit=1)
    return {
        "Photos": photo_hits,
        "Voice Notes": [h for h in text_hits
                        if h.payload["source_type"] == "voice"][:3],
        "Text Notes": [h for h in text_hits
                       if h.payload["source_type"] == "text"][:3],
    }


# Try asking a question that spans several of your stored memories

# memory_inbox draws each section as a column; the two score cutoffs only decide
# whether a hit is shown dimmed as "weak", not whether it is returned.
my_question = "what was the ramen place downtown"

hits = recall(my_question)
display(memory_inbox(hits, "./ro_shared_data/images",
                     min_text_score=0.6, min_photo_score=0.23))


# Ask by voice
#
# You don't have to type a question, you can ask out loud instead. The audio
# question gets transcribed with the same local Whisper model used for voice
# notes, and the resulting text is passed into the exact same `recall` function
# you just used.

# `spoken` is the transcript produced earlier from question.wav; the Audio
# display only reminds us which file it came from.
display(Audio("./ro_shared_data/audio/question.wav"))
print("Heard:", spoken)

# This is the same audio-question flow: the transcribed question is passed
# straight into `recall`. Look closely at the notes that come back below the
# threshold line, you may see one that mentions "the park" without actually
# answering where the bike was parked. That's how the threshold works: a weak,
# coincidental wording match still gets retrieved, but stays grayed out instead
# of being surfaced as a real answer.

# recall(spoken) re-embeds the transcript as a text query; no audio search.
hits = recall(spoken)
display(memory_inbox(hits, "./ro_shared_data/images",
                     min_text_score=0.6, min_photo_score=0.23))


# Add a memory and recall it
#
# Finally, test that a brand-new memory can be recalled immediately, with no
# extra setup. Add a new note the same way you stored notes earlier, embed it,
# wrap it in a `Point` with its metadata, and upsert it into the same shard
# alongside everything else.

from qdrant_edge import Point, UpdateOperation  # noqa: E402

my_note = "Left the spare key with the neighbor in apartment 4B"

# embed_text returns one vector per input string, so [0] picks this note's.
note_vector = embed_text([my_note])[0]

# A Point bundles id, the named vector space, and the payload. The "text" key
# must match the shard's space name so recall()'s text_search can find it.
my_memory = Point(
    id=900,
    vector={"text": note_vector},
    payload={"source_type": "text", "category": "home",
             "location": "Home", "note": my_note},
)
# upsert_points writes the new point; the next query sees it with no reindex.
shard.update(UpdateOperation.upsert_points([my_memory]))

# Now ask a question about the memory you just added. If everything is wired up
# correctly, that new note should come back as the top match, with the highest
# similarity score, since it's a near word-for-word repeat of the question.

my_question = "where did I leave the spare key"

# recall reads the live shard, so the just-upserted point participates here.
hits = recall(my_question)
display(memory_inbox(hits, "./ro_shared_data/images",
                     min_text_score=0.6, min_photo_score=0.23))


# Recap
#
# In this lab you brought together everything from the previous lesson to build
# a working voice assistant: you loaded a day made up of photos, text notes,
# and voice notes, transcribed voice memos on-device with Whisper, stored
# everything in one shard, and built a `recall` function that searches across
# all three memory types with per-modality thresholds.
