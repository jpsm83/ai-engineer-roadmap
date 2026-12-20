# L5: Extracting Tables

# This lesson extracts a table from a PDF and keeps both representations Unstructured
# provides: plain text and HTML in metadata.text_as_html. The HTML is then parsed
# with lxml to check its structure and handed to an LLM chain to summarize.
# Warning control
import warnings

warnings.filterwarnings("ignore")

import os
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

from unstructured_client import UnstructuredClient
from unstructured_client.models import operations, shared
from unstructured_client.models.errors import SDKError

from unstructured.staging.base import dict_to_elements

# Run from this script's folder so the tutorial's relative paths
# (example_files/, images/) resolve the same way they do in the notebook.
os.chdir(Path(__file__).resolve().parent)

# The notebook loaded these through Utils.py. Locally we read them directly
# from the environment / .env file. Add DLAI_API_KEY (or UNSTRUCTURED_API_KEY)
# to your .env file to extract the table through the Unstructured API.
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


# Example Document: Embedded Images and Tables
# Notebook: Image(filename="images/embedded-images-tables.jpg", height=600, width=600)

# Process the Document and Extract Tables
filename = "example_files/embedded-images-tables.pdf"

with open(filename, "rb") as f:
    files = shared.Files(
        content=f.read(),
        file_name=filename,
    )

# hi_res + yolox detects the table regions. skip_infer_table_types=[] means no file
# type is skipped from table inference, and pdf_infer_table_structure=True fills
# each Table element's text_as_html metadata with the recognized table markup.
req = shared.PartitionParameters(
    files=files,
    strategy="hi_res",
    hi_res_model_name="yolox",
    skip_infer_table_types=[],
    pdf_infer_table_structure=True,
)

# elements receives Element objects from the API response; it stays empty if the
# call is skipped or fails, which triggers the local fallback below.
elements = []
if DLAI_API_KEY:
    try:
        resp = s.general.partition(
            request=operations.PartitionRequest(partition_parameters=req)
        )
        elements = dict_to_elements(resp.elements)
    except SDKError as e:
        print(e)

# Local fallback when no Unstructured API key is configured (or the API call
# returned no elements): the API runs the document layout + table-transformer
# models remotely, so locally we extract the table from this PDF with pdfplumber
# and wrap it in the same Unstructured Table element.
if not elements:
    print(
        "No Unstructured API key configured (or API call returned no elements); "
        "using the local pdfplumber table extraction fallback for "
        "example_files/embedded-images-tables.pdf."
    )

    from html import escape

    import pdfplumber
    from unstructured.documents.elements import ElementMetadata, Table

    # pdfplumber reads page 1 and groups text into a grid using text alignment
    # for row and column boundaries. extract_tables() can return several tables,
    # so [0] takes the first one.
    with pdfplumber.open(filename) as pdf:
        page = pdf.pages[0]
        raw_table = page.extract_tables(
            {
                "vertical_strategy": "text",
                "horizontal_strategy": "text",
            }
        )[0]

    # Drop empty cells/rows and strip whitespace so header detection is simpler.
    rows = []
    for row in raw_table:
        cleaned = [(cell or "").strip() for cell in row]
        if any(cleaned):
            rows.append(cleaned)

    # A data row is recognized by having digits in at least four cells after the
    # first. This separates the wrapped header rows from the numeric body rows.
    def is_numeric_row(row):
        return sum(any(ch.isdigit() for ch in cell) for cell in row[1:]) >= 4

    first_data_row = next(i for i, row in enumerate(rows) if is_numeric_row(row))
    header_rows = rows[:first_data_row]
    data_rows = []
    for row in rows[first_data_row:]:
        if not is_numeric_row(row):
            break
        data_rows.append(row)

    # The PDF header spans several rows; combine each column's fragments into one
    # header cell so it becomes a single <th>.
    num_cols = max(len(row) for row in header_rows)
    header_cells = []
    for col in range(num_cols):
        parts = [row[col] for row in header_rows if col < len(row) and row[col]]
        header_cells.append(" ".join(parts))

    # The PDF's symbol font maps the minus sign to the placeholder "(cid:3)";
    # replace it with a real Unicode minus so later HTML/text stays readable.
    header_cells = [cell.replace("(cid:3)", "\u2212") for cell in header_cells]
    data_rows = [
        [cell.replace("(cid:3)", "\u2212") for cell in row] for row in data_rows
    ]

    # Build the table HTML by hand, escaping cell text so it stays valid markup.
    # row_to_html returns one <tr>; headers use <th>, body rows use <td>.
    def row_to_html(row, tag):
        return "<tr>" + "".join(
            f"<{tag}>{escape(cell)}</{tag}>" for cell in row
        ) + "</tr>"

    # local_table_html mirrors the API's text_as_html field; local_table_text is
    # the flattened text version. Both are attached to the Table element below.
    local_table_html = (
        "<table><thead>"
        + row_to_html(header_cells, "th")
        + "</thead><tbody>"
        + "".join(row_to_html(row, "td") for row in data_rows)
        + "</tbody></table>"
    )
    local_table_text = " ".join(
        header_cells + [cell for row in data_rows for cell in row]
    )

    # Wrap the fallback result in the same Unstructured Table element shape the
    # API would return, so the rest of the script works unchanged.
    elements = [
        Table(
            text=local_table_text,
            metadata=ElementMetadata(
                text_as_html=local_table_html,
                filename=os.path.basename(filename),
                page_number=1,
            ),
        )
    ]


# Keep only Table elements, then print the flattened text representation of the
# first one. metadata.text_as_html is the other representation, used next.
tables = [el for el in elements if el.category == "Table"]

print(tables[0].text)

table_html = tables[0].metadata.text_as_html

# Parse the HTML string with lxml to confirm it is well formed and to print an
# indented copy. remove_blank_text drops whitespace nodes between tags.
from io import StringIO
from lxml import etree

parser = etree.XMLParser(remove_blank_text=True)
file_obj = StringIO(table_html)
tree = etree.parse(file_obj, parser)
print(etree.tostring(tree, pretty_print=True).decode())

# Notebook: from IPython.core.display import HTML
# Notebook: HTML(table_html)
# Print the raw HTML that will be passed to the LLM below.
print(table_html)

from langchain_openai import ChatOpenAI
from langchain_core.documents import Document
# The tutorial imports load_summarize_chain from langchain.chains.summarize.
# On current LangChain / Python 3.14 that legacy chain lives in langchain_classic.
from langchain_classic.chains.summarize import load_summarize_chain

# Summarization calls OpenAI, so skip it cleanly when no key is configured.
if not os.getenv("OPENAI_API_KEY"):
    print(
        "Skipping table summarization: set OPENAI_API_KEY in your .env file "
        "and run the script again."
    )
else:
    # gpt-3.5-turbo-1106 from the tutorial has been deprecated by OpenAI.
    # ChatOpenAI is the chat wrapper; temperature=0 makes the answer repeatable.
    llm = ChatOpenAI(temperature=0, model="gpt-4o-mini")
    # chain_type="stuff" puts the whole document into one prompt passed to the LLM.
    # Loading the chain builds the prompt template; invoke runs it on the table.
    chain = load_summarize_chain(llm, chain_type="stuff")
    # Document wraps one piece of content. Passing table_html lets the model see
    # the table's row/column markup, and the result dict exposes output_text.
    result = chain.invoke([Document(page_content=table_html)])
    print(result["output_text"])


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
