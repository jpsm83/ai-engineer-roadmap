# Ungraded Lab - Tracing a RAG system
# Study copy of the DeepLearning.AI lesson
# "Tracing a RAG system"
# https://learn.deeplearning.ai/courses/retrieval-augmented-generation/lesson/tthfip/tracing-a-rag-system
#
# The tutorial functions are unchanged. Imports use the helpers in this
# folder (the utils package, flask_app.py, weaviate_server.py). See README.md.

# ---------------------------------------------------------------------------
# 1.1 Importing necessary libraries
# ---------------------------------------------------------------------------

# utils supplies the local helpers; the OpenTelemetry SDK records spans and
# exports them. Resource names the service, TracerProvider owns the pipeline,
# and the console exporter plus SimpleSpanProcessor print each finished span.
import utils
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.trace import Status, StatusCode
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

# ---------------------------------------------------------------------------
# 2.1 Spans
# ---------------------------------------------------------------------------

# Define a resource with attributes that describe your application
# Here, we're setting the service name to identify what is being traced
resource = Resource(attributes={
    "service.name": "Test Service"
})

# Set up the tracer provider that will manage and provide tracers
# 'TracerProvider' is initialized with the resource we just defined
trace.set_tracer_provider(TracerProvider(resource=resource))

# Create a console exporter to output spans to the console for demonstration purposes
# In a real-world scenario, you might use an OTLP exporter to send spans to a tracing system
console_exporter = ConsoleSpanExporter()

# Set up a span processor to handle the spans
# SimpleSpanProcessor sends each span to the exporter as soon as it is finished
span_processor = SimpleSpanProcessor(console_exporter)

# Add the span processor to the tracer provider to start processing spans immediately
trace.get_tracer_provider().add_span_processor(span_processor)

# Obtain a tracer for the current module to create and manage spans
tracer = trace.get_tracer(__name__)

tracer.__doc__, tracer.__dir__()

# ---------------------------------------------------------------------------
# 2.1.1 A Toy Retrieve Function
# ---------------------------------------------------------------------------

# The first retrieve trace uses the plain OpenTelemetry API. Each span records
# one operation; child spans created while another span is active nest under
# it automatically. The input query and per-document attributes make the work
# visible in the trace, and errors mark the span with ERROR status before
# re-raising so the caller still sees the exception.
def retrieve(query, fail=False):
    # Start a span to trace the retrieval process
    with tracer.start_as_current_span("retrieving_documents") as span:
        # Log the event of starting retrieval
        span.add_event("Starting retrieve")
        # Record the input query as an attribute for visibility
        span.set_attribute("input.query", query)
        try:
            # Simulate a retrieval failure if 'fail' is True
            if fail:
                raise ValueError(f"Retrieve failed for query: {query}")

            # Simulated list of retrieved documents
            retrieved_docs = ['retrieved doc1', 'retrieved doc2', 'retrieved doc3']
            # Record details about each retrieved document
            for i, doc in enumerate(retrieved_docs):
                span.set_attribute(f"retrieval.documents.{i}.document.id", i)
                span.set_attribute(f"retrieval.documents.{i}.document.content", doc)
                span.set_attribute(f"retrieval.documents.{i}.document.metadata", f"Metadata for document {i}")
        except Exception as e:
            # If an exception occurs, log and set the span status to indicate an error
            span.set_status(Status(StatusCode.ERROR, str(e)))
            span.set_attribute("error.type", type(e).__name__)
            span.set_attribute("error.message", str(e))
            # Reraise the exception for handling by the caller
            raise

        # Mark the span as successful if no error was raised
        span.set_status(Status(StatusCode.OK))
        return retrieved_docs

# The tracer is configured to show the span in the output
retrieve("Test")

# The rest of the toy RAG pipeline follows the same manual span pattern:
# format_documents takes retrieved strings and returns one prompt-ready text
# block, augment_prompt inserts query plus formatted docs into a prompt, and
# generate returns the simulated answer. rag_pipeline calls all four steps
# inside a parent span, so its child spans show up nested under it.
# ---------------------------------------------------------------------------
# 2.2 Traces
# ---------------------------------------------------------------------------

def format_documents(retrieved_docs):
    # Start a span to trace the formatting of documents
    with tracer.start_as_current_span("call_format_documents") as span:
        # Log the event for initiating document formatting
        span.add_event("Calling format_documents")
        # Record the number of documents being formatted
        span.set_attribute("input.documents_count", len(retrieved_docs))

        t = ''
        for i, doc in enumerate(retrieved_docs):
            t += f'Retrieved doc: {doc}\n'
            # Log an event for each processed document
            span.add_event(
                f"processed document {i}", 
                {"document.content": doc}
            )

        # Mark the span as successful after formatting documents
        span.set_status(Status(StatusCode.OK))
        return t


def augment_prompt(query, formatted_documents):
    # Start a span to trace the prompt augmentation process
    with tracer.start_as_current_span("augment_prompt") as span:
        
        # Log the event for the beginning of prompt augmentation
        span.add_event("Starting prompt augmentation")
        
        # Record input details such as the query and document length
        span.set_attribute("input.query", query)
        span.set_attribute("input.formatted_documents_length", len(formatted_documents))

        # Create a prompt that combines the query and formatted documents
        PROMPT = f"Answer the query: {query}.\nRelevant documents:\n{formatted_documents}"

        # Mark the span as successful
        span.set_status(Status(StatusCode.OK))
        return PROMPT

def generate(prompt):
    # Start a span to trace the text generation based on the prompt
    with tracer.start_as_current_span("generate") as span:
        # Log the event for starting text generation
        span.add_event("Starting text generation")
        # Record the prompt being used for generation
        span.set_attribute("input.prompt", prompt)

        # Simulate the text generation process
        generated_text = f"Generated text for prompt {prompt}"

        # Mark the span as successful after text generation
        span.set_status(Status(StatusCode.OK))
        return generated_text


def rag_pipeline(query, fail = False):
    # Start a span to trace the entire RAG pipeline process
    with tracer.start_as_current_span("rag_pipeline") as span:
        try:
            # Step 1: Retrieve documents based on the query
            retrieved_docs = retrieve(query, fail = fail)
            # Step 2: Format the retrieved documents
            formatted_docs = format_documents(retrieved_docs)
            # Step 3: Augment the query with relevant documents to form a prompt
            prompt = augment_prompt(query, formatted_docs)
            # Step 4: Generate a response from the augmented prompt
            generated_response = generate(prompt)

            # Mark the span as successful when all steps are completed
            span.set_status(Status(StatusCode.OK))
            return generated_response
        except Exception as e:
            # If any step raises an exception, set the span status to error
            span.set_status(Status(StatusCode.ERROR, str(e)))
            # Reraise the exception for external handling
            raise

# Run one successful trace to print its nested spans to the console.
# Trace example 1
response = rag_pipeline(query="This is a test query", fail = False)

# Trace example 2: the second path exercises the error status on the span.
# The notebook cell raises ValueError on purpose so the error span is visible.
# Caught here so the rest of the script can run.
try:
    response = rag_pipeline("This is a test query", fail = True)
except ValueError:
    pass

# The notebook calls utils.restart_kernel() here. A Jupyter kernel cannot
# replace the current TracerProvider, so the lab restarts and re-imports.
# This script keeps going and builds the next tracer from register().

# Phoenix is a local trace UI. make_url prints where to open it, and
# px.launch_app starts the server that receives and stores spans.
# ---------------------------------------------------------------------------
# 3 - Telemetry Using Phoenix
# ---------------------------------------------------------------------------

import phoenix as px

# ---------------------------------------------------------------------------
# 3.1 Launching Phoenix App
# ---------------------------------------------------------------------------

utils.make_url()
px.launch_app()

# ---------------------------------------------------------------------------
# 3.2 Preparing the telemetry
# ---------------------------------------------------------------------------

# phoenix.otel.register builds an OpenTelemetry TracerProvider already pointed
# at the local Phoenix collector endpoint. Its get_tracer() gives the manual
# tracer used by the functions below.
from phoenix.otel import register
from opentelemetry.trace import Status, StatusCode

phoenix_project_name = "example-rag-pipeline"

# With phoenix, we just need to register to get the tracer provider with the appropriate endpoint.
endpoint="http://127.0.0.1:6006/v1/traces"
tracer_provider_phoenix = register(
    project_name=phoenix_project_name, 
    endpoint = endpoint
)

# Retrieve a tracer for manual instrumentation
tracer = tracer_provider_phoenix.get_tracer(__name__)

# ---------------------------------------------------------------------------
# 3.3.1 Retrieve
# ---------------------------------------------------------------------------

# Rewrite of retrieve for Phoenix. It emits the same span, but with the
# OpenInference span kind "retriever" so Phoenix can render it as a retrieval
# step, and uses span.set_input for the query. The retrieval.documents.*
# attributes are what Phoenix reads as the retrieved document list; the
# function returns the same simulated list of document strings.
def retrieve(query, fail=False):
    # Start a span to trace the retrieval process. Now we can pass a span kind: retriever
    with tracer.start_as_current_span(
        "retrieving_documents", 
        openinference_span_kind = 'retriever'
    ) as span:
        
        # Log the event of starting retrieval
        span.add_event("Starting retrieve")
        # Record the input query as an attribute for visibility
        # Phoenix allows you to use span.set_input
        span.set_input(query)
        try:
            # Simulate a retrieval failure if 'fail' is True
            if fail:
                raise ValueError(f"Retrieve failed for query: {query}")

            # Simulated list of retrieved documents
            retrieved_docs = ['retrieved doc1', 'retrieved doc2', 'retrieved doc3']
            # Record details about each retrieved document
            for i, doc in enumerate(retrieved_docs):
                span.set_attribute(f"retrieval.documents.{i}.document.id", i)
                span.set_attribute(f"retrieval.documents.{i}.document.content", doc)
                span.set_attribute(f"retrieval.documents.{i}.document.metadata", f"Metadata for document {i}")
        except Exception as e:
            # If an exception occurs, log and set the span status to indicate an error
            span.set_status(Status(StatusCode.ERROR, str(e)))
            span.set_attribute("error.type", type(e).__name__)
            span.set_attribute("error.message", str(e))
            # Reraise the exception for handling by the caller
            raise

        # Mark the span as successful if no error was raised
        span.set_status(Status(StatusCode.OK))
        return retrieved_docs

# The @tracer.chain decorator replaces the manual start_as_current_span calls
# for these functions: each decorated call creates a span named after the
# function, records inputs/outputs, and nests under its caller's span. The
# functions keep the same input/output contracts as their section 2 versions.
# ---------------------------------------------------------------------------
# 3.4.1 The remaining RAG functions
# ---------------------------------------------------------------------------

@tracer.chain
def format_documents(retrieved_docs):
    t = ''
    for i, doc in enumerate(retrieved_docs):
        t += f'Retrieved doc: {doc}\n'
    return t

@tracer.chain
def augment_prompt(query, formatted_documents):
    
    # Create a prompt that combines the query and formatted documents
    PROMPT = f"Answer the query: {query}.\nRelevant documents:\n{formatted_documents}"
    return PROMPT

@tracer.chain
def generate(prompt):
    generated_text = f"Generated text for prompt {prompt}"
    return generated_text

@tracer.chain
def rag_pipeline(query, fail = False):
    # Step 1: Retrieve documents based on the query
    retrieved_docs = retrieve(query, fail = fail)
    # Step 2: Format the retrieved documents
    formatted_docs = format_documents(retrieved_docs)
    # Step 3: Augment the query with relevant documents to form a prompt
    prompt = augment_prompt(query, formatted_docs)
    # Step 4: Generate a response from the augmented prompt
    generated_response = generate(prompt)
    return generated_response

# ---------------------------------------------------------------------------
# 3.5 Using the UI to analyze the traces
# ---------------------------------------------------------------------------

# One successful and one failing call exercise the Phoenix trace paths; the
# exception from the failing call is caught so the demo can continue. Then a
# real-looking question produces another successful trace in the UI.
response = rag_pipeline("This is a test query")
try:
    response = rag_pipeline("This is a test query that failed", fail = True)
except:
    pass

utils.make_url()

response = rag_pipeline("What is purpose of using Jira")

# The notebook calls utils.restart_kernel() here before the Weaviate section.

# ---------------------------------------------------------------------------
# 4 - Tracing and Evaluation with Weaviate
# ---------------------------------------------------------------------------

# Study copy: flask_app starts its server on import, and weaviate_server
# starts embedded Weaviate (that step can download the Weaviate binary).
# Remove this guard to run section 4.
raise SystemExit(
    "Section 4 imports flask_app and weaviate_server from 10_RAG. "
    "This study copy stops here so those imports cannot start the "
    "inference server or download the Weaviate binary. Remove this guard "
    "to continue with the Weaviate tracing section."
)

# Section 4 swaps the simulated retriever for Weaviate and the simulated
# generator for a real OpenAI-compatible call. Importing flask_app starts the
# local embedding/reranker server, and importing weaviate_server starts the
# embedded Weaviate instance those queries use.
from phoenix.otel import register
from opentelemetry.trace import Status, StatusCode
import phoenix as px
import flask_app
import weaviate
import utils
import weaviate_server

# The registered provider below starts exporting to Phoenix. launch_app starts
# the UI session and make_url prints the link to open.
utils.make_url()
session = px.launch_app()

# ---------------------------------------------------------------------------
# 4.1 Configuring the tracer
# ---------------------------------------------------------------------------

# Register a Phoenix tracer provider for the Weaviate pipeline.
# auto_instrument=True wraps OpenAI client calls, so the LLM request in
# query_openai is traced without manual span code; Weaviate retrieval still
# needs the manual span below.
from phoenix.otel import register
phoenix_project_name = "example-rag-pipeline-with-weaviate"

# With phoenix, we just need to register to get the tracer provider with the appropriate endpoint. Providing auto_instrument = True, OpenAI calls are automatically traced
# TogetherAI is OpenAI compatible!
tracer_provider_phoenix = register(project_name=phoenix_project_name, endpoint="http://127.0.0.1:6006/v1/traces", auto_instrument=True)

# Retrieve a tracer for manual instrumentation
tracer = tracer_provider_phoenix.get_tracer(__name__)

# Connect to the embedded Weaviate started by weaviate_server.py, load the FAQ
# records, and get the existing Faq collection that the retriever will query.
# ---------------------------------------------------------------------------
# 4.2 Preparing the Weaviate client and collection
# ---------------------------------------------------------------------------

# Connecting the weaviate client
client = weaviate.connect_to_local(port=8079, grpc_port=50050)

import joblib
# The lab loads "faq.joblib"; this repo stores it under dataset/.
data = joblib.load("dataset/faq.joblib")

# Let's recall the data structure
data[0]

# Loading the collection
collection = client.collections.get("Faq")

len(collection)

# ---------------------------------------------------------------------------
# 4.3 The Retriever
# ---------------------------------------------------------------------------

# Weaviate retrieval wrapped in a manual Phoenix span. near_text embeds the
# query and returns SearchResult with .objects; each object has .uuid,
# .metadata, and .properties (including question/answer). Recording those
# fields under retrieval.documents.i lets Phoenix display them as the
# retrieved context for this trace.
def retrieve(query_text, limit=5):
    # Start a span for the query
    with tracer.start_as_current_span(
        "query_weaviate", openinference_span_kind="retriever"
    ) as span:
        # Set the input for the span
        span.set_input(query_text)

        # Query the collection
        collection_name = "Faq"
        chunks = client.collections.get(collection_name)
        results = chunks.query.near_text(query=query_text, limit=limit)

        # Set the retrieved documents as attributes on the span
        for i, document in enumerate(results.objects):
            span.set_attribute(f"retrieval.documents.{i}.document.id", str(document.uuid))
            span.set_attribute(f"retrieval.documents.{i}.document.metadata", str(document.metadata))
            span.set_attribute(
                f"retrieval.documents.{i}.document.content", str(document.properties)
            ) 

        return results

# These two @tracer.chain helpers turn the retriever's objects into the text
# context in the prompt: format_context pulls question/answer pairs out of
# results.objects, and create_prompt wraps the user query and context. The
# decorators record both calls as spans nested under rag_pipeline.
# Process and format the retrieved results
@tracer.chain 
def format_context(results):
    context = ""
    for item in results.objects:
        properties = item.properties
        context += f"Question: {properties['question']}\n"
        context += f"Answer: {properties['answer']}\n"
    return context

# Create a prompt with the retrieved information
@tracer.chain
def create_prompt(query_text, context):
    prompt = f"""
Based on the following information, please answer the FAQ related question: "{query_text}"

Relevant FAQ (ordered by relevance):
{context}
"""
    return prompt

# ---------------------------------------------------------------------------
# 4.4 LLM call with openai library
# ---------------------------------------------------------------------------

import httpx
from openai import OpenAI, DefaultHttpxClient
from utils import get_proxy_headers, get_proxy_url, get_together_key

# Custom transport to bypass SSL verification. This is only needed if using our proxy. Otherwise you can ignore it.
transport = httpx.HTTPTransport(local_address="0.0.0.0", verify=False)

base_url = get_proxy_url() # If using together endpoint, add it here https://api.together.xyz/

# Create a DefaultHttpxClient instance with the custom transport
http_client = DefaultHttpxClient(transport=transport, headers=get_proxy_headers())

# You can use any openai compatible endpoint here!
llm_client = OpenAI(
    api_key = get_together_key(), # Set any as our proxy does not use it. Set the together api key if using the together endpoint.
    base_url=base_url, # If using together endpoint, add it here https://api.together.xyz/
    http_client=http_client, # ssl bypass to make it work via proxy calls, remove it if running with together.ai endpoint 
)

# query_openai sends the prompt as a system + user message pair to the
# OpenAI-compatible endpoint and returns the assistant text from the first
# choice. Because auto_instrument=True was set on the Phoenix provider above,
# this call appears in the trace automatically; no manual span is added here.
# There is no need to trace as the auto_instrument was set to true
def query_openai(prompt):
    response = llm_client.chat.completions.create(
        model="meta-llama/Llama-3.2-3B-Instruct-Turbo",
        messages=[
            {"role": "system", "content": "You are a helpful assistant from a customer support."},
            {"role": "user", "content": prompt},
        ],
    )
    return response.choices[0].message.content

# The @tracer.chain decorator wraps this whole pipeline as a parent span. Its
# steps pass one result into the next: query -> retrieve SearchResult ->
# format_context text -> create_prompt string -> query_openai answer text.
@tracer.chain
def rag_pipeline(query):
    # Execute the query
    retrieved_documents = retrieve(query)
    context = format_context(retrieved_documents)
    
    # Create a prompt with the retrieved information
    final_prompt = create_prompt(query, context)
    
    # Execute the OpenAI query
    final_answer = query_openai(final_prompt)

    return final_answer

# Two demo questions exercise the pipeline; each creates a trace tree you can
# inspect in the Phoenix UI, and the printed response is the final answer text.
response = rag_pipeline("Can I get a refund or exchange for another shirt?")
print(response)

response = rag_pipeline("What are your working hours?")
print(response)

# Print the Phoenix UI URL again for convenience after the pipeline runs.
# Checkout the traces in the Phoenix UI!
utils.make_url()
