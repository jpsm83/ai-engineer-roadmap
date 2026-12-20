# L4: Preprocessing PDFs and Images

# This lesson parses the same news article as HTML and as PDF, then compares the
# element categories each path produces. It moves from local parsers to the hosted
# "hi_res" layout model to show how document layout detection changes the output.
# Warning control
import warnings

warnings.filterwarnings("ignore")

import os
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

from unstructured_client import UnstructuredClient
from unstructured_client.models import operations, shared
from unstructured_client.models.errors import SDKError

from unstructured.partition.html import partition_html
from unstructured.partition.pdf import partition_pdf

from unstructured.staging.base import dict_to_elements

# Run from this script's folder so the tutorial's relative paths
# (example_files/, images/) resolve the same way they do in the notebook.
os.chdir(Path(__file__).resolve().parent)

# The notebook loaded these through Utils.py. Locally we read them directly
# from the environment / .env file. Add DLAI_API_KEY (or UNSTRUCTURED_API_KEY)
# to your .env file to pre-process the PDF with document layout detection
# through the Unstructured API.
_ = load_dotenv(find_dotenv())

DLAI_API_KEY = os.getenv("DLAI_API_KEY") or os.getenv("UNSTRUCTURED_API_KEY")
DLAI_API_URL = (
    os.getenv("DLAI_API_URL")
    or os.getenv("UNSTRUCTURED_API_URL")
    or "https://api.unstructured.io/"
)

# API client used later for the document layout detection request; the local
# HTML and fast PDF sections below do not touch it.
s = UnstructuredClient(
    api_key_auth=DLAI_API_KEY,
    server_url=DLAI_API_URL,
)


# Example Document: News in PDF and HTML
# View the content of the files
# - example_files/el_nino.pdf
# - example_files/el_nino.html
# Notebook: Image(filename="images/el_nino.png", height=600, width=600)

# Process the Document as HTML
# partition_html gives local Element objects. category is the element type (Title,
# NarrativeText, ...) and text is its content; print the first ten to sample them.
filename = "example_files/el_nino.html"
html_elements = partition_html(filename=filename)

for element in html_elements[:10]:
    print(f"{element.category.upper()}: {element.text}")


# Process the Document with Document Layout Detection
# partition_pdf(strategy="fast") extracts PDF text quickly without a layout model.
# This gives a local baseline before the API layout-detection run below.
filename = "example_files/el_nino.pdf"
pdf_elements = partition_pdf(filename=filename, strategy="fast")

for element in pdf_elements[:10]:
    print(f"{element.category.upper()}: {element.text}")

# Prepare the same PDF for the Unstructured API. strategy="hi_res" with
# hi_res_model_name="yolox" asks for the YOLOX layout model to detect regions
# (headings, paragraphs, tables) before extracting their text.
with open(filename, "rb") as f:
    files = shared.Files(
        content=f.read(),
        file_name=filename,
    )

req = shared.PartitionParameters(
    files=files,
    strategy="hi_res",
    hi_res_model_name="yolox",
)

# dld_elements stays empty if the key is missing or the API fails, so the loops
# and counts below still run (just with an empty list).
dld_elements = []
if not DLAI_API_KEY:
    print(
        "Skipping the document layout detection API example: set DLAI_API_KEY "
        "(or UNSTRUCTURED_API_KEY) in your .env file and run the script again."
    )
else:
    # The API returns element dicts; dict_to_elements converts them to Element
    # objects so .category and .text work the same way as the local results.
    try:
        resp = s.general.partition(
            request=operations.PartitionRequest(partition_parameters=req)
        )
        dld_elements = dict_to_elements(resp.elements)
    except SDKError as e:
        print(e)

# Print the first ten layout-detected elements to compare with the HTML output.
for element in dld_elements[:10]:
    print(f"{element.category.upper()}: {element.text}")

# Compare the two parsers: total element counts and how often each category occurs.
# Counter(...).most_common() lists category frequencies from most to least common.
import collections

print(len(html_elements))

html_categories = [el.category for el in html_elements]
print(collections.Counter(html_categories).most_common())

print(len(dld_elements))

dld_categories = [el.category for el in dld_elements]
print(collections.Counter(dld_categories).most_common())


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
