import os
import shutil
import openai
import sys
sys.path.append('../..')
import numpy as np
from langchain_pymupdf4llm import PyMuPDF4LLMLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma

from dotenv import load_dotenv, find_dotenv
_ = load_dotenv(find_dotenv()) # read local .env file

openai.api_key  = os.environ['OPENAI_API_KEY']

# Load PDF
loaders = [
    # Duplicate documents on purpose - messy data
    PyMuPDF4LLMLoader("docs/cs229_lectures/MachineLearning-Lecture01.pdf"),
    PyMuPDF4LLMLoader("docs/cs229_lectures/MachineLearning-Lecture01.pdf"),
    PyMuPDF4LLMLoader("docs/cs229_lectures/MachineLearning-Lecture02.pdf"),
    PyMuPDF4LLMLoader("docs/cs229_lectures/MachineLearning-Lecture03.pdf")
]

docs = []

for loader in loaders:
    docs.extend(loader.load())

# Split

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size = 1500,
    chunk_overlap = 150
)

splits = text_splitter.split_documents(docs)

# print(len(splits))

# Embeddings

embedding = OpenAIEmbeddings()

sentence1 = "i like dogs"

sentence2 = "i like canines"

sentence3 = "the weather is ugly outside"

embedding1 = embedding.embed_query(sentence1)

embedding2 = embedding.embed_query(sentence2)

embedding3 = embedding.embed_query(sentence3)

# print(np.dot(embedding1, embedding2))

# print(np.dot(embedding1, embedding3))

# print(np.dot(embedding2, embedding3))

# Vectorstores

persist_directory = 'docs/chroma/'

shutil.rmtree('./docs/chroma', ignore_errors=True)  # remove old database files if any

vectordb = Chroma.from_documents(
    documents=splits,
    embedding=embedding,
    persist_directory=persist_directory
)

# print(vectordb._collection.count())

# Similarity Search

question = "is there an email i can ask for help"

docs = vectordb.similarity_search(question,k=3)

# print(len(docs))

# print(docs[0].page_content)

# Failure modes

question = "what did they say about matlab?"

docs = vectordb.similarity_search(question,k=5)

# print(docs[0])

# print(docs[1])

question = "what did they say about regression in the third lecture?"

docs = vectordb.similarity_search(question,k=5)

for doc in docs:
    print(doc.metadata)

print(docs[4].page_content)
