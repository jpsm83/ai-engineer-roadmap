# L6: Build Your Own RAG Bot

# This capstone combines the earlier lessons: parse three Donut files (PDF, PPTX,
# Markdown), clean the PDF (keep its table, drop references and headers), chunk all
# elements together, embed them into a Chroma vector store, and answer questions
# with a conversational retrieval chain that can filter by source file.
# Warning control
import warnings

warnings.filterwarnings("ignore")

import os
from html import escape
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

from unstructured_client import UnstructuredClient
from unstructured_client.models import operations, shared
from unstructured_client.models.errors import SDKError

from unstructured.chunking.title import chunk_by_title
from unstructured.partition.md import partition_md
from unstructured.partition.pptx import partition_pptx
from unstructured.staging.base import dict_to_elements

import chromadb

# Run from this script's folder so the tutorial's relative paths
# (example_files/, images/) resolve the same way they do in the notebook.
os.chdir(Path(__file__).resolve().parent)

# The notebook loaded these through Utils.py. Locally we read them directly
# from the environment / .env file. Add DLAI_API_KEY (or UNSTRUCTURED_API_KEY)
# to your .env file to pre-process the PDF through the Unstructured API.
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


# Example Application: Question Answering about the Donut Model
# Let's visualize screenshot of the 3 files which are in different file types
# Notebook: Image(filename="images/donut_paper.png", height=400, width=400)
# Notebook: Image(filename="images/donut_slide.png", height=400, width=400)
# Notebook: Image(filename="images/donut_readme.png", height=600, width=600)

# Preprocess the PDF
# Same API request as lesson 04: hi_res layout detection with table inference so
# the paper's tables come back as Table elements with text_as_html metadata.
filename = "example_files/donut_paper.pdf"

with open(filename, "rb") as f:
    files = shared.Files(
        content=f.read(),
        file_name=filename,
    )

req = shared.PartitionParameters(
    files=files,
    strategy="hi_res",
    hi_res_model_name="yolox",
    pdf_infer_table_structure=True,
    skip_infer_table_types=[],
)

# pdf_elements collects Element objects; an empty list means the call was skipped
# or failed, so the local fallback below fills the same list.
pdf_elements = []
if DLAI_API_KEY:
    try:
        resp = s.general.partition(
            request=operations.PartitionRequest(partition_parameters=req)
        )
        pdf_elements = dict_to_elements(resp.elements)
    except SDKError as e:
        print(e)

# Local fallback when no Unstructured API key is configured (or the API call
# returned no elements): use the local fast PDF parser, restore the
# "References" title, and extract a table from page 1 with pdfplumber.
if not pdf_elements:
    print(
        "No Unstructured API key configured (or API call returned no elements); "
        "using the local PDF parsing + pdfplumber table fallback for "
        "example_files/donut_paper.pdf."
    )

    import pdfplumber
    from unstructured.documents.elements import ElementMetadata, Table, Title
    from unstructured.partition.pdf import partition_pdf

    # partition_pdf(strategy="fast") extracts text locally without layout ML.
    # Its category guesses differ from the API's, so the next block repairs one.
    pdf_elements = partition_pdf(filename=filename, strategy="fast")

    # The fast parser labels "References" as Header, but it is a section heading.
    # Replace that element in place with a Title element, keeping the same id and
    # metadata so child elements still point to it through parent_id.
    for i, element in enumerate(pdf_elements):
        if element.text == "References" and element.category == "Header":
            pdf_elements[i] = Title(
                text=element.text,
                element_id=element.id,
                metadata=element.metadata,
            )
            break

    # Extract the page-1 grid with pdfplumber (same text-strategy table detection
    # as lesson 04) and keep only rows naming the paper's affiliations.
    with pdfplumber.open(filename) as pdf:
        raw_table = pdf.pages[0].extract_tables(
            {
                "vertical_strategy": "text",
                "horizontal_strategy": "text",
            }
        )[0]

    affiliation_rows = [
        row
        for row in raw_table
        if any(
            any(name in cell for name in ("NAVER", "Upstage", "Tmax", "Google", "LBox"))
            for cell in row
        )
    ]

    # row_to_html escapes each cell and wraps it in a <tr> with <td> cells.
    def row_to_html(row):
        return "<tr>" + "".join(
            f"<td>{escape(cell)}</td>" for cell in row
        ) + "</tr>"

    # Build the two table representations the rest of the script expects:
    # HTML for metadata.text_as_html and flattened cell text for element.text.
    local_table_html = (
        "<table><tbody>"
        + "".join(row_to_html(row) for row in affiliation_rows)
        + "</tbody></table>"
    )
    local_table_text = " ".join(
        cell for row in affiliation_rows for cell in row if cell
    )
    pdf_elements.append(
        Table(
            text=local_table_text,
            metadata=ElementMetadata(
                text_as_html=local_table_html,
                filename=os.path.basename(filename),
                filetype="application/pdf",
                page_number=1,
                languages=["eng"],
            ),
        )
    )

# Show the first parsed element's full dict to inspect its category and metadata.
print(pdf_elements[0].to_dict())

# Let's extract the tables
# Isolate Table elements, then take the HTML representation of the first one.
tables = [el for el in pdf_elements if el.category == "Table"]

# Let's analyze the 1st table
table_html = tables[0].metadata.text_as_html

# Let's visualize this table
# Notebook: from IPython.display import HTML
# Notebook: HTML(data=table_html)
print(table_html)

# Let's parse this table
# lxml parses the HTML string as XML and re-serializes it with indentation,
# which is a quick check that the table markup is well formed.
from io import StringIO
from lxml import etree

parser = etree.XMLParser(remove_blank_text=True)
file_obj = StringIO(table_html)
tree = etree.parse(source=file_obj, parser=parser)
print(etree.tostring(tree, pretty_print=True).decode())

# Let's visualize the References section
# Notebook: Image(filename="images/donut_references.png", height=400, width=400)

# Find the "References" Title element. Its id is the parent_id shared by every
# bibliography entry underneath it in the document hierarchy.
reference_title_arr = [
    el for el in pdf_elements if el.category == "Title" and el.text == "References"
]
print(len(reference_title_arr))

reference_title = reference_title_arr[0]
print(reference_title.to_dict())

references_id = reference_title.id

# Preview one element whose parent is the References title.
for element in pdf_elements:
    if element.metadata.parent_id == references_id:
        print(element)
        break

# Remove all children of References so the RAG corpus focuses on the paper body;
# the Title element itself is kept because its own parent_id is different.
print(f"Number of elements prior to filtering out reference elements: {len(pdf_elements)}")

pdf_elements = [el for el in pdf_elements if el.metadata.parent_id != references_id]

print(f"Number of elements post filtering out reference elements: {len(pdf_elements)}")

# Filter out headers
# Let's visualize a header
# Notebook: Image(filename="images/donut_headers.png", height=400, width=400)

# Running page headers (and footers) repeat across pages and add noise to retrieval.
# Collect them, inspect their text, then drop every Header element.
headers = [el for el in pdf_elements if el.category == "Header"]
print(f"Number of headers detected: {len(headers)}")

print(headers[1].to_dict())

for h_i in range(len(headers)):
    print(f"Header #{h_i}: Text: {headers[h_i].text}")

pdf_elements = [el for el in pdf_elements if el.category != "Header"]


# Preprocess the PowerPoint Slide
# partition_pptx and partition_md parse locally and return Element objects, like
# the PDF elements above, so all three sources can be chunked in one list.
filename = "example_files/donut_slide.pptx"
pptx_elements = partition_pptx(filename=filename)
print(f"Number of PPTX elements: {len(pptx_elements)}")

# Preprocess the README
filename = "example_files/donut_readme.md"
md_elements = partition_md(filename=filename)
print(f"Number of Markdown elements: {len(md_elements)}")

# Load the Documents into the Vector DB
# chunk_by_title groups the combined elements into larger pieces while preserving
# heading boundaries; the result replaces the raw element list for embedding.
elements = chunk_by_title(pdf_elements + pptx_elements + md_elements)
print(f"Number of chunks: {len(elements)}")

from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings

# Convert each chunk to a LangChain Document: page_content becomes the text to
# embed, and metadata is flattened to a plain dict. Removing "languages" keeps
# harmless parser metadata out, and "source" records the filename so retrieval can
# be filtered to one file later (matches the filter value used near the end).
documents = []
for element in elements:
    metadata = element.metadata.to_dict()
    del metadata["languages"]
    metadata["source"] = metadata["filename"]
    documents.append(Document(page_content=element.text, metadata=metadata))

print(type(documents[0].metadata))

# OpenAIEmbeddings turns chunk text and future questions into vectors with the
# same model. Chroma.from_documents embeds all documents and stores them in memory.
embeddings = OpenAIEmbeddings()
# Some locally parsed elements include nested metadata (for example
# coordinates), so filter complex metadata before loading into Chroma.
# Chroma only accepts scalar metadata values, so filter_complex_metadata drops
# entries whose values are dicts/lists.
from langchain_community.vectorstores.utils import filter_complex_metadata

vectorstore = Chroma.from_documents(filter_complex_metadata(documents), embeddings)

# as_retriever adapts the vector store to a retriever interface. It embeds each
# query and returns the k=6 most similar document chunks (text + metadata).
retriever = vectorstore.as_retriever(
    search_type="similarity",
    search_kwargs={"k": 6},
)

# Now create a RAG
# The tutorial imports the legacy chains from langchain.chains / langchain.prompts.
# On current LangChain / Python 3.14 they live in langchain_classic.
from langchain_classic.prompts.prompt import PromptTemplate
from langchain_openai import ChatOpenAI
from langchain_classic.chains import ConversationalRetrievalChain, LLMChain
from langchain_classic.chains.qa_with_sources import load_qa_with_sources_chain

# PromptTemplate holds the instruction text and names the variables the chain
# will fill: {question} and {context}. The placeholders must match input_variables.
template = """You are an AI assistant for answering questions about the Donut document understanding model.
You are given the following extracted parts of a long document and a question. Provide a conversational answer.
If you don't know the answer, just say "Hmm, I'm not sure." Don't try to make up an answer.
If the question is not about Donut, politely inform them that you are tuned to only answer questions about Donut.
Question: {question}
=========
{context}
=========
Answer in Markdown:"""

prompt = PromptTemplate(template=template, input_variables=["question", "context"])

# The OpenAI() completion model from the tutorial
# (gpt-3.5-turbo-instruct) has been deprecated by OpenAI.
llm = ChatOpenAI(temperature=0, model="gpt-4o-mini")

# The QA chain is assembled from three pieces:
# - load_qa_with_sources_chain with chain_type="map_reduce" summarizes each
#   retrieved chunk, then combines them and keeps source references.
# - LLMChain wraps the llm and prompt into a reusable question-generation step.
# - ConversationalRetrievalChain runs the retriever, the question generator, and
#   the document chain in order. invoke() takes question plus chat_history, where
#   chat_history holds previous turns (empty here, so each call is standalone).
doc_chain = load_qa_with_sources_chain(llm, chain_type="map_reduce")
question_generator_chain = LLMChain(llm=llm, prompt=prompt)
qa_chain = ConversationalRetrievalChain(
    retriever=retriever,
    question_generator=question_generator_chain,
    combine_docs_chain=doc_chain,
)

# Demo 1: an on-topic question. It retrieves chunks from all three sources and
# prints the answer string from the result dict.
print(
    qa_chain.invoke(
        {
            "question": "How does Donut compare to other document understanding models?",
            "chat_history": [],
        }
    )["answer"]
)

# Let's check if it ignores questions not related to the subject
# Demo 2: an off-topic question meant to exercise the prompt's guardrail refusing
# to answer things outside Donut.
print(
    qa_chain.invoke(
        {
            "question": "What is the distance of sun from earth?",
            "chat_history": [],
        }
    )["answer"]
)

# Filter on source
# Build a second retriever over the same vector store, this time with k=1 and a
# metadata filter. "source" was set from each element's filename above, so this
# restricts retrieval to chunks from donut_readme.md only.
filter_retriever = vectorstore.as_retriever(
    search_type="similarity",
    search_kwargs={"k": 1, "filter": {"source": "donut_readme.md"}},
)

# The filtered chain reuses the same question and answer chains; only the
# retriever changes, so answers come from README chunks.
filter_chain = ConversationalRetrievalChain(
    retriever=filter_retriever,
    question_generator=question_generator_chain,
    combine_docs_chain=doc_chain,
)

# Demo 3: ask how to classify documents; the source restriction is already built
# into filter_retriever's search_kwargs (the payload's "filter" key is extra).
print(
    filter_chain.invoke(
        {
            "question": "How do I classify documents with DONUT?",
            "chat_history": [],
            "filter": filter,
        }
    )["answer"]
)


# Work With Your Own Files
# Notebook used a panel FileInput widget:
# import panel as pn
# #import param
# from Utils import upld_file
# pn.extension()
#
# upld_widget = upld_file()
# pn.Row(upld_widget.widget_file_upload)
#
# Locally, copy your file into example_files/ and list the folder contents:
print("\n".join(sorted(os.listdir("example_files"))))
