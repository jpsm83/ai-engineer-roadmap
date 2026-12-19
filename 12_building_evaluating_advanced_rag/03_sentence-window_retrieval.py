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

from llama_index.core import Document

# Join the loaded documents' text into one Document so the parser below sees
# the whole PDF as a single input.
document = Document(text="\n\n".join([doc.text for doc in documents]))

# Window-sentence retrieval setup

from llama_index.core.node_parser import SentenceWindowNodeParser

# SentenceWindowNodeParser creates one node per sentence. Each node's metadata
# stores its surrounding sentences under "window" and the original sentence
# under "original_text". window_size=3 means three sentences on each side.
# create the sentence window node parser w/ default settings
node_parser = SentenceWindowNodeParser.from_defaults(
    window_size=3,
    window_metadata_key="window",
    original_text_metadata_key="original_text",
)

# Demo text to see how the parser splits sentences and fills metadata.
text = "hello. how are you? I am fine!  "

# get_nodes_from_documents parses text into sentence nodes; node.text is the
# sentence itself, while metadata["window"] holds its wider context.
nodes = node_parser.get_nodes_from_documents([Document(text=text)])

print([x.text for x in nodes])

print(nodes[1].metadata["window"])

text = "hello. foo bar. cat dog. mouse"

# A second demo with more sentences shows how each node's window spans its
# neighbors, and nodes[0].metadata["window"] shows the first sentence's window.
nodes = node_parser.get_nodes_from_documents([Document(text=text)])

print([x.text for x in nodes])

print(nodes[0].metadata["window"])

# Building the index

from llama_index.llms.openai import OpenAI

# gpt-3.5-turbo from the tutorial has been shut down, so use the current model.
llm = OpenAI(model="gpt-4o-mini", temperature=0.1)

from llama_index.core import Settings

# Current LlamaIndex configures models on Settings instead of ServiceContext.
# Settings.node_parser also tells the index how to split documents if no
# explicit transformations are supplied.
Settings.llm = llm
Settings.embed_model = "local:BAAI/bge-small-en-v1.5"
Settings.node_parser = node_parser

from llama_index.core import VectorStoreIndex

# transformations=[node_parser] runs the sentence-window parser, then embeds
# each sentence node while keeping the window metadata beside it.
sentence_index = VectorStoreIndex.from_documents(
    [document], transformations=[node_parser]
)

# persist writes the index's nodes, vectors, and docstore to disk for reuse.
sentence_index.storage_context.persist(
    persist_dir=str(BASE_DIR / "sentence_index")
)

# This block of code is optional to check
# if an index file exist, then it will load it
# if not, it will rebuild it

import os
from llama_index.core import StorageContext, load_index_from_storage

# Load the persisted index when the directory exists; otherwise rebuild it from
# the document with the same parser and save it. Either branch replaces the
# sentence_index variable set above with an index ready for querying.
if not os.path.exists(BASE_DIR / "sentence_index"):
    sentence_index = VectorStoreIndex.from_documents(
        [document], transformations=[node_parser]
    )

    sentence_index.storage_context.persist(
        persist_dir=str(BASE_DIR / "sentence_index")
    )
else:
    sentence_index = load_index_from_storage(
        StorageContext.from_defaults(
            persist_dir=str(BASE_DIR / "sentence_index")
        )
    )

# Building the postprocessor

from llama_index.core.postprocessor import MetadataReplacementPostProcessor

# MetadataReplacementPostProcessor swaps each retrieved node's text with its
# metadata["window"] value, giving the LLM the surrounding sentences instead of
# only the matched sentence.
postproc = MetadataReplacementPostProcessor(
    target_metadata_key="window"
)

from llama_index.core.schema import NodeWithScore
from copy import deepcopy

# Wrap each demo node with a score to mimic retrieval results. nodes_old keeps
# a deep copy so the original sentence text can be compared after postprocessing.
scored_nodes = [NodeWithScore(node=x, score=1.0) for x in nodes]
nodes_old = [deepcopy(n) for n in nodes]

print(nodes_old[1].text)

# postprocess_nodes returns a new list of scored nodes whose .text has been
# replaced by the window metadata; node index 1 now shows the wider context.
replaced_nodes = postproc.postprocess_nodes(scored_nodes)

print(replaced_nodes[1].text)

# Adding a reranker

from llama_index.core.postprocessor import SentenceTransformerRerank

# BAAI/bge-reranker-base
# link: https://huggingface.co/BAAI/bge-reranker-base
# The reranker is a cross-encoder that rescores candidate nodes against the
# query and keeps only the top_n highest-scoring ones.
rerank = SentenceTransformerRerank(
    top_n=2, model="BAAI/bge-reranker-base"
)

from llama_index.core import QueryBundle
from llama_index.core.schema import TextNode, NodeWithScore

# Build a query bundle plus two demo candidate nodes with starting scores.
query = QueryBundle("I want a dog.")

scored_nodes = [
    NodeWithScore(node=TextNode(text="This is a cat"), score=0.6),
    NodeWithScore(node=TextNode(text="This is a dog"), score=0.4),
]

# postprocess_nodes reranks the candidates using the query and returns up to
# top_n nodes in the new order with updated relevance scores.
reranked_nodes = rerank.postprocess_nodes(
    scored_nodes, query_bundle=query
)

print([(x.text, x.score) for x in reranked_nodes])

# Runing the query engine

# as_query_engine retrieves similarity_top_k nodes, then runs node_postprocessors
# in order: first expand each sentence into its window, then rerank the windows.
sentence_window_engine = sentence_index.as_query_engine(
    similarity_top_k=6, node_postprocessors=[postproc, rerank]
)

window_response = sentence_window_engine.query(
    "What are the keys to building a career in AI?"
)

from llama_index.core.response.notebook_utils import display_response

# display_response renders the answer along with its source nodes and scores.
display_response(window_response)

# Putting it all Together

from llama_index.core import StorageContext


def build_sentence_window_index(
    documents,
    llm,
    embed_model="local:BAAI/bge-small-en-v1.5",
    sentence_window_size=3,
    save_dir="sentence_index",
):
    # Same sentence-window setup as above, packaged as a reusable helper.
    # Returns a VectorStoreIndex built from the documents with sentence nodes and
    # window metadata, loading it from save_dir when that directory already exists.
    # create the sentence window node parser w/ default settings
    node_parser = SentenceWindowNodeParser.from_defaults(
        window_size=sentence_window_size,
        window_metadata_key="window",
        original_text_metadata_key="original_text",
    )
    Settings.llm = llm
    Settings.embed_model = embed_model
    Settings.node_parser = node_parser
    if not os.path.exists(save_dir):
        sentence_index = VectorStoreIndex.from_documents(
            documents, transformations=[node_parser]
        )
        sentence_index.storage_context.persist(persist_dir=save_dir)
    else:
        sentence_index = load_index_from_storage(
            StorageContext.from_defaults(persist_dir=save_dir),
        )

    return sentence_index


def get_sentence_window_query_engine(
    sentence_index, similarity_top_k=6, rerank_top_n=2
):
    # Builds the two postprocessors from the demo and attaches them to the index
    # in order: expand retrieved sentences into windows, then rerank and keep
    # rerank_top_n candidates. Returns a query engine ready for .query().
    # define postprocessors
    postproc = MetadataReplacementPostProcessor(target_metadata_key="window")
    rerank = SentenceTransformerRerank(
        top_n=rerank_top_n, model="BAAI/bge-reranker-base"
    )

    sentence_window_engine = sentence_index.as_query_engine(
        similarity_top_k=similarity_top_k, node_postprocessors=[postproc, rerank]
    )
    return sentence_window_engine

from llama_index.llms.openai import OpenAI

# Build/load the sentence-window index for the full document and wrap it in the
# query engine. Here build_sentence_window_index receives [document] as a list,
# matching its documents argument.
index = build_sentence_window_index(
    [document],
    llm=OpenAI(model="gpt-4o-mini", temperature=0.1),
    save_dir=str(BASE_DIR / "sentence_index"),
)

query_engine = get_sentence_window_query_engine(index, similarity_top_k=6)

# TruLens Evaluation

# Read the generated evaluation questions, one stripped line per question.
eval_questions = []
with open(BASE_DIR / "generated_questions.text", 'r') as file:
    for line in file:
        # Remove newline character and convert to integer
        item = line.strip()
        eval_questions.append(item)

from trulens.core import TruSession

# run_evals queries each question through query_engine inside a tru_recorder
# recording context, so each question becomes one traced, feedback-scored record.
def run_evals(eval_questions, tru_recorder, query_engine):
    for question in eval_questions:
        with tru_recorder as recording:
            response = query_engine.query(question)

from utils import get_prebuilt_trulens_recorder

from trulens.dashboard import run_dashboard

# Clear earlier TruLens records before the two window-size experiments.
TruSession().reset_database()

# Sentence window size = 1

# First experiment: window_size=1 stores one sentence of context per side.
# Each experiment persists to its own save_dir so the indexes do not collide.
sentence_index_1 = build_sentence_window_index(
    documents,
    llm=OpenAI(model="gpt-4o-mini", temperature=0.1),
    embed_model="local:BAAI/bge-small-en-v1.5",
    sentence_window_size=1,
    save_dir=str(BASE_DIR / "sentence_index_1"),
)

sentence_window_engine_1 = get_sentence_window_query_engine(
    sentence_index_1
)

# Wrap the engine with the shared triad recorder and evaluate every question.
tru_recorder_1 = get_prebuilt_trulens_recorder(
    sentence_window_engine_1,
    app_id='sentence window engine 1'
)

run_evals(eval_questions, tru_recorder_1, sentence_window_engine_1)

# launches on http://localhost:8501/
run_dashboard(TruSession())

# Note about the dataset of questions
# - Since this evaluation process takes a long time to run, the following file
#   generated_questions.text contains one question (the one mentioned in the
#   lecture video).
# - If you would like to explore other possible questions, feel free to explore
#   the file directory. You'll see the following .text files:
#   - generated_questions_01_05.text
#   - generated_questions_06_10.text
#   - generated_questions_11_15.text
#   - generated_questions_16_20.text
#   - generated_questions_21_24.text
# Note that running an evaluation on more than one question can take some time,
# so we recommend choosing one of these files (with 5 questions each) to run and
# explore the results.
# - For evaluating a personal project, an eval set of 20 is reasonable.
# - For evaluating business applications, you may need a set of 100+ in order to
#   cover all the use cases thoroughly.
# - Note that since API calls can sometimes fail, you may occasionally see null
#   responses, and would want to re-run your evaluations. So running your
#   evaluations in smaller batches can also help you save time and cost by only
#   re-running the evaluation on the batches with issues.

# Reload the same question list into a fresh list for the second experiment.
eval_questions = []
with open(BASE_DIR / "generated_questions.text", 'r') as file:
    for line in file:
        # Remove newline character and convert to integer
        item = line.strip()
        eval_questions.append(item)

# Sentence window size = 3

# Second experiment: window_size=3 gives each sentence node a wider surrounding
# window. Its own save_dir and app_id keep it separate from the size-1 app.
sentence_index_3 = build_sentence_window_index(
    documents,
    llm=OpenAI(model="gpt-4o-mini", temperature=0.1),
    embed_model="local:BAAI/bge-small-en-v1.5",
    sentence_window_size=3,
    save_dir=str(BASE_DIR / "sentence_index_3"),
)
sentence_window_engine_3 = get_sentence_window_query_engine(
    sentence_index_3
)

tru_recorder_3 = get_prebuilt_trulens_recorder(
    sentence_window_engine_3,
    app_id='sentence window engine 3'
)

# Reuse run_evals to score the size-3 engine on the same questions.
run_evals(eval_questions, tru_recorder_3, sentence_window_engine_3)

# launches on http://localhost:8501/
run_dashboard(TruSession())
