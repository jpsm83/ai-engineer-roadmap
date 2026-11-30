from pathlib import Path

import requests
import yt_dlp
from bs4 import BeautifulSoup
from dotenv import load_dotenv, find_dotenv
from langchain_core.documents import Document
from langchain_pymupdf4llm import PyMuPDF4LLMLoader
from openai import OpenAI

# Load OPENAI_API_KEY from a local .env file.
# The Whisper call below reads that key through the OpenAI client.
_ = load_dotenv(find_dotenv())  # read local .env file
client = OpenAI()

# PDFs. PyMuPDF4LLMLoader reads one lecture and load() returns a list of
# Document objects, one per page. page_content is the page text. metadata
# is a dict, usually the file path and the page number. Splitting and
# retrieval in the later lessons start from this same object.
loader = PyMuPDF4LLMLoader("docs/cs229_lectures/MachineLearning-Lecture01.pdf")

pages = loader.load()

# These three prints would show the page count, the start of page 0, and that page's metadata.
# print(len(pages))

page = pages[0]

# print(page.page_content[0:500])

# print(page.metadata)

# YouTube. The url and the folder are live. mkdir creates docs/youtube/
# when it is missing. The download and the transcription are inside the
# string below, so they do not run.
url = "https://www.youtube.com/watch?v=ZA-lDFQOnbI"

save_dir = "docs/youtube/"

Path(save_dir).mkdir(parents=True, exist_ok=True)

# Turned off. yt_dlp would save the audio as .m4a. Whisper (whisper-1) would
# transcribe each file, and each transcript would become a Document whose
# metadata source is the audio path. The print would be the start of the first transcript.
'''
yt_dlp.YoutubeDL({
    "format": "bestaudio[ext=m4a]/bestaudio",
    "outtmpl": f"{save_dir}/%(id)s.%(ext)s",
    "noplaylist": True,
    "nooverwrites": True,
    "quiet": True,
}).download([url])

docs = []
for audio_path in Path(save_dir).glob("*.m4a"):
    with audio_path.open("rb") as audio_file:
        transcript = client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file,
        )
    docs.append(
        Document(page_content=transcript.text, metadata={"source": str(audio_path)})
    )

print(docs[0].page_content[0:500])
'''

# A web page, by hand. requests.get returns the HTML. BeautifulSoup get_text()
# drops the tags, and that string becomes page_content. metadata source is
# this url, which replaces the YouTube url above. The print is the first 500 characters.
# URLs
url = "https://github.com/basecamp/handbook/blob/master/titles-for-programmers.md"

response = requests.get(url)

docs = [
    Document(
        page_content=BeautifulSoup(response.text, "html.parser").get_text(),
        metadata={"source": url},
    )
]

print(docs[0].page_content[:500])

# Turned off. This would read every Markdown file under docs/Notion_DB into a
# Document, with the file path in metadata, then show the start of the first
# file and that metadata. The next lesson loads this folder for real.
'''
# Notion

docs = [
    Document(
        page_content=path.read_text(encoding="utf-8"),
        metadata={"source": str(path)},
    )
    for path in Path("docs/Notion_DB").glob("**/*.md")
]

print(docs[0].page_content[0:200])

print(docs[0].metadata)
'''
