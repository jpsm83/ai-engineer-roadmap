"""Helper functions from the DeepLearning.AI Building and Evaluating Advanced RAG course.

The tutorial shipped these helpers against the 2023 LlamaIndex/TruLens APIs. They are
kept with the same names and arguments here, updated for current LlamaIndex/TruLens
packages so the lesson scripts run locally.
"""

import os

from dotenv import load_dotenv, find_dotenv
import numpy as np
import nest_asyncio

from trulens.core import Metric, Selector
from trulens.apps.llamaindex import TruLlama
from trulens.providers.openai import OpenAI as TruOpenAI

from llama_index.core import (
    Settings,
    StorageContext,
    VectorStoreIndex,
    load_index_from_storage,
)
from llama_index.core.node_parser import SentenceWindowNodeParser
from llama_index.core.postprocessor import MetadataReplacementPostProcessor
from llama_index.core.postprocessor import SentenceTransformerRerank

load_dotenv(find_dotenv())
# Allow TruLens's async feedback calls to run inside an already-running event loop.
nest_asyncio.apply()


def load_env():
    # Read the nearest .env file into environment variables; returns None.
    _ = load_dotenv(find_dotenv())


def get_openai_api_key():
    # Importers call this to get OPENAI_API_KEY after loading .env. They assign
    # the returned string to openai.api_key so OpenAI-backed libraries can call.
    load_env()
    return os.getenv("OPENAI_API_KEY")


def get_hf_api_key():
    # Returns HUGGINGFACE_API_KEY from the environment after loading .env.
    load_env()
    return os.getenv("HUGGINGFACE_API_KEY")


# TruLens provider used for the LLM-judged RAG triad metrics.
# Each Metric below pairs a provider feedback method with selectors that pull
# fields from a recorded query trace. The judge model sees those selected fields
# (question, answer, retrieved context), while the Metric returns a score plus
# reasoning that TruLens stores on the recording.
openai_provider = TruOpenAI()

# Answer Relevance: the judge sees the recorded question and answer and scores
# whether the answer addresses the question.
qa_relevance = Metric(
    implementation=openai_provider.relevance_with_cot_reasons,
    name="Answer Relevance",
    selectors={
        "prompt": Selector.select_record_input(),
        "response": Selector.select_record_output(),
    },
)

# Context Relevance: select_context(collect_list=False) feeds each retrieved
# chunk separately to the judge. agg=np.mean averages those per-chunk scores
# into one context-relevance value per query.
qs_relevance = Metric(
    implementation=openai_provider.context_relevance_with_cot_reasons,
    name="Context Relevance",
    selectors={
        "question": Selector.select_record_input(),
        "context": Selector.select_context(collect_list=False),
    },
    agg=np.mean,
)

# Groundedness: collect_list=True sends all retrieved context together as
# "source"; the recorded answer is the "statement". The judge scores how well
# the statement is supported by those sources.
groundedness = Metric(
    implementation=openai_provider.groundedness_measure_with_cot_reasons,
    name="Groundedness",
    selectors={
        "source": Selector.select_context(collect_list=True),
        "statement": Selector.select_record_output(),
    },
)

# Default feedback list used by get_prebuilt_trulens_recorder.
feedbacks = [qa_relevance, qs_relevance, groundedness]


def get_trulens_recorder(query_engine, feedbacks, app_id):
    # Returns a TruLlama recorder for query_engine that uses the passed feedbacks
    # and labels records with app_id. Used as a context manager around .query()
    # calls; those calls run the query engine and then the feedback judges.
    tru_recorder = TruLlama(
        query_engine,
        app_name=app_id,
        app_version="base",
        feedbacks=feedbacks,
    )
    return tru_recorder


def get_prebuilt_trulens_recorder(query_engine, app_id):
    # Same wrapped recorder as get_trulens_recorder, but always attaches the
    # module-level triad in `feedbacks`.
    tru_recorder = TruLlama(
        query_engine,
        app_name=app_id,
        app_version="base",
        feedbacks=feedbacks,
    )
    return tru_recorder


def build_sentence_window_index(
    document,
    llm,
    embed_model="local:BAAI/bge-small-en-v1.5",
    save_dir="sentence_index",
):
    # Returns a VectorStoreIndex where each node is a sentence with surrounding
    # sentences stored in metadata["window"]. If save_dir exists it loads the
    # persisted index; otherwise it builds from [document] and saves it there.
    # create the sentence window node parser w/ default settings
    node_parser = SentenceWindowNodeParser.from_defaults(
        window_size=3,
        window_metadata_key="window",
        original_text_metadata_key="original_text",
    )

    # Current LlamaIndex configures models on Settings instead of ServiceContext.
    Settings.llm = llm
    Settings.embed_model = embed_model

    if not os.path.exists(save_dir):
        sentence_index = VectorStoreIndex.from_documents(
            [document], transformations=[node_parser]
        )
        sentence_index.storage_context.persist(persist_dir=save_dir)
    else:
        sentence_index = load_index_from_storage(
            StorageContext.from_defaults(persist_dir=save_dir)
        )

    return sentence_index


def get_sentence_window_query_engine(
    sentence_index,
    similarity_top_k=6,
    rerank_top_n=2,
):
    # Returns a query engine over sentence_index. Retrieval finds sentences,
    # MetadataReplacementPostProcessor swaps each node's text for its window
    # metadata, and SentenceTransformerRerank keeps rerank_top_n candidates.
    # define postprocessors
    postproc = MetadataReplacementPostProcessor(target_metadata_key="window")
    rerank = SentenceTransformerRerank(
        top_n=rerank_top_n, model="BAAI/bge-reranker-base"
    )

    sentence_window_engine = sentence_index.as_query_engine(
        similarity_top_k=similarity_top_k, node_postprocessors=[postproc, rerank]
    )
    return sentence_window_engine


from llama_index.core.node_parser import HierarchicalNodeParser
from llama_index.core.node_parser import get_leaf_nodes
from llama_index.core.retrievers import AutoMergingRetriever
from llama_index.core.query_engine import RetrieverQueryEngine


def build_automerging_index(
    documents,
    llm,
    embed_model="local:BAAI/bge-small-en-v1.5",
    save_dir="merging_index",
    chunk_sizes=None,
):
    # Returns a VectorStoreIndex over the leaf chunks of a chunk hierarchy.
    # All hierarchy nodes (including parents) are stored in the index's docstore
    # so AutoMergingRetriever can later swap leaves for their parents. Loads from
    # save_dir when present, otherwise builds from documents and persists there.
    chunk_sizes = chunk_sizes or [2048, 512, 128]
    node_parser = HierarchicalNodeParser.from_defaults(chunk_sizes=chunk_sizes)
    nodes = node_parser.get_nodes_from_documents(documents)
    leaf_nodes = get_leaf_nodes(nodes)

    Settings.llm = llm
    Settings.embed_model = embed_model

    storage_context = StorageContext.from_defaults()
    storage_context.docstore.add_documents(nodes)

    if not os.path.exists(save_dir):
        automerging_index = VectorStoreIndex(
            leaf_nodes, storage_context=storage_context
        )
        automerging_index.storage_context.persist(persist_dir=save_dir)
    else:
        automerging_index = load_index_from_storage(
            StorageContext.from_defaults(persist_dir=save_dir)
        )
    return automerging_index


def get_automerging_query_engine(
    automerging_index,
    similarity_top_k=12,
    rerank_top_n=2,
):
    # Returns a RetrieverQueryEngine that retrieves similarity_top_k leaf nodes,
    # wraps them with AutoMergingRetriever so matched siblings merge into parents
    # using the stored hierarchy, then reranks down to rerank_top_n nodes for
    # the LLM answer.
    base_retriever = automerging_index.as_retriever(
        similarity_top_k=similarity_top_k
    )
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
