# L3: Metadata Extraction and Chunking

# This lesson follows one document from parsed elements to retrieval:
# find chapter Title elements, use their parent_id links to tag every element
# with its chapter, put the elements in ChromaDB, query with a chapter filter,
# then group the elements into larger chunks for an LLM.
# Warning control
import warnings

warnings.filterwarnings("ignore")

# Keep Unstructured's parser loggers quiet while the elements are printed.
import logging

logger = logging.getLogger()
logger.setLevel(logging.CRITICAL)

import json
import os
from pathlib import Path
from types import SimpleNamespace

from dotenv import find_dotenv, load_dotenv

from unstructured_client import UnstructuredClient
from unstructured_client.models import operations, shared
from unstructured_client.models.errors import SDKError

from unstructured.chunking.basic import chunk_elements
from unstructured.chunking.title import chunk_by_title
from unstructured.staging.base import dict_to_elements

import chromadb
import roman

# Run from this script's folder so the tutorial's relative paths
# (example_files/, images/) resolve the same way they do in the notebook.
os.chdir(Path(__file__).resolve().parent)

# The notebook loaded these through Utils.py. Locally we read them directly
# from the environment / .env file. Add DLAI_API_KEY (or UNSTRUCTURED_API_KEY)
# to your .env file to pre-process the EPUB through the Unstructured API.
_ = load_dotenv(find_dotenv())

DLAI_API_KEY = os.getenv("DLAI_API_KEY") or os.getenv("UNSTRUCTURED_API_KEY")
DLAI_API_URL = (
    os.getenv("DLAI_API_URL")
    or os.getenv("UNSTRUCTURED_API_URL")
    or "https://api.unstructured.io/"
)

s = UnstructuredClient(
    api_key_auth=DLAI_API_KEY,
    server_url=DLAI_API_URL,
)


# Example Document: Winter Sports in Switzerland EPUB
# Notebook: Image(filename='images/winter-sports-cover.png', height=400, width=400)
# Notebook: Image(filename="images/winter-sports-toc.png", height=400, width=400)

# View the content of the file
# Notebook link: example_files/winter-sports.pdf

# Run the document through the Unstructured API
# Files wraps the raw bytes and name the same way as lesson 01; PartitionParameters
# with only files lets the API choose defaults from the EPUB extension.
filename = "example_files/winter-sports.epub"

with open(filename, "rb") as f:
    files = shared.Files(
        content=f.read(),
        file_name=filename,
    )

req = shared.PartitionParameters(files=files)

# resp will hold either the API response or a stand-in with the same .elements
# list of dicts, so the code below can treat both paths identically.
resp = None
if DLAI_API_KEY:
    try:
        resp = s.general.partition(
            request=operations.PartitionRequest(partition_parameters=req)
        )
    except SDKError as e:
        print(e)

# Local fallback when no Unstructured API key is configured (or the API call
# failed): the tutorial uses the API for EPUB because it needs extra
# conversion dependencies, so we run the same open-source parser locally.
# partition_epub returns Element objects; to_dict() matches the API element dicts,
# and SimpleNamespace gives that list a .elements attribute.
if resp is None:
    from unstructured.partition.epub import partition_epub

    local_elements = [el.to_dict() for el in partition_epub(filename=filename)]
    resp = SimpleNamespace(elements=local_elements)

# Notebook rendered the response with JSON(...); print it instead.
# This shows the first few normalized element dicts, including their metadata.
print(json.dumps(resp.elements[0:3], indent=2))


# Find elements associated with chapters
# Title elements mark headings. This line locates the hockey chapter's Title by text
# before building the exact chapter names used as lookup keys below.
print([x for x in resp.elements if x['type'] == 'Title' and 'hockey' in x['text'].lower()])

# The EPUB names chapters "CHAPTER I THE SUN-SEEKER", etc. roman.toRoman turns the
# loop index into I, II, ... so the resulting strings can match Title text exactly.
chapters = [
    "THE SUN-SEEKER",
    "RINKS AND SKATERS",
    "TEES AND CRAMPITS",
    "TOBOGGANING",
    "ICE-HOCKEY",
    "SKI-ING",
    "NOTES ON WINTER RESORTS",
    "FOR PARENTS AND GUARDIANS",
]

for i, chapter in enumerate(chapters):
    chapters[i] = f"CHAPTER {roman.toRoman(i + 1)} " + chapter

# chapter_ids maps each chapter Title's element_id to its chapter name. Unstructured
# records that id as parent_id in the metadata of the elements under that heading.
chapter_ids = {}
for element in resp.elements:
    for chapter in chapters:
        if element["text"] == chapter and element["type"] == "Title":
            chapter_ids[element["element_id"]] = chapter
            break

print(chapter_ids)

# chapter_to_id flips the map so a chapter name can be turned into the Title id.
# The next line uses that id to show one element whose parent_id is the hockey title.
chapter_to_id = {v: k for k, v in chapter_ids.items()}
print([x for x in resp.elements if x["metadata"].get("parent_id") == chapter_to_id["CHAPTER V ICE-HOCKEY"]][0])


# Load documents into a vector db
# PersistentClient stores the Chroma collection on disk under chroma_tmp. allow_reset
# is needed for the reset() call that clears leftover data from a previous run.
client = chromadb.PersistentClient(path="chroma_tmp", settings=chromadb.Settings(allow_reset=True))
client.reset()

# create_collection makes a fresh store; the hnsw:space=cosine setting makes its
# vector index rank documents by cosine similarity.
collection = client.create_collection(
    name="winter_sports",
    metadata={"hnsw:space": "cosine"}
)

# Add one element per Chroma record. The id must be unique (element_id is), the
# document is the text to embed, and metadata stores the chapter looked up from
# parent_id so it can filter queries later. Elements with no matching parent get "".
for element in resp.elements:
    parent_id = element["metadata"].get("parent_id")
    chapter = chapter_ids.get(parent_id, "")
    collection.add(
        documents=[element["text"]],
        ids=[element["element_id"]],
        metadatas=[{"chapter": chapter}]
    )


# See the elements in Vector DB
# peek() returns a small sample of stored records and their metadata without querying.
results = collection.peek()
print(results["documents"])


# Perform a hybrid search with metadata
# query embeds the question, finds the closest documents, and returns only those
# whose chapter metadata matches the where filter. n_results caps how many come back.
result = collection.query(
    query_texts=["How many players are on a team?"],
    n_results=2,
    where={"chapter": "CHAPTER V ICE-HOCKEY"},
)
print(json.dumps(result, indent=2))


# Chunking Content
# chunk_by_title expects Element objects, so dict_to_elements converts the stored
# dicts back. Chunking groups the many small elements into larger LLM-ready pieces.
elements = dict_to_elements(resp.elements)

# chunk_by_title keeps heading boundaries: it merges elements under the same title
# when they total under 100 characters and splits chunks that exceed 3000 characters.
# The result is a shorter list of chunk Elements, each carrying its text and metadata.
chunks = chunk_by_title(
    elements,
    combine_text_under_n_chars=100,
    max_characters=3000,
)

# Notebook rendered the chunk with JSON(...); print it instead.
# The first chunk shows the combined text and metadata that will be sent to a model.
print(json.dumps(chunks[0].to_dict(), indent=2))

# Compare the original element count with the reduced chunk count.
print(len(elements))
print(len(chunks))


# Work With Your Own Files
# Notebook used a panel FileInput widget:
# import panel as pn
# from Utils import upld_file
# pn.extension()
# upld_widget = upld_file()
# pn.Row(upld_widget.widget_file_upload)
#
# Locally, copy your file into example_files/ and list the folder contents:
print("\n".join(sorted(os.listdir("example_files"))))
