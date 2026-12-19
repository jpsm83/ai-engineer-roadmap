from pathlib import Path

import warnings
# Silence deprecation and library warnings so the lesson output stays readable.
warnings.filterwarnings('ignore')

import utils

import os
import openai
openai.api_key = utils.get_openai_api_key()

# Locate the PDF, question files, and saved indexes next to this script so the
# lesson runs from any working directory.
BASE_DIR = Path(__file__).resolve().parent

from llama_index.core import SimpleDirectoryReader

# Load the PDF into a list of Document objects; the prints below inspect that list.
documents = SimpleDirectoryReader(
    input_files=[str(BASE_DIR / "eBook-How-to-Build-a-Career-in-AI.pdf")]
).load_data()

print(type(documents), "\n")
print(len(documents), "\n")
print(type(documents[0]))
print(documents[0])

# Auto-merging retrieval setup

from llama_index.core import Document

# Join all loaded document text into one Document so the hierarchical parser
# splits the whole PDF into nested chunks.
document = Document(text="\n\n".join([doc.text for doc in documents]))

from llama_index.core.node_parser import HierarchicalNodeParser

# HierarchicalNodeParser creates chunks at several sizes: 2048-token parents,
# 512-token children, and 128-token leaf chunks. Each child records its parent
# node id, which AutoMergingRetriever uses later to merge leaves upward.
# create the hierarchical node parser w/ default settings
node_parser = HierarchicalNodeParser.from_defaults(
    chunk_sizes=[2048, 512, 128]
)

# get_nodes_from_documents returns nodes from every level of that hierarchy.
nodes = node_parser.get_nodes_from_documents([document])

from llama_index.core.node_parser import get_leaf_nodes

# Leaf nodes are the smallest 128-token chunks. Only these go into the vector
# index; the larger nodes stay in the docstore as merge targets.
leaf_nodes = get_leaf_nodes(nodes)
print(leaf_nodes[30].text)

# Map every node id to its node so a leaf's parent_node pointer can be followed.
nodes_by_id = {node.node_id: node for node in nodes}

# The parent of leaf 30 is the larger chunk that contains it; the print shows
# the broader text auto-merging can replace the leaf with.
parent_node = nodes_by_id[leaf_nodes[30].parent_node.node_id]
print(parent_node.text)

# Building the index

from llama_index.llms.openai import OpenAI

# gpt-3.5-turbo from the tutorial has been shut down, so use the current model.
llm = OpenAI(model="gpt-4o-mini", temperature=0.1)

from llama_index.core import Settings

# Current LlamaIndex configures models on Settings instead of ServiceContext.
Settings.llm = llm
Settings.embed_model = "local:BAAI/bge-small-en-v1.5"
Settings.node_parser = node_parser

from llama_index.core import VectorStoreIndex, StorageContext

# The storage context holds the docstore. Adding all hierarchy nodes there keeps
# the larger parent chunks available even though only leaf_nodes are embedded.
storage_context = StorageContext.from_defaults()
storage_context.docstore.add_documents(nodes)

# VectorStoreIndex embeds and indexes only the leaf nodes, sharing the storage
# context so AutoMergingRetriever can look up their parents by node id.
automerging_index = VectorStoreIndex(
    leaf_nodes, storage_context=storage_context
)

# Save the index and docstore so later runs can load them from disk.
automerging_index.storage_context.persist(
    persist_dir=str(BASE_DIR / "merging_index")
)

# This block of code is optional to check
# if an index file exist, then it will load it
# if not, it will rebuild it

import os
from llama_index.core import load_index_from_storage

# Load the saved index when the directory exists; otherwise rebuild the same
# leaf-node index over the all-node docstore and persist it. Either branch
# replaces automerging_index with the index used below.
if not os.path.exists(BASE_DIR / "merging_index"):
    storage_context = StorageContext.from_defaults()
    storage_context.docstore.add_documents(nodes)

    automerging_index = VectorStoreIndex(
        leaf_nodes,
        storage_context=storage_context
    )

    automerging_index.storage_context.persist(
        persist_dir=str(BASE_DIR / "merging_index")
    )
else:
    automerging_index = load_index_from_storage(
        StorageContext.from_defaults(
            persist_dir=str(BASE_DIR / "merging_index")
        )
    )

# Defining the retriever and running the query engine

from llama_index.core.postprocessor import SentenceTransformerRerank
from llama_index.core.retrievers import AutoMergingRetriever
from llama_index.core.query_engine import RetrieverQueryEngine

# as_retriever searches the indexed leaf nodes and returns up to
# similarity_top_k scored nodes.
automerging_retriever = automerging_index.as_retriever(
    similarity_top_k=12
)

# AutoMergingRetriever wraps that base retriever. When enough sibling leaves are
# retrieved, it replaces them with their parent chunk from storage_context;
# verbose=True logs each merge decision.
retriever = AutoMergingRetriever(
    automerging_retriever,
    automerging_index.storage_context,
    verbose=True
)

# Cross-encoder reranker that keeps the best top_n candidate nodes.
rerank = SentenceTransformerRerank(top_n=6, model="BAAI/bge-reranker-base")

# RetrieverQueryEngine.from_args combines the retriever with Settings.llm and
# optional node postprocessors. Here the lesson passes automerging_retriever
# directly (not the wrapped retriever variable above), then reranks its results.
auto_merging_engine = RetrieverQueryEngine.from_args(
    automerging_retriever, node_postprocessors=[rerank]
)

auto_merging_response = auto_merging_engine.query(
    "What is the importance of networking in AI?"
)

from llama_index.core.response.notebook_utils import display_response

# display_response shows the answer with source nodes and scores.
display_response(auto_merging_response)

# Putting it all Together

import os

from llama_index.core import (
    StorageContext,
    VectorStoreIndex,
    load_index_from_storage,
)
from llama_index.core.node_parser import HierarchicalNodeParser
from llama_index.core.node_parser import get_leaf_nodes
from llama_index.core.retrievers import AutoMergingRetriever
from llama_index.core.postprocessor import SentenceTransformerRerank
from llama_index.core.query_engine import RetrieverQueryEngine


def build_automerging_index(
    documents,
    llm,
    embed_model="local:BAAI/bge-small-en-v1.5",
    save_dir="merging_index",
    chunk_sizes=None,
):
    # Reusable version of the setup above. chunk_sizes defines the hierarchy
    # (default largest-to-smallest); returns a VectorStoreIndex over the leaf
    # nodes, loaded from save_dir if it already exists. The storage context's
    # docstore holds the full hierarchy so auto-merging can find parents.
    chunk_sizes = chunk_sizes or [2048, 512, 128]
    node_parser = HierarchicalNodeParser.from_defaults(chunk_sizes=chunk_sizes)
    nodes = node_parser.get_nodes_from_documents(documents)
    leaf_nodes = get_leaf_nodes(nodes)
    Settings.llm = llm
    Settings.embed_model = embed_model
    Settings.node_parser = node_parser
    storage_context = StorageContext.from_defaults()
    storage_context.docstore.add_documents(nodes)

    if not os.path.exists(save_dir):
        automerging_index = VectorStoreIndex(
            leaf_nodes, storage_context=storage_context
        )
        automerging_index.storage_context.persist(persist_dir=save_dir)
    else:
        automerging_index = load_index_from_storage(
            StorageContext.from_defaults(persist_dir=save_dir),
        )
    return automerging_index


def get_automerging_query_engine(
    automerging_index,
    similarity_top_k=12,
    rerank_top_n=6,
):
    # Builds the retriever chain and query engine: leaf retrieval, then
    # AutoMergingRetriever to merge hits into parents when enough siblings are
    # found, then reranking down to rerank_top_n nodes for the LLM to answer.
    base_retriever = automerging_index.as_retriever(similarity_top_k=similarity_top_k)
    retriever = AutoMergingRetriever(
        base_retriever, automerging_index.storage_context, verbose=True
    )
    rerank = SentenceTransformerRerank(
        top_n=rerank_top_n, model="BAAI/bge-reranker-base"
    )
    auto_merging_engine = RetrieverQueryEngine.from_args(
        retriever, node_postprocessors=[rerank]
    )
    return auto_merging_engine

from llama_index.llms.openai import OpenAI

# Demo build for [document] using the default [2048, 512, 128] chunks. Unlike
# the manual demo above, get_automerging_query_engine wires the wrapped
# AutoMergingRetriever into the query engine.
index = build_automerging_index(
    [document],
    llm=OpenAI(model="gpt-4o-mini", temperature=0.1),
    save_dir=str(BASE_DIR / "merging_index"),
)

query_engine = get_automerging_query_engine(index, similarity_top_k=6)

# TruLens Evaluation

from trulens.core import TruSession

# Clear records from earlier runs before comparing the two hierarchy depths.
TruSession().reset_database()

# Two layers

# First experiment: chunk_sizes=[2048,512] gives two levels (leaves plus one
# parent level). Its save_dir and app_id keep it distinct from the 3-level run.
auto_merging_index_0 = build_automerging_index(
    documents,
    llm=OpenAI(model="gpt-4o-mini", temperature=0.1),
    embed_model="local:BAAI/bge-small-en-v1.5",
    save_dir=str(BASE_DIR / "merging_index_0"),
    chunk_sizes=[2048,512],
)

auto_merging_engine_0 = get_automerging_query_engine(
    auto_merging_index_0,
    similarity_top_k=12,
    rerank_top_n=6,
)

from utils import get_prebuilt_trulens_recorder

# Wrap the two-layer engine with the shared triad recorder.
tru_recorder = get_prebuilt_trulens_recorder(
    auto_merging_engine_0,
    app_id ='app_0'
)

# Load the generated evaluation questions, one per line.
eval_questions = []
with open(BASE_DIR / "generated_questions.text", 'r') as file:
    for line in file:
        # Remove newline character and convert to integer
        item = line.strip()
        eval_questions.append(item)

# Each with-block opens one recording, so run_evals traces and scores every
# question asked through query_engine.
def run_evals(eval_questions, tru_recorder, query_engine):
    for question in eval_questions:
        with tru_recorder as recording:
            response = query_engine.query(question)

run_evals(eval_questions, tru_recorder, auto_merging_engine_0)

# Print the aggregate feedback leaderboard for all apps in the session.
print(TruSession().get_leaderboard(app_ids=[]))

# launches on http://localhost:8501/
from trulens.dashboard import run_dashboard
run_dashboard(TruSession())

# Three layers

# Second experiment: chunk_sizes=[2048,512,128] adds a third leaf level, giving
# auto-merging another level to climb. Reassigning tru_recorder below registers
# the new engine as a separate app, app_1.
auto_merging_index_1 = build_automerging_index(
    documents,
    llm=OpenAI(model="gpt-4o-mini", temperature=0.1),
    embed_model="local:BAAI/bge-small-en-v1.5",
    save_dir=str(BASE_DIR / "merging_index_1"),
    chunk_sizes=[2048,512,128],
)

auto_merging_engine_1 = get_automerging_query_engine(
    auto_merging_index_1,
    similarity_top_k=12,
    rerank_top_n=6,
)

tru_recorder = get_prebuilt_trulens_recorder(
    auto_merging_engine_1,
    app_id ='app_1'
)

# Reuse the same eval_questions list and run_evals helper on the 3-level engine.
run_evals(eval_questions, tru_recorder, auto_merging_engine_1)

print(TruSession().get_leaderboard(app_ids=[]))

# launches on http://localhost:8501/
run_dashboard(TruSession())
