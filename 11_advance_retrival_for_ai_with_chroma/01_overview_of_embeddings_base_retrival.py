from pathlib import Path

from helper_utils import word_wrap

from pypdf import PdfReader

# Locate the PDF next to this script so the lesson runs from any directory.
BASE_DIR = Path(__file__).resolve().parent

# PdfReader opens the annual report; each page exposes extract_text().
# Strip each page's text and drop pages that come back empty.
reader = PdfReader(BASE_DIR / "microsoft_annual_report_2022.pdf")
pdf_texts = [p.extract_text().strip() for p in reader.pages]

# Filter the empty strings
pdf_texts = [text for text in pdf_texts if text]

# Inspect one extracted page to confirm the PDF text came through.
print(word_wrap(pdf_texts[0]))

# Locally, newer LangChain releases ship the text splitters in the standalone
# `langchain-text-splitters` package. Fall back to it when the tutorial import
# path is not available.
try:
    from langchain.text_splitter import RecursiveCharacterTextSplitter, SentenceTransformersTokenTextSplitter
except ModuleNotFoundError:
    from langchain_text_splitters import RecursiveCharacterTextSplitter, SentenceTransformersTokenTextSplitter

# First split into roughly 1000-character chunks on paragraph, line, sentence,
# or word boundaries (in that order). chunk_overlap=0 means chunks share no text.
character_splitter = RecursiveCharacterTextSplitter(
    separators=["\n\n", "\n", ". ", " ", ""],
    chunk_size=1000,
    chunk_overlap=0
)
# split_text takes the joined pages and returns a list of chunk strings.
character_split_texts = character_splitter.split_text('\n\n'.join(pdf_texts))

print(word_wrap(character_split_texts[10]))
print(f"\nTotal chunks: {len(character_split_texts)}")

# The embedding model has a token limit, so split each character chunk again
# into pieces of at most 256 tokens with no overlap. These are the units that
# will be embedded and stored in Chroma.
token_splitter = SentenceTransformersTokenTextSplitter(chunk_overlap=0, tokens_per_chunk=256)

# split_text returns a list per input chunk; flatten those lists into one list.
token_split_texts = []
for text in character_split_texts:
    token_split_texts += token_splitter.split_text(text)

print(word_wrap(token_split_texts[10]))
print(f"\nTotal chunks: {len(token_split_texts)}")

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

# SentenceTransformerEmbeddingFunction wraps the default sentence-transformers
# model (all-MiniLM-L6-v2) to turn text into embedding vectors.
# Passing a list of texts returns a list with one vector per text.
embedding_function = SentenceTransformerEmbeddingFunction()
print(embedding_function([token_split_texts[10]]))

# chromadb.Client() is an in-memory store; nothing survives after the script ends.
# create_collection registers the name and the embedding function Chroma will
# use whenever documents or queries are added.
chroma_client = chromadb.Client()
chroma_collection = chroma_client.create_collection("microsoft_annual_report_2022", embedding_function=embedding_function)

# Each stored document needs a unique string id; these match the chunk positions.
ids = [str(i) for i in range(len(token_split_texts))]

# add() embeds each document with the collection's embedding function and stores
# the documents, vectors, and ids. count() reports how many chunks were stored.
chroma_collection.add(ids=ids, documents=token_split_texts)
print(chroma_collection.count())

# Embed the question with the same function and return the 5 nearest chunks.
# query() returns a results dict; 'documents' is a list per query, so [0] gets
# the top-5 chunk strings for this one query.
query = "What was the total revenue?"

results = chroma_collection.query(query_texts=[query], n_results=5)
retrieved_documents = results['documents'][0]

# Print the retrieved chunks that will be handed to the LLM as context.
for document in retrieved_documents:
    print(word_wrap(document))
    print('\n')

import os
import openai
from openai import OpenAI

# load_dotenv(find_dotenv()) walks up from the working directory to find .env
# and loads OPENAI_API_KEY into os.environ.
from dotenv import load_dotenv, find_dotenv
_ = load_dotenv(find_dotenv()) # read local .env file
openai.api_key = os.environ['OPENAI_API_KEY']

# OpenAI() creates the API client, reading the key from the environment set above.
openai_client = OpenAI()

# rag builds a prompt from the retrieved chunks and asks the model to answer
# using only that context. It returns the assistant's answer as a string.
def rag(query, retrieved_documents, model="gpt-4o-mini"):
    # Join every retrieved chunk into one context block separated by blank lines.
    information = "\n\n".join(retrieved_documents)

    # The system message sets the grounding rule; the user message carries the
    # question and the context the model is allowed to use.
    messages = [
        {
            "role": "system",
            "content": "You are a helpful expert financial research assistant. Your users are asking questions about information contained in an annual report."
            "You will be shown the user's question, and the relevant information from the annual report. Answer the user's question using only this information."
        },
        {"role": "user", "content": f"Question: {query}. \n Information: {information}"}
    ]

    # chat.completions.create sends the messages and returns a response object;
    # choices[0].message.content is the text of the first answer.
    response = openai_client.chat.completions.create(
        model=model,
        messages=messages,
    )
    content = response.choices[0].message.content
    return content

# Feed the RAG function the question and the chunks retrieved above.
output = rag(query=query, retrieved_documents=retrieved_documents)

print(word_wrap(output))
