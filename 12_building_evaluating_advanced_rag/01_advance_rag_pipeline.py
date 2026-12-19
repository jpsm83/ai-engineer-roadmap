from pathlib import Path

import utils

import os
import openai
openai.api_key = utils.get_openai_api_key()

# Locate the PDF, eval questions, and saved indexes next to this script so the
# lesson runs from any working directory.
BASE_DIR = Path(__file__).resolve().parent


from llama_index.core import SimpleDirectoryReader

# SimpleDirectoryReader loads local files into Document objects.
# .load_data() returns a list of those documents; no index exists yet.
documents = SimpleDirectoryReader(
    input_files=[str(BASE_DIR / "eBook-How-to-Build-a-Career-in-AI.pdf")]
).load_data()

# Inspection output: document list type, number of documents, and the first document.
print(type(documents), "\n")
print(len(documents), "\n")
print(type(documents[0]))
print(documents[0])

# Basic RAG pipeline: flatten the loaded documents into one Document, index it,
# then query the index through a retriever-and-LLM query engine.

from llama_index.core import Document

# Join every loaded document's text with blank lines so one Document holds the
# whole PDF before the index splits and embeds it.
document = Document(text="\n\n".join([doc.text for doc in documents]))

from llama_index.core import Settings, VectorStoreIndex
from llama_index.llms.openai import OpenAI

# Current LlamaIndex configures the LLM and embedding model via Settings
# (ServiceContext was removed). gpt-3.5-turbo from the tutorial has been shut
# down, so use the current OpenAI model.
llm = OpenAI(model="gpt-4o-mini", temperature=0.1)
Settings.llm = llm
Settings.embed_model = "local:BAAI/bge-small-en-v1.5"

# from_documents splits the Document into nodes, embeds them with the configured
# embedding model, and stores the vectors in a VectorStoreIndex.
index = VectorStoreIndex.from_documents([document])

# as_query_engine wraps the index in a retriever (finds similar nodes) plus the
# Settings.llm (answers from those nodes). query() returns a Response object.
query_engine = index.as_query_engine()

response = query_engine.query(
    "What are steps to take when finding projects to build your experience?"
)
# str(response) prints the generated answer text.
print(str(response))

# Evaluation setup using TruLens

# Each non-empty line in eval_questions.txt becomes one question string in a
# plain list used to exercise the query engine during evaluation.
eval_questions = []
with open(BASE_DIR / "eval_questions.txt", "r") as file:
    for line in file:
        # Remove newline character and convert to integer
        item = line.strip()
        print(item)
        eval_questions.append(item)

# Append one custom question so the evaluation also covers a prompt outside the file.
new_question = "What is the right AI job for me?"
eval_questions.append(new_question)

print(eval_questions)

# TruSession is the local store where TruLens records traces and feedback scores.
# Resetting it clears records from earlier runs before adding new apps.
from trulens.core import TruSession

tru = TruSession()

tru.reset_database()

# For the classroom, we've written some of the code in helper functions inside
# a utils.py file.
# - You can view the utils.py file in the file directory.
# - In later lessons, you'll get to work directly with the code that's
#   currently wrapped inside these helper functions, to give you more options
#   to customize your RAG pipeline.

from utils import get_prebuilt_trulens_recorder

# get_prebuilt_trulens_recorder wraps query_engine in a TruLlama recorder that
# applies the answer relevance, context relevance, and groundedness feedbacks
# defined in utils.py. app_id labels this app on the TruLens dashboard.
tru_recorder = get_prebuilt_trulens_recorder(query_engine,
                                             app_id="Direct Query Engine")

# Each pass through the recorder context creates a Recording, so every query in
# the loop is traced and scored under this app.
with tru_recorder as recording:
    for question in eval_questions:
        response = query_engine.query(question)

# get_records_and_feedback returns a DataFrame of recorded calls and the list of
# feedback column names. Passing app_ids=[] asks for all apps in the session.
records, feedback = tru.get_records_and_feedback(app_ids=[])

print(records.head())

# run_dashboard starts the local TruLens Streamlit UI to browse these records.
# launches on http://localhost:8501/
from trulens.dashboard import run_dashboard
run_dashboard(tru)

# Advanced RAG pipeline

# 1. Sentence Window retrieval

from llama_index.llms.openai import OpenAI

llm = OpenAI(model="gpt-4o-mini", temperature=0.1)

from utils import build_sentence_window_index

# Sentence-window indexing stores each sentence as its own node plus a metadata
# window of neighboring sentences. The helper builds the index on the first run
# and loads it from save_dir on later runs.
sentence_index = build_sentence_window_index(
    document,
    llm,
    embed_model="local:BAAI/bge-small-en-v1.5",
    save_dir=str(BASE_DIR / "sentence_index")
)

from utils import get_sentence_window_query_engine

# The engine retrieves matching sentences, replaces each node's text with its
# stored window via MetadataReplacementPostProcessor, then reranks candidates.
sentence_window_engine = get_sentence_window_query_engine(sentence_index)

window_response = sentence_window_engine.query(
    "how do I get started on a personal project in AI?"
)
print(str(window_response))

# Clear earlier apps before evaluating this sentence-window engine.
tru.reset_database()

tru_recorder_sentence_window = get_prebuilt_trulens_recorder(
    sentence_window_engine,
    app_id="Sentence Window Query Engine"
)

for question in eval_questions:
    with tru_recorder_sentence_window as recording:
        response = sentence_window_engine.query(question)
        print(question)
        print(str(response))

# get_leaderboard summarizes feedback scores per app; empty app_ids includes all.
print(tru.get_leaderboard(app_ids=[]))

# launches on http://localhost:8501/
run_dashboard(tru)

# 2. Auto-merging retrieval

from utils import build_automerging_index

# Auto-merging indexing parses the documents into a hierarchy of larger and
# smaller chunks. The helper stores every level in the docstore while embedding
# only leaf chunks, and loads the saved index when save_dir already exists.
automerging_index = build_automerging_index(
    documents,
    llm,
    embed_model="local:BAAI/bge-small-en-v1.5",
    save_dir=str(BASE_DIR / "merging_index")
)

from utils import get_automerging_query_engine

# The engine retrieves leaf chunks, lets AutoMergingRetriever merge sibling
# leaves back into their parent when enough match, and reranks the result.
automerging_query_engine = get_automerging_query_engine(
    automerging_index,
)

auto_merging_response = automerging_query_engine.query(
    "How do I build a portfolio of AI projects?"
)
print(str(auto_merging_response))

# Clear the sentence-window app's records before evaluating auto-merging.
tru.reset_database()

tru_recorder_automerging = get_prebuilt_trulens_recorder(automerging_query_engine,
                                                         app_id="Automerging Query Engine")

for question in eval_questions:
    with tru_recorder_automerging as recording:
        response = automerging_query_engine.query(question)
        print(question)
        print(response)

print(tru.get_leaderboard(app_ids=[]))

# launches on http://localhost:8501/
run_dashboard(tru)
