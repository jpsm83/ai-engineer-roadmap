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
# Four loaders, and lecture 01 is listed twice on purpose.
# Those duplicate pages become duplicate chunks. Similarity search later
# ranks the copies side by side, which is the diversity failure at the bottom.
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
# The recursive splitter from the previous lesson, now at the size used for
# the index: about 1500 characters, 150 of overlap. splits is the chunk list
# that gets embedded next. The print would be how many chunks that is.
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size = 1500,
    chunk_overlap = 150
)

splits = text_splitter.split_documents(docs)

# print(len(splits))

# Embeddings
# OpenAIEmbeddings turns one string into a vector of numbers. Similar meanings
# land near each other. embed_query embeds a single sentence. The dot product
# of two vectors is the similarity: dogs and canines should score higher than
# either one against the weather sentence. The prints would show those three scores.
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
# Chroma stores each chunk, the vector from this same embedding, and the metadata.
# rmtree deletes a previous docs/chroma so this run does not mix with an old index.
# from_documents writes the new index into persist_directory. Later lessons
# open that folder instead of rebuilding it. The print would be the vector count.
persist_directory = 'docs/chroma/'

shutil.rmtree('./docs/chroma', ignore_errors=True)  # remove old database files if any

vectordb = Chroma.from_documents(
    documents=splits,
    embedding=embedding,
    persist_directory=persist_directory
)

# print(vectordb._collection.count())

# Similarity Search
# similarity_search embeds the question with the same model and returns the
# k nearest Documents. k=3 is the top three chunks. The prints would be that
# count and the text of the first hit.
question = "is there an email i can ask for help"

docs = vectordb.similarity_search(question,k=3)

# print(len(docs))

# print(docs[0].page_content)

# Failure modes
# No diversity term. "matlab" retrieves near-duplicate chunks because lecture 01
# was indexed twice. The two prints would show those copies one after another.
question = "what did they say about matlab?"

docs = vectordb.similarity_search(question,k=5)

# print(docs[0])

# print(docs[1])

# No metadata term. The question names the third lecture, but one embedding of
# the whole question tracks "regression" in every lecture. The loop prints each
# hit's metadata (source and page). The last print is the fifth chunk's text,
# which need not be lecture 03. The next lesson filters on that metadata.
question = "what did they say about regression in the third lecture?"

docs = vectordb.similarity_search(question,k=5)

for doc in docs:
    print(doc.metadata)

print(docs[4].page_content)
