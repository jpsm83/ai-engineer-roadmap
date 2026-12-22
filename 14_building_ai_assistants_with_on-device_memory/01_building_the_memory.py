# L3: Building the Memory
#
# In this lab, you'll build a memory store from scratch using Qdrant Edge, and
# test how it stores, retrieves, filters, and forgets both text and images. By
# the end, you'll have a working multimodal memory store and a feel for how
# retrieval quality and speed change as you interact with it.

import base64
import os
import re
from html import unescape
from pathlib import Path

# Run from this script's folder so the tutorial's relative paths
# (mem_shard/, ro_shared_data/) resolve the same way they do in the notebook.
os.chdir(Path(__file__).resolve().parent)


# The notebook's rich display objects carry HTML markup. This function flattens
# one view into terminal text: a single embedded image is decoded and saved as
# a file, while multiple images become a short placeholder. Table cells and row
# boundaries are turned into tabs and newlines before the tags are stripped.
def _html_to_text(view):
    """Convert the notebook's HTML views into readable terminal output."""
    # Helper views are IPython display objects whose HTML sits on `.data`.
    # Anything without markup falls back to its normal string form.
    markup = getattr(view, "data", None)
    if not markup:
        return str(view)

    # Replacement callback for a base64 data-URI image: decode its bytes to
    # disk and leave a short note in the text where the image used to be.
    def save_image(match):
        header, data = match.group(1).split(",", 1)
        extension = "png" if "png" in header else "jpg"
        path = Path(f"retrieved_photo.{extension}")
        path.write_bytes(base64.b64decode(data))
        return f" [image saved to {path}] "

    # Find every inline data-URI image. The single-image case is the one worth
    # saving (a retrieved photo); otherwise just mark where photos appeared.
    images = re.findall(r'<img[^>]+src="(data:image[^"]+)"[^>]*>', markup)
    if len(images) == 1:
        markup = re.sub(
            r'<img[^>]+src="(data:image[^"]+)"[^>]*>', save_image, markup
        )
    else:
        markup = re.sub(
            r'<img[^>]+src="data:image[^"]+"[^>]*>', " [photo] ", markup
        )
    # Preserve the shape of simple tables before stripping the remaining tags.
    markup = re.sub(r"</t[dh]>", "\t", markup)
    markup = re.sub(r"</tr>", "\n", markup)
    markup = re.sub(r"<br\s*/?>", "\n", markup)
    markup = re.sub(r"</div>|</figure>|</h[1-6]>|</p>", "\n", markup)
    # Strip tags, decode HTML entities, then collapse whitespace per line and
    # drop blank lines so the printed output stays compact.
    text = unescape(re.sub(r"<[^>]+>", "", markup))
    lines = []
    for line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


# Local stand-in for IPython's display function: render the view as text
# instead of opening a notebook output widget.
def display(view):
    """Print a notebook HTML view locally instead of rendering it in Jupyter."""
    print(_html_to_text(view))


# The notebook prints helper views automatically through IPython's display hook.
# Locally, route the helper's internal `show()` calls through the same renderer.
import helper

# Replacing the module-level function means every helper call that invokes
# `show(...)` in this process lands in our terminal renderer above.
helper.show = display

# The lessons use a wildcard import to pull in the shared embedding, shard,
# and table helpers. The Qdrant Edge types below are the store API this lesson
# demonstrates directly.
# Notebook: from helper import *
from helper import *  # noqa: E402,F403
from qdrant_edge import (Distance, EdgeConfig, EdgeShard,  # noqa: E402
                         EdgeVectorParams, Query, QueryRequest)


# Create an empty memory shard
#
# A shard (also called a collection) is simply the directory where your memory
# store lives. Before you can store anything in it, you need to tell Qdrant Edge
# what kinds of vectors to expect.
#
# Here, the shard is configured with two independent vector spaces:
# - a text vector with 768 dimensions — the size produced by the text embedding
#   model you'll use for notes
# - an image vector with 512 dimensions — the size produced by CLIP, the model
#   you'll use later for photos
#
# Both use cosine distance, which compares vectors by their direction rather
# than their length (a common choice for embeddings) where direction is what
# carries meaning.

# fresh_start wipes any old shard directory and returns the clean path, so the
# lesson always begins with an empty on-disk store.
SHARD_DIR = fresh_start("./mem_shard")

# EdgeConfig declares the named vector spaces before anything can be stored.
# Each name here ("text", "image") is the key later Point vectors and queries
# must use to select that space.
config = EdgeConfig(
    vectors={
        "text": EdgeVectorParams(size=768, distance=Distance.Cosine),
        "image": EdgeVectorParams(size=512, distance=Distance.Cosine),
    }
)
# EdgeShard.create builds a new shard on disk at that path using the config.
shard = EdgeShard.create(SHARD_DIR, config)
print("Empty shard created at", SHARD_DIR)


# Querying an empty memory
#
# Before loading anything in, it's worth checking that the shard is set up
# correctly. Try asking it any question and you should get back an empty result,
# since nothing has been stored yet.
#
# The goal here is just to confirm the full path (embed -> query -> format
# results) works before you start adding real memories.

# The question becomes a 768-d Nomic vector. Query.Nearest selects the "text"
# vector space, limit=3 caps the result list, and with_payload=True asks for
# each point's metadata back. On an empty shard this returns an empty list.
question = "a good place to eat or drink nearby"

question_vector = embed_query(question)

# QueryRequest bundles the vector query and read options; shard.query returns
# a ranked list of scored point records (.id, .score, .payload).
hits = shard.query(
    QueryRequest(
        query=Query.Nearest(question_vector, using="text"),
        limit=3,
        with_payload=True,
    )
)
display(results_table(hits, "Closest memories", query=question))


# Load, embed, and store the notes
#
# Now let's give the shard something to remember. The JSON file below contains
# a set of short text notes, each with some metadata (a payload) attached,
# things like a category, a price, a location, and a timestamp. This metadata
# won't affect how a note is retrieved by meaning, but it will let you filter
# results later.

# load_memories reads the JSON list and filters it to source_type="text".
# Each record already holds the id and payload fields that will be stored.
notes = load_memories(
    "./ro_shared_data/memories.json",
    source_type="text",
)
display(memories_table(notes[:6], f"First 6 of {len(notes)} text notes"))

# Note: Each note gets converted into a vector using the same embedding model
# that will later encode your questions.

# embed_text takes a list of strings and returns one 768-d vector per string,
# matching the "text" space declared above.
vectors = embed_text([m["note"] for m in notes])

display(vector_preview(notes[0]["note"], vectors[0]))


# Storing memories as points
#
# In Qdrant Edge, memories are stored as a point: a vector (or several, for
# multimodal memories) bundled with an ID and its metadata payload. Here, every
# note becomes a point holding its text vector alongside its `source_type`,
# `category`, `location`, `timestamp`, and `price`. After upserting the points,
# `optimize()` prepares the shard's index for fast searching.

from qdrant_edge import Point, UpdateOperation  # noqa: E402

# zip pairs each note with its vector; the vector dict key must match the
# configured space name ("text") so the search below finds it there.
points = [
    Point(id=m["id"], vector={"text": vector}, payload=m)
    for m, vector in zip(notes, vectors)
]
# upsert_points inserts new ids and replaces points with ids that already exist;
# optimize then compacts/builds the search index over the new data.
shard.update(UpdateOperation.upsert_points(points))
shard.optimize()

print("Stored", shard.info().points_count, "memories")
# point_card takes the Point we just built; shown=0 hides the vector preview.
display(point_card(points[0], shown=0))


# Now, it is the time to ask the same question again, now that the shard
# actually has memories in it. You should see your top three matches ranked by
# similarity score (the higher the score), the closer that memory is to your
# question in meaning.

# Re-run the exact same embedding and query now that points exist; results now
# include a similarity score and the stored payload for each matched point.
question = "a good place to eat or drink nearby"

question_vector = embed_query(question)

hits = shard.query(
    QueryRequest(
        query=Query.Nearest(question_vector, using="text"),
        limit=3,
        with_payload=True,
    )
)
display(results_table(hits, "Closest memories", query=question))


# Recall with category and price filters
#
# A similarity search alone can rank by meaning, but it can't guarantee a
# result also satisfies a hard requirement like being under a certain price. To
# combine both, you first need to build a field index on the metadata fields
# you want to filter on (without an index that metadata is stored but can't be
# efficiently filtered).

from qdrant_edge import PayloadSchemaType  # noqa: E402

# create_field_index tells the shard how to index these payload fields:
# Keyword for exact-match category strings and Float for numeric comparisons
# on price. The index is what lets the filtered query below avoid scanning.
shard.update(UpdateOperation.create_field_index(
    "category", PayloadSchemaType.Keyword))
shard.update(UpdateOperation.create_field_index(
    "price", PayloadSchemaType.Float))

shard.optimize()
print("Indexed category and price")


# Now the same question is combined with a filter: only food-category memories
# under $15 should be returned. Notice that every result satisfies both the
# meaning-based similarity and the hard filter conditions. Filtering and
# similarity ranking work together rather than as substitutes for each other.

from qdrant_edge import (FieldCondition, Filter, MatchValue,  # noqa: E402
                         RangeFloat)

# Filter(must=[...]) requires every condition to hold. Each FieldCondition
# targets one payload key: MatchValue checks equality and RangeFloat(lt=15)
# means price < 15. The filter is evaluated alongside the vector search.
cheap_food = Filter(
    must=[
        FieldCondition(key="category", match=MatchValue(value="food")),
        FieldCondition(key="price", range=RangeFloat(lt=15)),
    ]
)
# text_search wraps embed_query plus Query.Nearest(using="text"), adding this
# filter to the same QueryRequest and returning the matching hits.
hits_filtered = text_search(shard, question, cheap_food)

display(results_table(hits_filtered, "Food under $15", query=question))


# Adding images
#
# Memory doesn't have to be text-only. In this step, we add a batch of photos
# to the same shard, using its image vector space. The embedding model behind
# this is CLIP, which maps both images and text into the same embedding space,
# that's what makes it possible to search photos using a plain text description
# instead of another image.

# store_photos embeds the folder's .jpg files with CLIP and upserts each as a
# point with an "image" vector; ids start at 1000 so they do not overlap either.
store_photos(shard, "./ro_shared_data/bank")


# Try describing an object in words here, for example, "a red bicycle" and see
# if the shard can find the matching photo. Because CLIP embeds text and images
# compatibly, the text query never needs to be turned into an image first.

# embed_query_clip maps the text into CLIP's shared text/image embedding space.
my_description = "a red bicycle"

description_vector = embed_query_clip(my_description)

# Query the "image" space, not "text": the description vector is from CLIP's
# text tower, but it lives in the same coordinate space as the stored images.
photo_hits = shard.query(
    QueryRequest(
        query=Query.Nearest(description_vector, using="image"),
        limit=1,
        with_payload=True,
    )
)
display(show_photo_results(photo_hits, "./ro_shared_data/bank",
                           my_description))


# Forgetting
#
# Not every memory should stick around forever. Forgetting here means
# explicitly deleting a specific point (its vector and its metadata) from the
# shard with `delete_points`. This is different from filtering it out of a
# single query: once deleted, that memory is gone from every future search.

# `hits` still holds the unfiltered text search from after the upsert, so its
# top match is the point this section removes.
forgotten = hits[0]

# delete_points takes a list of ids; optimize rewrites the index afterward.
shard.update(UpdateOperation.delete_points([forgotten.id]))
shard.optimize()

print(f"Forgot id {forgotten.id}: {forgotten.payload['note']}")


# Compare the results before and after deleting the coffee-shop memory. Notice
# that the ranking shifts up beneath it, but the scores of the remaining
# memories don't change, deleting one memory doesn't affect how the others are
# scored, only which ones are available to return.

# Same text query again: the deleted point is absent and the remaining hits
# keep the same scores, just shifted up in rank.
hits_after = text_search(shard, question, limit=3)

display(results_table(hits, "Before", query=question))
display(results_table(hits_after, "After",
                      caption="the other scores are unchanged"))


# Search Latency
#
# The plot below shows latency against the number of stored memories on a
# logarithmic x-axis.

# latency_curve draws the pre-measured lookup curve and the flat embedding
# cost; it is a display helper, not a live benchmark of this shard.
latency_curve()


# Recap
#
# In this lab you built a memory store from scratch: you created a shard,
# stored and searched text notes, added metadata filtering, extended the store
# to images with CLIP, deleted a memory, and looked at how retrieval scales.
