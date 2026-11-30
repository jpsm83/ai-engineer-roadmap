import os
import openai
import sys
import datetime
import warnings
from langchain_classic.chains import RetrievalQA
from langchain_openai import ChatOpenAI
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain_core.prompts import PromptTemplate
from rich import print

# map_reduce sums gpt-5-nano token usage; null detail fields warn and do not affect the answer.
warnings.filterwarnings("ignore", message="Unexpected type for token usage:")

sys.path.append('../..')

from dotenv import load_dotenv, find_dotenv
_ = load_dotenv(find_dotenv()) # read local .env file

openai.api_key  = os.environ['OPENAI_API_KEY']

# Before 2028 the chat model is gpt-5-nano; on or after that date it is gpt-6-luna.
# RetrievalQA below reads llm_model. The print would show which name was picked.
current_date = datetime.datetime.now().date()

if current_date < datetime.date(2028, 1, 1):
    llm_model = "gpt-5-nano"
else:
    llm_model = "gpt-6-luna"

# print(llm_model)

# The Chroma index from the embeddings lesson. embedding_function has to be
# the model that wrote those vectors. The print would be the chunk count.
persist_directory = 'docs/chroma/'

embedding = OpenAIEmbeddings()

vectordb = Chroma(persist_directory=persist_directory, embedding_function=embedding)

# print(vectordb._collection.count())

# A direct similarity search, before any chain. docs is the three nearest
# chunks for this question. The chain below retrieves on its own; this is the preview.
question = "What are major topics for this class?"

docs = vectordb.similarity_search(question,k=3)

# print(len(docs))

llm = ChatOpenAI(model_name=llm_model)

# =========================================================
# ============================================= RetrievalQA chain
# =========================================================

# RetrievalQA retrieves chunks, then asks the model to answer from them.
# chain_type is omitted, so this is the default "stuff" chain: every chunk
# goes into one prompt. invoke takes {"query": question} and returns a dict
# whose "result" is the answer text. Both calls are off.
qa_chain = RetrievalQA.from_chain_type(
    llm,
    retriever=vectordb.as_retriever()
)

# result = qa_chain.invoke({"query": question})

# print(result["result"])

# =========================================================
# ============================================= Prompt
# =========================================================

# Build prompt
# The prompt the model sees. {context} is filled with the retrieved chunks.
# {question} is filled with the user question. Those two names are the slots
# PromptTemplate reads out of this string. The line break in "context" is in the lesson text.
template = """Use the following pieces of contex
t to answer the question at the end. If you don't know the answer, just say that you don't know, don't try to make up an answer. Use three sentences maximum. Keep the answer as concise as possible. Always say "thanks for asking!" at the end of the answer. 
{context}
Question: {question}
Helpful Answer:"""

QA_CHAIN_PROMPT = PromptTemplate.from_template(template)

# Run chain
# This replaces qa_chain. return_source_documents=True adds the chunks under
# "source_documents". chain_type_kwargs passes the prompt above into the stuff
# chain, in place of the stock prompt. The question replaces the preview question.
qa_chain = RetrievalQA.from_chain_type(
    llm,
    retriever=vectordb.as_retriever(),
    return_source_documents=True,
    chain_type_kwargs={"prompt": QA_CHAIN_PROMPT}
)

question = "Is probability a class topic?"

result = qa_chain.invoke({"query": question})

# print(result) is the whole dict. result["result"] is the answer.
# result["source_documents"][0] is the first chunk that was stuffed into the prompt.
# print(result)

# print(result["result"])

# print(result["source_documents"][0])

# =========================================================
# ============================================= RetrievalQA chain types
# =========================================================

# map_reduce answers from each chunk, then asks the model to merge those answers.
# It replaces the single stuffed prompt, so a long retrieval can still run.
# The invoke is off. The next block reuses this variable name for a different chain.
qa_chain_mr = RetrievalQA.from_chain_type(
    llm,
    retriever=vectordb.as_retriever(),
    chain_type="map_reduce"
)

# result = qa_chain_mr.invoke({"query": question})

# print(result["result"])

# refine writes an answer from the first chunk, then updates that answer with
# each next chunk. This assignment replaces the map_reduce chain above.
qa_chain_mr = RetrievalQA.from_chain_type(
    llm,
    retriever=vectordb.as_retriever(),
    chain_type="refine"
)

# result = qa_chain_mr.invoke({"query": question})

# print(result["result"])

# =========================================================
# ============================================= RetrievalQA limitations
# =========================================================

# Back to the default stuff chain: no custom prompt, and no memory.
# The first question can be answered from the chunks. The second says "those
# prerequisites" and never restates the topic, so the retriever searches that
# sentence as written. The prints are the two answer strings.
qa_chain = RetrievalQA.from_chain_type(
    llm,
    retriever=vectordb.as_retriever()
)

question = "Is probability a class topic?"

result = qa_chain.invoke({"query": question})

print(result["result"])

question = "why are those prerequesites needed?"

result = qa_chain.invoke({"query": question})

print(result["result"])
