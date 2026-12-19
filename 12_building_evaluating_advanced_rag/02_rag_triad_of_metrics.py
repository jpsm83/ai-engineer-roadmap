from pathlib import Path

import warnings
# Silence deprecation and library warnings so the lesson output stays readable.
warnings.filterwarnings('ignore')

import utils

import os
import openai
openai.api_key = utils.get_openai_api_key()

# Locate the PDF, eval questions, and saved indexes next to this script so the
# lesson runs from any working directory.
BASE_DIR = Path(__file__).resolve().parent

from trulens.core import TruSession

# TruSession points at the local TruLens store. Resetting clears old app records
# so the metrics in this lesson are recorded cleanly.
tru = TruSession()
tru.reset_database()

from llama_index.core import SimpleDirectoryReader

# Load the PDF into a list of Document objects; the list is joined below because
# the sentence-window helper expects one Document.
documents = SimpleDirectoryReader(
    input_files=[str(BASE_DIR / "eBook-How-to-Build-a-Career-in-AI.pdf")]
).load_data()

from llama_index.core import Document

# Merge all document text into one Document with blank lines between parts.
document = Document(text="\n\n".
                    join([doc.text for doc in documents]))

from utils import build_sentence_window_index

from llama_index.llms.openai import OpenAI

# gpt-3.5-turbo from the tutorial has been shut down, so use the current model.
llm = OpenAI(model="gpt-4o-mini", temperature=0.1)

# Build or load the sentence-window index. Each node is one sentence, and its
# "window" metadata holds the surrounding sentences for later expansion.
sentence_index = build_sentence_window_index(
    document,
    llm,
    embed_model="local:BAAI/bge-small-en-v1.5",
    save_dir=str(BASE_DIR / "sentence_index")
)

from utils import get_sentence_window_query_engine

# The query engine retrieves similar sentences, swaps in each node's stored
# window text, and reranks the candidates before the LLM answers.
sentence_window_engine = \
get_sentence_window_query_engine(sentence_index)

output = sentence_window_engine.query(
    "How do you create your AI portfolio?")
# A query returns a Response object; .response accesses its answer string.
print(output.response)

# Feedback functions

# nest_asyncio lets TruLens run async feedback calls even when an event loop
# (such as Jupyter's) is already running.
import nest_asyncio

nest_asyncio.apply()

# The TruLens OpenAI provider turns each feedback method into an LLM judge call.
# It returns a score plus reasoning, used by the Metric objects below.
from trulens.providers.openai import OpenAI as fOpenAI

provider = fOpenAI()

# 1. Answer Relevance

from trulens.core import Metric, Selector

# Metric wraps a provider feedback function for TruLens. Selectors pull fields
# from each recorded call: "prompt" is the question that entered the app, and
# "response" is the answer it produced. The judge scores how well the answer
# addresses the question.
f_qa_relevance = Metric(
    provider.relevance_with_cot_reasons,
    name="Answer Relevance",
    selectors={
        "prompt": Selector.select_record_input(),
        "response": Selector.select_record_output(),
    },
)

# 2. Context Relevance

from trulens.apps.llamaindex import TruLlama

# select_context reads the retrieved nodes' text from a LlamaIndex trace.
# collect_list=False scores each retrieved context piece separately.
context_selection = Selector.select_context(collect_list=False)

import numpy as np

# The judge scores how relevant each retrieved context chunk is to the question.
# agg=np.mean collapses the per-chunk scores into one average context score.
f_qs_relevance = Metric(
    provider.context_relevance_with_cot_reasons,
    name="Context Relevance",
    selectors={
        "question": Selector.select_record_input(),
        "context": context_selection,
    },
    agg=np.mean,
)

# 3. Groundedness

# Groundedness checks whether the answer's statements are supported by the
# retrieved sources. collect_list=True passes all retrieved contexts together as
# the "source" argument, while "statement" is the app's recorded output.
f_groundedness = Metric(
    provider.groundedness_measure_with_cot_reasons,
    name="Groundedness",
    selectors={
        "source": Selector.select_context(collect_list=True),
        "statement": Selector.select_record_output(),
    },
)

# Evaluation of the RAG application

# TruLlama wraps the query engine so each query is recorded with its inputs,
# outputs, and retrieved contexts, then scored by the three feedbacks.
tru_recorder = TruLlama(
    sentence_window_engine,
    app_name="App_1",
    app_version="base",
    feedbacks=[
        f_qa_relevance,
        f_qs_relevance,
        f_groundedness
    ]
)

# Load one evaluation question per line from eval_questions.txt.
eval_questions = []
with open(BASE_DIR / "eval_questions.txt", 'r') as file:
    for line in file:
        # Remove newline character and convert to integer
        item = line.strip()
        eval_questions.append(item)

print(eval_questions)

# Add a custom question to the evaluation set before running it.
eval_questions.append("How can I be successful in AI?")

print(eval_questions)

# Each with-block creates one recording, so this loop traces and scores a query
# for every question in the list.
for question in eval_questions:
    with tru_recorder as recording:
        sentence_window_engine.query(question)

# Fetch recorded calls and the feedback column names from the TruLens session.
records, feedback = tru.get_records_and_feedback(app_ids=[])
print(records.head())

import pandas as pd

# Widen pandas display so full inputs, outputs, and scores are visible.
pd.set_option("display.max_colwidth", None)
print(records[["input", "output"] + feedback])

# Print an aggregate leaderboard comparing apps in the session.
print(tru.get_leaderboard(app_ids=[]))

# launches on http://localhost:8501/
from trulens.dashboard import run_dashboard
run_dashboard(tru)
