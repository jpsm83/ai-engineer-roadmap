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

#  PDFs

loader = PyMuPDF4LLMLoader("docs/cs229_lectures/MachineLearning-Lecture01.pdf")

pages = loader.load()

# print(len(pages))

page = pages[0]

# print(page.page_content[0:500])

# print(page.metadata)

# YouTube

url = "https://www.youtube.com/watch?v=ZA-lDFQOnbI"

save_dir = "docs/youtube/"

Path(save_dir).mkdir(parents=True, exist_ok=True)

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