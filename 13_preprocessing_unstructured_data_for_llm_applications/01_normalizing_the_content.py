# L2: Normalizing the Content

# This script introduces Unstructured's normalized "element" output.
# Each parser turns a document into a list of typed elements (Title, NarrativeText,
# Table, ...), each with its own text and metadata. The rest of the lesson shows
# that the same element shape comes back from HTML, PowerPoint, and PDF sources.
# Warning control
import warnings

# Hide noisy dependency warnings so the printed elements stand out.
warnings.filterwarnings("ignore")

import json
import os
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

from unstructured_client import UnstructuredClient
from unstructured_client.models import operations, shared
from unstructured_client.models.errors import SDKError

from unstructured.partition.html import partition_html
from unstructured.partition.pptx import partition_pptx
from unstructured.staging.base import dict_to_elements, elements_to_json

# Run from this script's folder so the tutorial's relative paths
# (example_files/, images/) resolve the same way they do in the notebook.
os.chdir(Path(__file__).resolve().parent)

# The notebook loaded these through Utils.py. Locally we read them directly
# from the environment / .env file. Add DLAI_API_KEY (or UNSTRUCTURED_API_KEY)
# to your .env file to run the PDF section through the Unstructured API.
_ = load_dotenv(find_dotenv())

DLAI_API_KEY = os.getenv("DLAI_API_KEY") or os.getenv("UNSTRUCTURED_API_KEY")
DLAI_API_URL = (
    os.getenv("DLAI_API_URL")
    or os.getenv("UNSTRUCTURED_API_URL")
    or "https://api.unstructured.io/"
)

# UnstructuredClient is the handle for the hosted Unstructured API. The key
# authenticates requests and the URL picks the server; it is only used by the
# PDF section below, since HTML and PPTX are parsed locally in-process.
s = UnstructuredClient(
    api_key_auth=DLAI_API_KEY,
    server_url=DLAI_API_URL,
)


# Example Document: Medium Blog HTML Page
# Notebook: Image(filename="images/HTML_demo.png", height=600, width=600)

# partition_html reads the local HTML file and returns Element objects in reading
# order. Each element already carries a category, text, and metadata fields.
filename = "example_files/medium_blog.html"
elements = partition_html(filename=filename)

# to_dict() converts each Element to the JSON-friendly shape the API and staging
# helpers use. Only elements 11-15 are printed to keep the sample output short.
element_dict = [el.to_dict() for el in elements]
example_output = json.dumps(element_dict[11:15], indent=2)
print(example_output)


# Example Doc: MSFT PowerPoint on OpenAI
# Notebook: Image(filename="images/pptx_slide.png", height=600, width=600)

# partition_pptx walks the slides in order and produces the same Element shape
# as the HTML parser. Here every element is printed to show the full slide deck.
filename = "example_files/msft_openai.pptx"
elements = partition_pptx(filename=filename)

# to_dict() gives the same normalized keys as above; this confirms the output
# format is shared across file types.
element_dict = [el.to_dict() for el in elements]
element_json = json.dumps(element_dict[:], indent=2)
print(element_json)


# Example Document: PDF on Chain-of-Thought
# Notebook: Image(filename="images/cot_paper.png", height=600, width=600)

filename = "example_files/CoT.pdf"

# The API receives the file bytes inside shared.Files, together with the original
# name so it can pick the right parser from the extension.
with open(filename, "rb") as f:
    files = shared.Files(
        content=f.read(),
        file_name=filename,
    )

# PartitionParameters is the request body. "hi_res" runs layout/OCR models rather
# than a plain text extractor, pdf_infer_table_structure asks for table elements
# with HTML in metadata, and languages hints the OCR model.
req = shared.PartitionParameters(
    files=files,
    strategy="hi_res",
    pdf_infer_table_structure=True,
    languages=["eng"],
)

# The API response is stored here only on success. The rest of the script checks
# this variable before printing, so a skipped or failed call stays harmless.
resp = None
if not DLAI_API_KEY:
    print(
        "Skipping the PDF API example: set DLAI_API_KEY (or UNSTRUCTURED_API_KEY) "
        "in your .env file and run the script again."
    )
else:
    # general.partition sends the prepared request and returns a response whose
    # .elements list holds plain dicts (not Element objects) in the same normalized
    # shape. Print the first three first, then the whole list below.
    try:
        resp = s.general.partition(
            request=operations.PartitionRequest(partition_parameters=req)
        )
        print(json.dumps(resp.elements[:3], indent=2))
    except SDKError as e:
        print(e)

# Notebook rendered the full response with JSON(...); print it instead.
if resp is not None:
    print(json.dumps(resp.elements, indent=2))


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
