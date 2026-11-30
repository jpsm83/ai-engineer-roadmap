import os
import openai
import sys
import panel as pn  # GUI
import datetime
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_classic.chains import RetrievalQA
from langchain_classic.base_memory import BaseMemory
from langchain_classic.memory.utils import get_prompt_input_key
from langchain_classic.chains import ConversationalRetrievalChain
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, get_buffer_string
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import CharacterTextSplitter, RecursiveCharacterTextSplitter
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_classic.chains import RetrievalQA, ConversationalRetrievalChain
from langchain_openai import ChatOpenAI
from pydantic import Field
from langchain_pymupdf4llm import PyMuPDF4LLMLoader
import panel as pn
import param
from rich import print

from dotenv import load_dotenv, find_dotenv
_ = load_dotenv(find_dotenv()) # read local .env file

sys.path.append('../..')

# Panel loads the widgets this file builds at the bottom.
pn.extension()

openai.api_key  = os.environ['OPENAI_API_KEY']

# Same date switch as the question-answering lesson. ChatOpenAI below reads llm_model.
current_date = datetime.datetime.now().date()

if current_date < datetime.date(2028, 1, 1):
    llm_model = "gpt-5-nano"
else:
    llm_model = "gpt-6-luna"

# The lecture index from the embeddings lesson, searched once so docs is the
# top 3 chunks. The chains below retrieve again on their own.
persist_directory = 'docs/chroma/'

embedding = OpenAIEmbeddings()

vectordb = Chroma(persist_directory=persist_directory, embedding_function=embedding)

question = "What are major topics for this class?"

docs = vectordb.similarity_search(question,k=3)

# print(len(docs))

llm = ChatOpenAI(model_name=llm_model)

# print(llm.invoke("Hello world!").content)

# Build prompt
# The answer prompt from the previous lesson. input_variables names the two
# slots, and they match {context} and {question} in the string. {context} is
# the retrieved chunks. {question} is the user question.
template = """Use the following pieces of context to answer the question at the end. If you don't know the answer, just say that you don't know, don't try to make up an answer. Use three sentences maximum. Keep the answer as concise as possible. Always say "thanks for asking!" at the end of the answer. 
{context}
Question: {question}
Helpful Answer:"""

QA_CHAIN_PROMPT = PromptTemplate(input_variables=["context", "question"],template=template,)

# Run chain
# One-shot RetrievalQA, as in the previous lesson. chain_type_kwargs passes
# the prompt in. return_source_documents=True would put the chunks on the result.
# There is no memory, so a follow-up would be searched as written. The invoke is off.
question = "Is probability a class topic?"

qa_chain = RetrievalQA.from_chain_type(llm, retriever=vectordb.as_retriever(), return_source_documents=True, chain_type_kwargs={"prompt": QA_CHAIN_PROMPT})

# result = qa_chain.invoke({"query": question})

# print(result["result"])

# ================================================================
# ===================================================== Memory
# ================================================================

# Local stand-in for the deprecated ConversationBufferMemory.
# The chain loads these messages into chat_history before each call
# and appends the new question and answer afterward.
# return_messages=True gives a list of messages, which this chain expects.
# Messages are kept in a list, so this does not use the deprecated history classes.
class ConversationBufferMemory(BaseMemory):
    return_messages: bool = False
    memory_key: str = "history"
    human_prefix: str = "Human"
    ai_prefix: str = "AI"
    messages: list[BaseMessage] = Field(default_factory=list)

    @property
    def memory_variables(self) -> list[str]:
        # The slot name the chain looks up. The instance below sets it to chat_history.
        return [self.memory_key]

    @property
    def buffer(self) -> str | list[BaseMessage]:
        # return_messages picks the shape. The conversational chain wants the list.
        # Otherwise the messages are flattened to one string with the two prefixes.
        if self.return_messages:
            return self.messages
        return get_buffer_string(
            self.messages,
            human_prefix=self.human_prefix,
            ai_prefix=self.ai_prefix,
        )

    def load_memory_variables(self, inputs: dict) -> dict:
        # The chain reads this dict by memory_key before it builds the prompt.
        return {self.memory_key: self.buffer}

    def save_context(self, inputs: dict, outputs: dict) -> None:
        # memory_variables tells get_prompt_input_key which input is history,
        # so the remaining input is the new question. One output key is the answer.
        # Those two strings are appended as one HumanMessage and one AIMessage.
        input_key = get_prompt_input_key(inputs, self.memory_variables)
        if len(outputs) == 1:
            output_key = next(iter(outputs.keys()))
        elif "output" in outputs:
            output_key = "output"
        else:
            raise ValueError(
                f"Got multiple output keys: {list(outputs.keys())}, cannot "
                "determine which to store in memory."
            )
        self.messages.append(HumanMessage(content=inputs[input_key]))
        self.messages.append(AIMessage(content=outputs[output_key]))

    def clear(self) -> None:
        self.messages = []

# memory_key must be chat_history, the slot ConversationalRetrievalChain reads.
# return_messages=True matches the list shape that chain expects.
memory = ConversationBufferMemory(
    memory_key="chat_history",
    return_messages=True
)

# ================================================================
# ===================================================== ConversationalRetrievalChain
# ================================================================

# The chain rewrites the new question plus memory into a standalone question,
# retrieves with that, then answers. The vector store itself has no memory.
# invoke takes {"question": question}. The answer string is result["answer"].
# The first question stands alone. The second only makes sense after it;
# memory is what lets the rewrite see the first turn. Both invokes are off.
retriever=vectordb.as_retriever()

qa = ConversationalRetrievalChain.from_llm(
    llm,
    retriever=retriever,
    memory=memory
)

question = "Is probability a class topic?"

# result = qa.invoke({"question": question})

# print(result['answer'])

question = "why are those prerequesites needed?"

# result = qa.invoke({"question": question})

# print(result['answer'])

# ================================================================
# ===================================================== Create a chatbot that works on your documents
# ================================================================

# Builds a fresh chain for one PDF. file is the path. chain_type is stuff,
# map_reduce, or refine. k is how many chunks the retriever returns.
# InMemoryVectorStore holds this file only. It is not the Chroma index above.
# The chain takes no memory argument. The UI passes chat_history on each call.
def load_db(file, chain_type, k):
    # One Document per page.
    loader = PyMuPDF4LLMLoader(file)
    documents = loader.load()
    # About 1000 characters, 150 of overlap. Chunks keep the page metadata.
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    docs = text_splitter.split_documents(documents)
    # Same embedding family as the Chroma index, used only for this file.
    embeddings = OpenAIEmbeddings()
    # Embeds docs and keeps the vectors in this process, not in docs/chroma.
    db = InMemoryVectorStore.from_documents(docs, embeddings)
    # Similarity search. search_kwargs["k"] is how many chunks come back.
    retriever = db.as_retriever(search_type="similarity", search_kwargs={"k": k})
    # Memory stays outside this chain. return_source_documents and
    # return_generated_question add the chunks and the standalone question
    # to the invoke result. temperature=0 keeps the answer on the retrieved text.
    qa = ConversationalRetrievalChain.from_llm(
        llm=ChatOpenAI(model_name=llm_model, temperature=0), 
        chain_type=chain_type, 
        retriever=retriever, 
        return_source_documents=True,
        return_generated_question=True,
    )
    return qa 

# Holds the chatbot state Panel displays.
# chat_history is the list of (question, answer) pairs the chain reads.
# answer is the latest reply. db_query is the standalone question sent to the
# store. db_response is the chunks that came back.
# The param names are what the @param.depends watchers below subscribe to.
class cbfs(param.Parameterized):
    chat_history = param.List([])
    answer = param.String("")
    db_query  = param.String("")
    db_response = param.List([])
    
    def __init__(self,  **params):
        super(cbfs, self).__init__( **params)
        # panels is the list of chat rows. loaded_file stays lecture 01 until
        # an upload replaces it. qa is the chain for that file: stuff, 4 chunks.
        self.panels = []
        self.loaded_file = "docs/cs229_lectures/MachineLearning-Lecture01.pdf"
        self.qa = load_db(self.loaded_file,"stuff", 4)
    
    def call_load_db(self, count):
        # count is the Load button's click count. Zero, or no file chosen,
        # leaves the lecture in place. Otherwise the upload is saved as temp.pdf,
        # qa is rebuilt for that file, and history is cleared so the new file
        # does not inherit the previous turns.
        if count == 0 or file_input.value is None:  # init or no file specified :
            return pn.pane.Markdown(f"Loaded File: {self.loaded_file}")
        else:
            file_input.save("temp.pdf")  # local copy
            self.loaded_file = file_input.filename
            button_load.button_style="outline"
            self.qa = load_db("temp.pdf", "stuff", 4)
            button_load.button_style="solid"
        self.clr_history()
        return pn.pane.Markdown(f"Loaded File: {self.loaded_file}")

    def convchain(self, query):
        # An empty input redraws a blank user row. Otherwise invoke with the
        # question and the history list. generated_question and source_documents
        # are on the result because load_db set those two return flags.
        # chat_history grows by one (query, answer) pair. The widget box is the
        # conversation tab. Clearing inp.value removes the submitted text.
        if not query:
            return pn.WidgetBox(pn.Row('User:', pn.pane.Markdown("", width=600)), scroll=True)
        result = self.qa.invoke({"question": query, "chat_history": self.chat_history})
        self.chat_history.extend([(query, result["answer"])])
        self.db_query = result["generated_question"]
        self.db_response = result["source_documents"]
        self.answer = result['answer'] 
        self.panels.extend([
            pn.Row('User:', pn.pane.Markdown(query, width=600)),
            pn.Row('ChatBot:', pn.pane.Markdown(self.answer, width=600, styles={'background-color': '#F6F6F6'}))
        ])
        inp.value = ''  #clears loading indicator when cleared
        return pn.WidgetBox(*self.panels,scroll=True)

    @param.depends('db_query ', )
    def get_lquest(self):
        # Redraws when the watched parameter changes. The string is the
        # parameter name, written here with a trailing space.
        # Shows the standalone question, or a placeholder before the first lookup.
        if not self.db_query :
            return pn.Column(
                pn.Row(pn.pane.Markdown(f"Last question to DB:", styles={'background-color': '#F6F6F6'})),
                pn.Row(pn.pane.Str("no DB accesses so far"))
            )
        return pn.Column(
            pn.Row(pn.pane.Markdown(f"DB query:", styles={'background-color': '#F6F6F6'})),
            pn.pane.Str(self.db_query )
        )

    @param.depends('db_response', )
    def get_sources(self):
        # Redraws when new chunks arrive. One row per Document.
        # An empty list returns nothing, so the pane stays blank.
        if not self.db_response:
            return 
        rlist=[pn.Row(pn.pane.Markdown(f"Result of DB lookup:", styles={'background-color': '#F6F6F6'}))]
        for doc in self.db_response:
            rlist.append(pn.Row(pn.pane.Str(doc)))
        return pn.WidgetBox(*rlist, width=600, scroll=True)

    @param.depends('convchain', 'clr_history') 
    def get_chats(self):
        # Redraws after a turn or a clear. Each row is one (question, answer)
        # pair from chat_history, the list convchain appends to.
        if not self.chat_history:
            return pn.WidgetBox(pn.Row(pn.pane.Str("No History Yet")), width=600, scroll=True)
        rlist=[pn.Row(pn.pane.Markdown(f"Current Chat History variable", styles={'background-color': '#F6F6F6'}))]
        for exchange in self.chat_history:
            rlist.append(pn.Row(pn.pane.Str(exchange)))
        return pn.WidgetBox(*rlist, width=600, scroll=True)

    def clr_history(self,count=0):
        # Drops the pairs. count is the click count Panel passes in.
        # The next question is searched with an empty history.
        self.chat_history = []
        return 

# ================================================================
# ===================================================== Create a chatbot
# ================================================================

# One chatbot. The file input accepts a PDF. Load DB is bound to call_load_db
# with the button's click count. Clear History calls clr_history.
# conversation reruns convchain whenever the text input changes.
cb = cbfs()

file_input = pn.widgets.FileInput(accept='.pdf')

button_load = pn.widgets.Button(name="Load DB", button_type='primary')

button_clearhistory = pn.widgets.Button(name="Clear History", button_type='warning')

button_clearhistory.on_click(cb.clr_history)

inp = pn.widgets.TextInput( placeholder='Enter text here…')

bound_button_load = pn.bind(cb.call_load_db, button_load.param.clicks)

conversation = pn.bind(cb.convchain, inp) 

jpg_pane = pn.pane.Image( './img/convchain.jpg')

# Four tabs. Conversation is the input plus the chat pane. Database shows the
# standalone question and the chunks. Chat History shows the pair list.
# Configure is the file picker, the clear button, and a diagram of the chain.
tab1 = pn.Column(
    pn.Row(inp),
    pn.layout.Divider(),
    pn.panel(conversation,  loading_indicator=True, height=300),
    pn.layout.Divider(),
)

tab2= pn.Column(
    pn.panel(cb.get_lquest),
    pn.layout.Divider(),
    pn.panel(cb.get_sources ),
)

tab3= pn.Column(
    pn.panel(cb.get_chats),
    pn.layout.Divider(),
)

tab4=pn.Column(
    pn.Row( file_input, button_load, bound_button_load),
    pn.Row( button_clearhistory, pn.pane.Markdown("Clears chat history. Can use to start a new topic" )),
    pn.layout.Divider(),
    pn.Row(jpg_pane.clone(width=400))
)

dashboard = pn.Column(
    pn.Row(pn.pane.Markdown('# ChatWithYourData_Bot')),
    pn.Tabs(('Conversation', tab1), ('Database', tab2), ('Chat History', tab3),('Configure', tab4))
)

# Running this file as a script does not display the last expression.
# show() starts a local server and opens the app in a browser.
dashboard.show()
