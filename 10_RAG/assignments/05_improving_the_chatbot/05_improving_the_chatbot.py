# Module 5 Graded Assignment - Improving the ChatBot
# Study copy of the DeepLearning.AI *Retrieval Augmented Generation (RAG)*
# programming assignment "Improving the ChatBot".
#
# The notebook has graded cells for:
#   1. simplified FAQ vs Product routing
#   2. simplified FAQ retrieval with a 5-item semantic search
#   3. simplified creative vs technical routing
#   4. simplified product retrieval without metadata filters
#   5. logging a query/result/token total
# It also adds Phoenix tracing and compares standard vs simplified runs.
# See README.md for the course links and local adaptations.

# Lesson imports: pandas/joblib for data, collection helpers for Weaviate,
# Weaviate Filter/query types, and shared LLM/tracing helpers from utils.
import pandas as pd
from setup_collections import ensure_faq_collection, ensure_products_collection


# --- Notebook code cell 3 ---
# Filter builds metadata predicates for Weaviate queries; weaviate is the
# client; joblib loads the bundled FAQ/product datasets.
from weaviate.classes.query import Filter
import weaviate
import joblib

# --- Notebook code cell 4 ---
# unittests contains the grading checks; json pretty-prints response dicts;
# utils supplies the LLM call, UI, printing, and URL helpers used below.
import unittests
import json
from utils import (
    ChatWidget, 
    generate_with_single_input,
    process_and_print_query,
    print_properties,
    make_url
)

# Kill processes on ports before importing flask_app and weaviate_server
# WARNING: Running this cell twice may kill the active kernel

# Importing these starts/loads the local inference server and embedded Weaviate
# client that the notebook relies on. (In this study copy they are disabled.)
import flask_app
import weaviate_server

# ---------------------------------------------------------------------------
# 1.2 Loading the Weaviate client
# ---------------------------------------------------------------------------

# --- Notebook code cell 6 ---
# Connect to the local Weaviate HTTP port 8079 and gRPC port 50050.
client = weaviate.connect_to_local(port=8079, grpc_port=50050)

# ---------------------------------------------------------------------------
# 1.3 Preparing the Tracing with Phoenix
# ---------------------------------------------------------------------------

# --- Notebook code cell 8 ---
# Phoenix/OpenTelemetry imports: px launches the local UI, register creates the
# tracer provider, Status/StatusCode let spans record success or failure.
import phoenix as px
from phoenix.otel import register
from opentelemetry.trace import Status, StatusCode

# --- Notebook code cell 9 ---
# Launch the lab and the URL
# make_url prints the Phoenix UI address; launch_app starts Phoenix locally.
make_url()
session = px.launch_app()

# ---------------------------------------------------------------------------
# 1.4 (Optional) Setting model cost per token
# ---------------------------------------------------------------------------

# --- Notebook code cell 11 ---
# Open the Phoenix model-pricing settings page so token costs shown in traces
# are priced correctly (optional).
make_url("/settings/models")

# --- Notebook code cell 14 ---
# Setting up the telemetry

phoenix_project_name = "chatbot"

# With phoenix, we just need to register to get the tracer provider with the appropriate endpoint. 
# Different from the ungraded lab, you will NOT use auto_instrument = True, as there are LLM calls not needed to be traced (examples, calls within unittests etc.)

# register returns a tracer provider pointed at the local Phoenix collector;
# get_tracer gives the tracer used to open spans around routing/retrieval/LLM
# steps later. Spans are what the Phoenix UI displays as traces.
tracer_provider_phoenix = register(project_name=phoenix_project_name, endpoint="http://127.0.0.1:6006/v1/traces")

# Retrieve a tracer for manual instrumentation
tracer = tracer_provider_phoenix.get_tracer(__name__)

# ---------------------------------------------------------------------------
# 2 - A Quick Recap on the Database Structure
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# 2.1 Products Database
# ---------------------------------------------------------------------------

# --- Notebook code cell 17 ---
# Loading products data
# The products dataset is a list of dicts with fields like product_id, price,
# productDisplayName, categories, color, gender, usage, season, and year.
products_data = joblib.load('dataset/clothes_json.joblib')

# --- Notebook code cell 18 ---
# Let's get one example
products_data[0]

# ---------------------------------------------------------------------------
# 2.2 FAQ Database
# ---------------------------------------------------------------------------

# --- Notebook code cell 21 ---
# The FAQ dataset is a list of dicts with question, answer, and type keys.
faq = joblib.load("dataset/faq.joblib")

# --- Notebook code cell 22 ---
# Get an example
faq[:2]

# ---------------------------------------------------------------------------
# 3 - Recap on LLM calls and new output
# ---------------------------------------------------------------------------

# --- Notebook code cell 26 ---
# The output is a dictionary containing the role and content from the LLM call, as well as the token usage.:
# generate_with_single_input returns the OpenAI-compatible response: text at
# choices[0].message.content and token counts under usage; the print shows the
# full nested shape.
result = generate_with_single_input("What are the primary colors?")
print(json.dumps(result, indent = 2))

# --- Notebook code cell 27 ---
# To retreive the content, then you should do as follows:
print(result['choices'][0]['message']['content'])

# --- Notebook code cell 28 ---
# The total tokens count (input + output) for this is:
print(result['usage']['total_tokens'])

# ---------------------------------------------------------------------------
# 3.1 Function to generate the parameters dictionary
# ---------------------------------------------------------------------------

# --- Notebook code cell 32 ---
# Package the prompt and sampling options into a dict whose keys match
# generate_with_single_input's parameters, so the call site can spread it with
# **kwargs. Lower temperature is more deterministic; max_tokens caps reply length.
def generate_params_dict(
    prompt: str,
    temperature: float = 1.0,
    role: str = 'user',
    top_p: float = 1.0,
    max_tokens: int = 500,
    model: str = "Qwen/Qwen3.5-9B"
) -> dict:
    """
    Generates a dictionary of parameters for calling a Language Learning Model (LLM),
    allowing for the customization of several key options that can affect the output from the model. 

    Args:
        prompt (str): The input text that will be provided to the model to guide text generation.
        temperature (float): A value between 0 and 1 that controls the randomness of the model's output; 
            lower values result in more repetitive and deterministic results, while higher values enhance randomness.
        role (str): The role designation to be used in context, typically identifying the initiator of the interaction.
        top_p (float): A value between 0 and 1 that manages diversity through the technique of nucleus sampling; 
            this parameter limits the set of considered words to the smallest possible while maintaining 'top_p' cumulative probability.
        max_tokens (int): The maximum number of tokens that the model is allowed to generate in response, where a token can 
            be as short as one character or as long as one word.
        model (str): The specific model identifier to be utilized for processing the request. This typically specifies both 
            the version and configuration of the LLM to be employed.

    Returns:
        dict: A dictionary containing all specified parameters which can then be used to configure and execute a call to the LLM.
    """
    # Create the dictionary with the necessary parameters
    kwargs = {
        "prompt": prompt,
        "role": role,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
        "model": model
    }
    return kwargs

# --- Notebook code cell 33 ---
# Demo: build a deterministic params dict and pass it as keyword arguments.
kwargs = generate_params_dict("Solve 3x^2 + 5 = 0")
print(kwargs)

# --- Notebook code cell 34 ---
# Now you can call the LLM 
# **kwargs spreads the dict into generate_with_single_input; the response again
# has content at choices[0].message.content and token usage under usage.
result = generate_with_single_input(**kwargs)
content = result['choices'][0]['message']['content']
total_tokens = result['usage']['total_tokens']
print(f"Content: {content}\n\nTotal Tokens: {total_tokens}")

# ---------------------------------------------------------------------------
# 4 - Improving task handling / 4.1 Refactoring the function to decide whether it is an FAQ or product-related question
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Exercise 1
# ---------------------------------------------------------------------------

# --- Notebook code cell 37 ---
# GRADED CELL 
# First routing stage: ask a cheap LLM call to label the query FAQ or Product.
# Returns (label, total_tokens); the label decides which retrieval path
# answer_query runs later, and tokens are added to the query's cost.
def check_if_faq_or_product(query, simplified = False):
    """
    Determines whether a given instruction prompt is related to a frequently asked question (FAQ) or a product inquiry.

    Parameters:
    - query (str): The instruction or query that needs to be labeled as either FAQ or Product related.
    - simplified (bool): If True, uses a simplified prompt.

    Returns:
    - str: The label 'FAQ' if the prompt is deemed a frequently asked question, 'Product' if it is related to product information, or
      None if the label is inconclusive.
    """
 
    # Two prompt variants: the full prompt carries more few-shot examples; the
    # simplified prompt keeps fewer to spend fewer tokens per routing call.
    # If not simplified, uses a more complex prompt
    if not simplified:
        PROMPT = f"""Label the following instruction as an FAQ related answer or a product related answer for a clothing store.
        Product related answers are answers specific about product information or that needs to use the products to give an answer.
        Examples:
                Is there a refund for incorrectly bought clothes? Label: FAQ
                Where are your stores located?: Label: FAQ
                Tell me about the cheapest T-shirts that you have. Label: Product
                Do you have blue T-shirts under 100 dollars? Label: Product
                What are the available sizes for the t-shirts? Label: FAQ
                How can I contact you via phone? Label: FAQ
                How can I find the promotions? Label: FAQ
                Give me ideas for a sunny look. Label: Product
        Return only one of the two labels: FAQ or Product, nothing more.
        Query to classify: {query}
                 """

    ##############################################
    ######### GRADED PART STARTS HERE ############
    ##############################################
    
    ### START CODE HERE ###

    # If simlpified, uses a simplified prompt.
    else:
        PROMPT = f"""Label the following instruction as an FAQ related answer or a product related answer for a clothing store.
        Product related answers are answers specific about product information or that needs to use the products to give an answer.
        Examples:
                Is there a refund for incorrectly bought clothes? Label: FAQ
                Tell me about the cheapest T-shirts that you have. Label: Product
                What are the available sizes for the t-shirts? Label: FAQ
                Give me ideas for a sunny look. Label: Product
        Return only one of the two labels: FAQ or Product, nothing more.
        Query to classify: {query}
        """
        
    ### END CODE HERE ###

    ##############################################
    ######### GRADED PART ENDS HERE ############
    ##############################################
        
    # Open a "tool" span for the routing step and record its inputs. Phoenix
    # shows this span as the parent of the LLM call nested inside it.
    with tracer.start_as_current_span("routing_faq_or_product", openinference_span_kind = 'tool') as span:
        span.set_input(str({"query":query, "simplified": simplified}))
        
        # Get the kwargs dictinary to call the llm, with PROMPT as prompt, low temperature (0 or near 0) and max_tokens = 10
        kwargs = generate_params_dict(PROMPT, temperature = 0, max_tokens = 10)

        # Call generate_with_single_input with **kwargs
        # The nested "llm" span captures the model call and its token/model metadata.
        with tracer.start_as_current_span("router_call", openinference_span_kind = 'llm') as router_span:
            router_span.set_input(kwargs)
            try:
                response = generate_with_single_input(**kwargs) 
            except Exception as error:
                router_span.record_exception(error)
                router_span.set_status(Status(StatusCode.ERROR))
            else:
                # OpenInference Semantic Conventions for computing Costs
                router_span.set_attribute("llm.token_count.prompt", response['usage']['prompt_tokens'])
                router_span.set_attribute("llm.token_count.completion", response['usage']['completion_tokens'])
                router_span.set_attribute("llm.token_count.total", response['usage']['total_tokens'])
                router_span.set_attribute("llm.model_name", response['model'])
                router_span.set_attribute("llm.provider", 'together.ai')
                router_span.set_output(response)
                router_span.set_status(Status(StatusCode.OK))
        
    
        # Get the Label by accessing the content key of the response dictionary
        label = response['choices'][0]['message']['content']
        total_tokens = response['usage']['total_tokens']
        span.set_output(str({"label": label, 'total_tokens':total_tokens}))
        span.set_status(Status(StatusCode.OK))

        # Improvement to prevent cases where LLM outputs more than one word
        if 'faq' in label.lower():
            label = 'FAQ'
        elif 'product' in label.lower():
            label = 'Product'
        else:
            label = 'undefined'
    
        # Return the normalized label and the routing call's token total.
        return label, total_tokens

# --- Notebook code cell 38 ---
# Run the provided grader for the router with sample queries and labels.
unittests.test_check_if_faq_or_product(check_if_faq_or_product)

# --- Notebook code cell 40 ---
# Demo comparison: run both prompt variants on five queries and print the
# predicted label and token count for each (colored by correctness/budget).
queries = [
    'What is your return policy?', 
    'Give me three examples of blue T-shirts you have available.', 
    'How can I contact the user support?', 
    'Do you have blue Dresses?',
    'Create a look suitable for a wedding party happening during dawn.'
]

labels = ['FAQ', 'Product', 'FAQ', 'Product', 'Product']

for query, correct_label in zip(queries, labels):
    # Call check_if_faq_or_product and store the results
    response_std, tokens_std = check_if_faq_or_product(query, simplified=False)
    response_simp, tokens_simp = check_if_faq_or_product(query, simplified=True)
    
    # Print results
    process_and_print_query(query, correct_label, response_std, tokens_std, response_simp, tokens_simp)

# ---------------------------------------------------------------------------
# 4.2 Answering a FAQ question
# ---------------------------------------------------------------------------

# --- Notebook code cell 42 ---
# Turn a list of FAQ dicts (keys: question, answer, type) into one
# newline-delimited text block. @tracer.tool marks this helper as a tool span
# in Phoenix. The returned layout is inserted into query_on_faq's prompts.
@tracer.tool
def generate_faq_layout(faq_dict):
    """
    Generates a formatted string layout for a list of FAQs.

    This function iterates through a dictionary of frequently asked questions (FAQs) and constructs
    a string where each question is followed by its corresponding answer and type.

    Parameters:
    - faq_dict (list): A list of dictionaries, each containing keys 'question', 'answer', and 'type' 
      representing an FAQ entry.

    Returns:
    - str: A string representing the formatted layout of FAQs, with each entry on a separate line.
    """
    # Initialize an empty string
    t = ""
    
    # Iterate over every FAQ question in the FAQ list
    for f in faq_dict:
        # Append the question with formatted string (remember to use f-string and access the values as f['question'], f['answer'] and so on)
        # Also, do not forget to add a new line character (\n) at the end of each line.
        t += f"Question: {f['question']} Answer: {f['answer']} Type: {f['type']}\n" 

    return t

# --- Notebook code cell 43 ---
# You can generate a full faq_layout with the entire FAQ questions
# The layout uses Question/Answer/Type labels that query_on_faq's prompt reads.
faq_layout = generate_faq_layout(faq)
print(faq_layout[:1000])

# --- Notebook code cell 44 ---
# You can choose some faq questions and generate a layout from them. 
# They just need to be in a list with dictionaries with the necessary keys: 'question', 'answer' and 'type'
# Passing a slice shows how a handful of entries renders.
print(generate_faq_layout(faq[1:2]))

# ---------------------------------------------------------------------------
# 4.3 Querying on FAQ
# ---------------------------------------------------------------------------

# --- Notebook code cell 46 ---
# Get or create the "Faq" collection; the batch block below populates it so
# query.near_text can retrieve relevant entries later.
faq_collection = ensure_faq_collection(client)

# --- Notebook code cell 48 ---
from tqdm import tqdm
from weaviate.util import generate_uuid5
# Set up a batch process with specified fixed size and concurrency
# fixed_size groups add_object calls into batches; exiting the with block
# flushes the last queued objects. Each FAQ dict is stored as properties.
with faq_collection.batch.fixed_size(batch_size=20, concurrent_requests=5) as batch:
    # Iterate over a subset of the dataset
    for document in tqdm(faq):
        # Generate a UUID based on the chunk text for unique identification
        uuid = generate_uuid5(document['question'])

        # Add the chunk object to the batch with properties and UUID
        batch.add_object(
            properties=document,
            uuid=uuid,
        )

# --- Notebook code cell 50 ---
# Semantic search on the FAQ collection: Weaviate embeds the query text and
# returns the 5 nearest FAQ objects in res.objects (each has .properties,
# .uuid, and .metadata).
res = faq_collection.query.near_text("What is the return policy?", limit = 5)

# --- Notebook code cell 51 ---
# Dump the stored properties of each matched FAQ object.
for obj in res.objects:
    print_properties(obj)

# ---------------------------------------------------------------------------
# Exercise 2
# ---------------------------------------------------------------------------

# --- Notebook code cell 53 ---
# GRADED CELL 

# Exercise 2: build the LLM call parameters for answering an FAQ question.
# Returns a kwargs dict (not a model response); the caller later spreads it
# into generate_with_single_input. simplified=False puts the whole FAQ in the
# prompt; simplified=True retrieves the 5 nearest FAQ entries first.
def query_on_faq(query, simplified = False, **kwargs):
    """
    Constructs a prompt to query an FAQ system and generates a response.

    This function integrates an FAQ layout into the prompt to help generate a suitable answer to the given query
    using a language model. It supports additional keyword arguments to customize the prompt generation process.

    Parameters:
    - query (str): The query about which the function seeks to provide an answer from the FAQ.
    - simplified (bool): If True, uses semantic search to extract a relevant subset of FAQ questions
    - **kwargs: Optional keyword arguments for extra configuration of prompt parameters.

    Returns:
    - str: The response generated from the language model based on the input query and FAQ layout.

    """

    
    # If not simplified, generate the faq layout with the entire FAQ questions
    if not simplified:
        # Set the tracer as a chain type, since in non-simplified version, the full FAQ is used
        with tracer.start_as_current_span("query_on_faq", openinference_span_kind="tool") as span:
            
            span.set_input({"query": query, "simplified": simplified})
            faq_layout = generate_faq_layout(faq)
            
            # Generate the prompt
            PROMPT = f"""You will be provided with an FAQ for a clothing store. 
        Answer the instruction based on it. You might use more than one question and answer to make your answer. Only answer the question and do not mention that you have access to a FAQ. 
        <FAQ_ITEMS>
        PROVIDED FAQ: {faq_layout}
        </FAQ_ITEMS>
        Question: {query}
            """ 
            span.set_attribute("prompt", PROMPT)

            # Generate the parameters dict with PROMPT and **kwargs 
            kwargs = generate_params_dict(PROMPT, **kwargs) 

            span.set_attribute("output", str(kwargs))
            span.set_status(Status(StatusCode.OK))
    
            # Return the parameter dict for the final FAQ answer call.
            return kwargs
        
   
    
    else:
        with tracer.start_as_current_span("query_on_faq", openinference_span_kind="tool") as span:
            span.set_input({"query": query, "simplified": simplified})
            with tracer.start_as_current_span("retrieve_faq_questions", openinference_span_kind="retriever") as retrieve_span:
                
                ##############################################
                ######### GRADED PART STARTS HERE ############
                ##############################################
                
                ### START CODE HERE ###
                
                # Get the 5 most relevant FAQ objects, in this case limit = None
                results = faq_collection.query.near_text(query, limit=5)

                ### END CODE HERE ###

                ##############################################
                ######### GRADED PART ENDS HERE ##############
                ##############################################
                
                # Set the retrieved documents as attributes on the span
                for i, document in enumerate(results.objects): 
                    retrieve_span.set_attribute(f"retrieval.documents.{i}.document.id", str(document.uuid)) 
                    retrieve_span.set_attribute(f"retrieval.documents.{i}.document.metadata", str(document.metadata)) 
                    retrieve_span.set_attribute( 
                        f"retrieval.documents.{i}.document.content", str(document.properties) 
                    )  
            # Transform the results in a list of dictionary
                results = [x.properties for x in results.objects] 
                # Reverse the order to add the most relevant objects in the bottom, so it gets closer to the end of the input
                results.reverse() 
                # Generate the faq layout with the new list of FAQ questions `results`
                faq_layout = generate_faq_layout(results) 

            # Different prompt to deal with this new scenario. 
            PROMPT = (f"You will be provided with a query for a clothing store regarding FAQ. It will be provided relevant FAQ from the clothing store." 
        f"Answer the query based on the relevant FAQ provided. They are ordered in decreasing relevance, so the first is the most relevant FAQ and the last is the least relevant."  
        f"Answer the instruction based on them. You might use more than one question and answer to make your answer. Only answer the question and do not mention that you have access to a FAQ.\n"  
        f"<FAQ>\n"  
        f"RELEVANT FAQ ITEMS:\n{faq_layout}\n"  
        f"</FAQ>\n" 
        f"Query: {query}")

    
        
            span.set_attribute("prompt", PROMPT)
        
            # Generate the parameters dict with PROMPT and **kwargs 
            kwargs = generate_params_dict(PROMPT, **kwargs) 
        
            span.set_attribute("output", str(kwargs))
            span.set_status(Status(StatusCode.OK))
    
            # Return the parameter dict for the final FAQ answer call.
            return kwargs

# --- Notebook code cell 54 ---
# Run the query_on_faq grader: simplified prompt must include at most 5 FAQs.
unittests.test_query_on_faq(query_on_faq)

# --- Notebook code cell 55 ---
# Get the dictionary of arguments
# Standard path: the prompt embeds the entire FAQ layout (largest token cost).
kwargs = query_on_faq("I received the dress I ordered but I don't like it. How can I return it?")

# --- Notebook code cell 56 ---
# The number of split tokens in this prompt is:
# Count whitespace-separated words as a rough prompt-size proxy.
print(len(kwargs['prompt'].split()))

# --- Notebook code cell 58 ---
# Run the inference
result = generate_with_single_input(**kwargs)

# --- Notebook code cell 60 ---
# Print the answer text returned by the standard prompt.
print(result['choices'][0]['message']['content'])

# --- Notebook code cell 61 ---
# Get the total tokens
# Token usage for the standard final answer call.
print(result['usage']['total_tokens'])

# --- Notebook code cell 63 ---
# Get the dictionary of arguments
# Simplified path: retrieves the 5 nearest FAQs before building the prompt.
kwargs = query_on_faq("I received the dress I ordered but I don't like it. How can I return it?", simplified = True)

# --- Notebook code cell 64 ---
# The number of split tokens in this prompt is:
# Compare this word count with the standard prompt above.
print(len(kwargs['prompt'].split()))

# --- Notebook code cell 65 ---
# Run the inference
result = generate_with_single_input(**kwargs)

# --- Notebook code cell 66 ---
# Print the answer for the simplified prompt.
print(result['choices'][0]['message']['content'])

# --- Notebook code cell 67 ---
# Get the total tokens
# Token usage for the simplified final answer call.
print(result['usage']['total_tokens'])

# ---------------------------------------------------------------------------
# 4.4 Improving the Decision Between Creative or Technical Product Queries / Exercise 3
# ---------------------------------------------------------------------------

# --- Notebook code cell 70 ---
# GRADED CELL 
# Exercise 3: classify a product query as "creative" (suggestions/outfits) or
# "technical" (catalogue facts/prices). Returns (label, total_tokens); the
# label later selects sampling parameters in get_params_for_task.
def decide_task_nature(query, simplified = True):
    """
    Determines the nature of a query, labeling it as either creative or technical.

    This function constructs a prompt for a language model to decide if a given query requires a creative response,
    such as making suggestions or composing ideas, or a technical response, like providing product details or prices.

    Parameters:
    - query (str): The query to be evaluated for its nature.
    - simplified (bool): If True, uses a simplified prompt.

    Returns:
    - str: The label 'creative' if the query requires creative input, or 'technical' if it requires technical information.
    """


    
    if not simplified:
        PROMPT = f"""Decide if the following query is a query that requires creativity (creating, composing, making new things) or technical (information about products, prices etc.). Label it as creative or technical.
          Examples:
          Give me suggestions on a nice look for a nightclub. Label: creative
          What are the blue dresses you have available? Label: technical
          Give me three Tshirts for summer. Label: technical
          Give me a look for attending a wedding party. Label: creative
          Give me suggestions on clothes that match a green Tshirt. Label: creative
          I would like a suggestion on which products match a green Tshirt I already have. Label: creative

          Query to be analyzed: {query}. Only output one token with the label
          """

    # If simplified, uses a simplified query

    ##############################################
    ######### GRADED PART STARTS HERE ############
    ##############################################

    ### START CODE HERE ###

    else:
        PROMPT = f"""Decide if the following query is a query that requires creativity (creating, composing, making new things) or technical (information about products, prices etc.). Label it as creative or technical.
          Examples:
          Give me suggestions on a nice look for a nightclub. Label: creative
          What are the blue dresses you have available? Label: technical
          Give me three Tshirts for summer. Label: technical

          Query to be analyzed: {query}. Only output one token with the label
          """
    ### END CODE HERE ###

    ##############################################
    ######### GRADED PART ENDS HERE ##############
    ##############################################

    
    # Tool span for the routing step; the nested LLM span records the model call.
    with tracer.start_as_current_span("decide_task_nature", openinference_span_kind="tool") as span:
    # Generate the kwards dictionary by passing the PROMPT, low temperature and max_tokens = 1
        # Low temperature plus max_tokens=1 pushes the model toward a single label token.
        span.set_input({"query":query, "simplified": simplified})
        kwargs = generate_params_dict(PROMPT, temperature = 0, max_tokens = 1)

        with tracer.start_as_current_span("router_call", openinference_span_kind = 'llm') as router_span:
            router_span.set_input(kwargs)
            try:
                response = generate_with_single_input(**kwargs) 
            except Exception as error:
                router_span.record_exception(error)
                router_span.set_status(Status(StatusCode.ERROR))
            else:
                # OpenInference Semantic Conventions for computing Costs
                router_span.set_attribute("llm.token_count.prompt", response['usage']['prompt_tokens'])
                router_span.set_attribute("llm.token_count.completion", response['usage']['completion_tokens'])
                router_span.set_attribute("llm.token_count.total", response['usage']['total_tokens'])
                router_span.set_attribute("llm.model_name", response['model'])
                router_span.set_attribute("llm.provider", 'together.ai')
                router_span.set_output(response)
                router_span.set_status(Status(StatusCode.OK))

        # Get the Label by accessing the content key of the response dictionary
        label = response['choices'][0]['message']['content']
        total_tokens = response['usage']['total_tokens']
        span.set_output(str({"label": label, 'total_tokens':total_tokens}))
        span.set_status(Status(StatusCode.OK))    
    
        # Return the predicted label and the routing call's token count.
        return label, total_tokens

# --- Notebook code cell 71 ---
# Run the grader for the task-nature router.
unittests.test_decide_task_nature(decide_task_nature)

# --- Notebook code cell 72 ---
# Demo queries paired with their expected creative/technical labels.
queries = ["Give me two sneakers with vibrant colors.",
           "What are the most expensive clothes you have in your catalogue?",
           "I have a green Dress and I like a suggestion on an accessory to match with it.",
           "Give me three trousers with vibrant colors you have in your catalogue.",
           "Create a look for a woman walking in a park on a sunny day. It must be fresh due to hot weather."
           ]

labels = ['technical', 'technical', 'creative', 'technical', 'creative']

# --- Notebook code cell 73 ---
# Demo comparison: ANSI green marks a correct label or <=150 tokens; red marks
# a wrong label or a call over the token threshold.
for query, correct_label in zip(queries, labels):
    response, total_tokens = decide_task_nature(query, simplified = True)
    label = response
    if label == correct_label:
        label = "\033[32m" + label + "\033[0m" 
    else:
        label = "\033[31m" + label + "\033[0m"
    if total_tokens > 150:
        total_tokens = "\033[31m"  + str(total_tokens) + "\033[0m"
    else:
        total_tokens = "\033[32m"  + str(total_tokens) + "\033[0m"
    print(f"Query: {query} Label Predicted: {label}. Correct Label: {correct_label} Total Tokens: {total_tokens}")

# ---------------------------------------------------------------------------
# 4.5 Retrieving the parameters for a given task
# ---------------------------------------------------------------------------

# --- Notebook code cell 75 ---
# Pick sampling settings for the final answer based on the routed task label:
# creative gets more randomness, technical stays tighter, and any unexpected
# label gets fallback defaults. Returns a dict merged into generate_params_dict.
@tracer.tool
def get_params_for_task(task):
    """
    Retrieves specific language model parameters based on the task nature.

    This function provides parameter sets tailored for creative or technical tasks to optimize
    language model behavior. For creative tasks, higher randomness is encouraged, while technical
    tasks are handled with more focus and precision. A default parameter set is provided for unexpected cases.

    Parameters:
    - task (str): The nature of the task ('creative' or 'technical').

    Returns:
    - dict: A dictionary containing 'top_p' and 'temperature' settings for the specified task.
    """
    # Create the parameters dict for technical and creative tasks
    PARAMETERS_DICT = {"creative": {'top_p': 0.9, 'temperature': 1},
                       "technical": {'top_p': 0.7, 'temperature': 0.3}} 
    
    # If task is technical, return the value for the key technical in PARAMETERS_DICT
    if task == 'technical':
        param_dict = PARAMETERS_DICT['technical'] 

    # If task is creative, return the value for the key creative in PARAMETERS_DICT
    if task == 'creative':
        param_dict = PARAMETERS_DICT['creative'] 

    # If task is a different value, fallback to another set of parameters
    else: # Fallback to a standard value
        param_dict = {'top_p': 0.5, 'temperature': 1} 

    
    return param_dict

# ---------------------------------------------------------------------------
# 5 - Retrieving Items Based on Metadata from a Query
# ---------------------------------------------------------------------------

# --- Notebook code cell 77 ---
# Let's remember the data structure of a product
# Inspect one product record to see the fields metadata filters can target.
products_data[0]

# --- Notebook code cell 79 ---
# Run this cell to generate the dictionary with the possible values for each key
# Collect all observed values per categorical field into `values`. The metadata
# prompt embeds these sets so the LLM only proposes values that exist in the
# catalogue. Identifier/price/name/subCategory/year fields are skipped.
values = {}
for d in products_data:
    for key, val in d.items():
        if key in ('product_id', 'price', 'productDisplayName', 'subCategory', 'year'):
            continue
        if key not in values.keys():
            values[key] = set()
        values[key].add(val)

# --- Notebook code cell 80 ---
# Example of possible values for the feature 'season'
# Notebook inspection: show the unique season labels gathered above.
values['season']

# ---------------------------------------------------------------------------
# 5.1 Generate metadata
# ---------------------------------------------------------------------------

# --- Notebook code cell 82 ---
# Ask the LLM for a JSON object of metadata filters matching the query. The
# prompt includes the valid values from `values`; the expected JSON always has
# gender, masterCategory, articleType, baseColour, price, usage, and season
# keys with list values (price is a min/max dict). Returns (raw content string,
# total_tokens); section 5.3 parses the string and builds Weaviate filters.
def generate_metadata_from_query(query):
    """
    Generates metadata in JSON format based on a given query to filter clothing items.

    This function constructs a prompt for a language model to create a JSON object that will
    guide the filtering of a vector database query for clothing items. It takes possible values from
    a predefined set and ensures only relevant metadata is included in the output JSON.

    Parameters:
    - query (str): The query describing specific clothing-related needs.

    Returns:
    - str: A JSON string representing metadata with keys like gender, masterCategory, articleType,
      baseColour, price, usage, and season. Each value in the JSON is within a list, with prices specified
      as a dict containing "min" and "max" values. Unrestricted keys should use ["Any"] and unspecified
      prices should default to {"min": 0, "max": "inf"}.
    """

    # Set the prompt. Remember to include the query, the desired JSON format, the possible values (passing {values} at some point) 
    # and explain to the LLM what is going on. 
    # Explicitly tell the llm to include gender, masterCategory, ArticleType, baseColour, price, usage and season as keys.
    # Also mention to the llm that price key must be a json with "min" and "max" values (0 if no lower bound and inf if no upper bound)
    # If there is no price set, add min = 0 and max = inf.
    PROMPT = f"""
    One query will be provided. For the given query, there will be a call on vector database to query relevant clothing items. 
    Generate a JSON with useful metadata to filter the products in the query. Possible values for each feature is in the following json: {values}

    Provide a JSON with the features that best fit in the query (can be more than one, write in a list). Also, if present, add a price key, saying if there is a price range (between values, greater than or smaller than some value).
    Only return the JSON, nothing more. price key must be a JSON with "min" and "max" values (0 if no lower bound and inf if no upper bound). 
    Always include gender, masterCategory, articleType, baseColour, price, usage and season as keys. All values must be within lists.
    If there is no price set, add min = 0 and max = inf.
    Only include values that are given in the json above. 
    
    Example of expected JSON:

    {{
    "gender": ["Women"],
    "masterCategory": ["Apparel"],
    "articleType": ["Dresses"],
    "baseColour": ["Blue"],
    "price": {{"min": 0, "max": "inf"}},
    "usage": ["Formal"],
    "season": ["All seasons"]
    }}

    Query: {query}
             """
    # Tool span for metadata generation; the nested span wraps the LLM call.
    with tracer.start_as_current_span("generate_metadata_from_query", openinference_span_kind="tool") as span:
        span.set_input(query)
        with tracer.start_as_current_span("llm_call", openinference_span_kind="llm") as metadata_span:
            # Generate the response with the generate_with_single_input, PROMPT, temperature = 0 (low randomness) and max_tokens = 1500.
            kwargs = {"prompt": PROMPT, 'temperature': 0, "max_tokens": 1500}  # @REPLACE EQUALS None
            metadata_span.set_input(kwargs)
            try:
                response = generate_with_single_input(**kwargs) 
            except Exception as error:
                metadata_span.record_exception(error)
                metadata_span.set_status(Status(StatusCode.ERROR))
            else:
                # OpenInference Semantic Conventions for computing Costs
                metadata_span.set_attribute("llm.token_count.prompt", response['usage']['prompt_tokens'])
                metadata_span.set_attribute("llm.token_count.completion", response['usage']['completion_tokens'])
                metadata_span.set_attribute("llm.token_count.total", response['usage']['total_tokens'])
                metadata_span.set_attribute("llm.model_name", response['model'])
                metadata_span.set_attribute("llm.provider", 'together.ai')
                metadata_span.set_output(response)
                metadata_span.set_status(Status(StatusCode.OK))

        # Get the Label by accessing the content key of the response dictionary
        content = response['choices'][0]['message']['content']
        total_tokens = response['usage']['total_tokens']
        span.set_output({"content": content, 'total_tokens':total_tokens})
        span.set_status(Status(StatusCode.OK))   

    
    # Return the raw JSON text and token count; parsing happens separately.
    return content, total_tokens

# --- Notebook code cell 83 ---
# Demo: ask for metadata for a query with a $300 per-item cap; raw JSON comes
# back as text, and cells 84-85 print it and its token cost.
content, total_tokens = generate_metadata_from_query("Create a look for a man that suits a sunny day in the park. I don't want to spend more than 300 dollars on each piece.")

# --- Notebook code cell 84 ---
print(content)

# --- Notebook code cell 85 ---
print(total_tokens)

# ---------------------------------------------------------------------------
# 5.2 Loading the Weaviate Product Collection
# ---------------------------------------------------------------------------

# --- Notebook code cell 88 ---
# Get or create/populate the products collection; the retrieval helpers below
# search and filter this collection.
products_collection = ensure_products_collection(client)

# --- Notebook code cell 89 ---
# Notebook inspection: length/count of objects in the products collection.
len(products_collection)

# ---------------------------------------------------------------------------
# 5.3 Filtering by Metadata
# ---------------------------------------------------------------------------

# --- Notebook code cell 91 ---
# Tool-span helper that cleans common LLM JSON quirks (newlines, single quotes,
# doubled braces) and json.loads the text. Returns a dict, or None after
# printing the parse error when JSONDecodeError occurs.
@tracer.tool
def parse_json_output(llm_output):
    """
    Parses a string output from a language model into a JSON object.

    This function attempts to clean and parse a JSON-formatted string produced by a language model (LLM).
    The input string might contain minor formatting issues, such as unnecessary newlines or single quotes
    instead of double quotes. The function attempts to correct such issues before parsing.

    Parameters:
    - llm_output (str): The string output from the language model that is expected to be in JSON format.

    Returns:
    - dict or None: A dictionary if parsing is successful, or None if the input string cannot be parsed into valid JSON.

    Exception Handling:
    - In case of a JSONDecodeError during parsing, an error message is printed, and the function returns None.
    """
    try:
        # Since the input might be improperly formatted, ensure any single quotes are removed
        llm_output = llm_output.replace("\n", '').replace("'",'').replace("}}", "}").replace("{{", "{")  # Remove any erroneous structures
        
        # Attempt to parse JSON directly provided it is a properly-structured JSON string
        parsed_json = json.loads(llm_output)
        return parsed_json
    except json.JSONDecodeError as e:
        print(f"JSON parsing failed: {e}")
        return None

# Tool-span helper that converts parsed metadata into Weaviate Filter objects.
# Text keys use contains_any(list); price becomes greater_than(min) and
# less_than(max), skipping the 0/"inf" sentinel values that mean unbounded.
# Returns None when there is no parsed metadata to filter on.
@tracer.tool
def get_filter_by_metadata(json_output: dict | None = None):
    """
    Generate a list of Weaviate filters based on a provided metadata dictionary.

    Parameters:
    - json_output (dict) or None: Dictionary containing metadata keys and their values.

    Returns:
    - list[Filter] or None: A list of Weaviate filters, or None if input is None.
    """
    # If the input dictionary is None, return None immediately
    if json_output is None:
        return None

    # Define a tuple of valid keys that are allowed for filtering
    valid_keys = (
        'gender',
        'masterCategory',
        'articleType',
        'baseColour',
        'price',
        'usage',
        'season',
    )

    # Initialize an empty list to store the filters
    filters = []

    # Iterate over each key-value pair in the input dictionary
    for key, value in json_output.items():
        # Skip the key if it is not in the list of valid keys
        if key not in valid_keys:
            continue

        # Special handling for the 'price' key
        if key == 'price':
            # Ensure the value associated with 'price' is a dictionary
            if not isinstance(value, dict):
                continue

            # Extract the minimum and maximum prices from the dictionary
            min_price = value.get('min')
            max_price = value.get('max')

            # Skip if either min_price or max_price is not provided
            if min_price is None or max_price is None:
                continue

            # Skip if min_price is non-positive or max_price is infinity
            if min_price <= 0 or max_price == 'inf':
                continue

            # Add filters for price greater than min_price and less than max_price
            filters.append(Filter.by_property(key).greater_than(min_price))
            filters.append(Filter.by_property(key).less_than(max_price))
        else:
            # For other valid keys, add a filter that checks for any of the provided values
            filters.append(Filter.by_property(key).contains_any(value))

    return filters


# Pipeline helper: query -> metadata JSON text from the LLM -> parsed dict ->
# Weaviate filters. Returns (filters, tokens spent on the metadata LLM call)
# for get_relevant_products_from_query to pass to near_text.
@tracer.tool
def generate_filters_from_query(query):
    # 1) LLM call returning JSON text plus its token usage.
    json_string, total_tokens = generate_metadata_from_query(query)
    # 2) Clean and parse that text into a dict (None on failure).
    json_output = parse_json_output(json_string)
    # 3) Convert the dict into a list of Filter objects (None if no metadata).
    filters = get_filter_by_metadata(json_output)
    return filters, total_tokens

# ---------------------------------------------------------------------------
# Exercise 4
# ---------------------------------------------------------------------------

# --- Notebook code cell 94 ---
# GRADED CELL

# Exercise 4: retrieve up to 20 relevant product objects for a query.
# simplified=True runs only near_text semantic search (no metadata LLM, 0 tool
# tokens). simplified=False first builds metadata filters, searches with
# Filter.all_of, and if fewer than 10 hits come back retries while dropping
# filters in importance order until at least 5 results are returned.
# Returns (results.objects, total tool tokens spent).
def get_relevant_products_from_query(query, simplified = False):
    """
    Retrieve the most relevant products for a given query by applying semantic search and optional filters.

    This function generates metadata filters from the query and uses them to search for products 
    that best match the intended criteria. If `simplified` is True, it performs only a basic semantic 
    search with no filters. If the filtered search returns too few results, it progressively reduces 
    filtering constraints based on the predefined importance of each filter.

    Parameters:
    query (str): The query string used to search for relevant products.
    simplified (bool): If True, only a simple semantic search is performed without any metadata filters.

    Returns:
    list: A list of product objects that are most relevant to the query.
    total_tokens: The number of tokens used in the LLM call. Returns 0 if simplified search is used.
    """
    
    ##############################################
    ######### GRADED PART STARTS HERE ############
    ##############################################
    
    ### START CODE HERE ###
    
    # If simplified, just do a semantic search with 20 objects and return it
    if simplified:
        # Retriever span for the no-filter search; results.objects are Weaviate
        # objects whose .properties the caller later formats into prompt text.
        with tracer.start_as_current_span("get_relevant_products_from_query", openinference_span_kind="retriever") as span:  
            span.set_input({'query':query, 'simplified':simplified})
            
            ### YOUR CODE BELOW ###
            # near_text embeds the query and returns the 20 closest products.
            results = products_collection.query.near_text(query, limit=20)

            # Set the retrieved documents as attributes on the span
            for i, document in enumerate(results.objects): 
                span.set_attribute(f"retrieval.documents.{i}.document.id", str(document.uuid)) 
                span.set_attribute(f"retrieval.documents.{i}.document.metadata", str(document.metadata)) 
                span.set_attribute( 
                    f"retrieval.documents.{i}.document.content", str(document.properties) #@ KEEP
                )  
    
    ### END CODE HERE ###

    ##############################################
    ######### GRADED PART ENDS HERE #############
    ##############################################
            
            span.set_output({"results": results.objects, "total_tokens": 0})
            span.set_status(Status(StatusCode.OK))  
    
            return results.objects, 0  # Total tokens in this case is 0 because there was no LLM call!
    # If not simplified, perform the previous workflow by generating the filters and then doing a semantic search with them
    
    # Non-simplified path: build metadata filters first, then search with them
    # inside a retriever span. The returned objects feed generate_items_context.
    with tracer.start_as_current_span("get_relevant_products_from_query", openinference_span_kind="retriever") as span:  
        span.set_input({'query':query, 'simplified':simplified})
        # Returns (list of Filter or None, tokens used by the metadata LLM call).
        filters, total_tokens = generate_filters_from_query(query)  # Generate filters based on the query

    # Check if there are no applicable filters
        # No usable filters: fall back to plain semantic search, keeping the
        # metadata token count so cost reporting still includes the LLM call.
        if filters is None or len(filters) == 0:
            span.set_attribute("retrieval.filters", '')
            results = products_collection.query.near_text(query, limit=20) 
            # Set the retrieved documents as attributes on the span
            for i, document in enumerate(results.objects): 
                span.set_attribute(f"retrieval.documents.{i}.document.id", str(document.uuid))
                span.set_attribute(f"retrieval.documents.{i}.document.metadata", str(document.metadata)) 
                span.set_attribute( 
                    f"retrieval.documents.{i}.document.content", str(document.properties) 
                )  
            span.set_output({"results": results.objects, "total_tokens": total_tokens})
            span.set_status(Status(StatusCode.OK))  
            return results.objects, total_tokens
    # Query with filters and limit to the top 20 relevant objects
        # Filter.all_of combines all Filter objects with AND for near_text.
        span.set_attribute("retrieval.filters", str(filters))
        results = products_collection.query.near_text(query, filters=Filter.all_of(filters), limit=20)
        span.set_attribute("retrieval.len", len(results.objects))
        # Set the retrieved documents as attributes on the span
        for i, document in enumerate(results.objects): 
            span.set_attribute(f"retrieval.documents.{i}.document.id", str(document.uuid))
            span.set_attribute(f"retrieval.documents.{i}.document.metadata", str(document.metadata)) 
            span.set_attribute( 
                f"retrieval.documents.{i}.document.content", str(document.properties) 
            )
    
        # If the result set contains fewer than 10 products, try reducing filters to broaden the search
        # importance_order lists property names from most to least important.
        # At step i, filtered_filters keeps only filters whose target appears
        # later in the list, dropping one more top constraint each retry.
        importance_order = [ 'baseColour', 'masterCategory', 'usage', 'masterCategory', 'season', 'articleType', 'gender']
        if len(results.objects) < 10:
            # Iterate through the importance order of filters
            for i in range(len(importance_order)):
                with tracer.start_as_current_span(f"refilter_{i}", openinference_span_kind="chain") as refilter_span: 
                    # Create a list of filters that excludes less important ones
                    filtered_filters = [x for x in filters if x.target in importance_order[i+1:]]
                    refilter_span.set_input(str(filtered_filters))
                    
                    results = products_collection.query.near_text(query, filters=Filter.all_of(filtered_filters), limit=20)
                    # Set the retrieved documents as attributes on the span
                    for j, document in enumerate(results.objects): 
                        refilter_span.set_attribute(f"retrieval.documents.{j}.document.id", str(document.uuid))
                        refilter_span.set_attribute(f"retrieval.documents.{j}.document.metadata", str(document.metadata)) 
                        refilter_span.set_attribute( 
                            f"retrieval.documents.{j}.document.content", str(document.properties) 
                        )
                    # If sufficient products have been found, return early
                    if len(results.objects) >= 5:
                        refilter_span.set_output(results.objects)
                        refilter_span.set_status(Status(StatusCode.OK))  
                        span.set_output(results.objects)
                        span.set_status(Status(StatusCode.OK)) 
                        return results.objects, total_tokens
        span.set_output(results.objects)
        span.set_status(Status(StatusCode.OK)) 
        return results.objects, total_tokens  # Return the final set of relevant products

# --- Notebook code cell 95 ---
# Demo query used for both standard and simplified product retrieval.
query = "Give me three T-shirts to use in sunny days"

# --- Notebook code cell 96 ---
# Standard retrieval generates metadata filters first, so total_tokens is the
# token cost of the metadata LLM call.
t, total_tokens = get_relevant_products_from_query(query)

# --- Notebook code cell 97 ---
# Notebook inspection: show tokens spent building the metadata filters.
total_tokens

# --- Notebook code cell 99 ---
# Simplified retrieval skips metadata generation and uses plain semantic search.
t, total_tokens = get_relevant_products_from_query(query, simplified = True)

# --- Notebook code cell 100 ---
# Notebook inspection: simplified path should report 0 tool tokens.
total_tokens

# --- Notebook code cell 102 ---
# Test your solution!
# Grader compares simplified retrieval's 20 product IDs with the answer key.
unittests.test_get_relevant_products_from_query(get_relevant_products_from_query)

# ---------------------------------------------------------------------------
# 5.4 Generating the retrieved items as context
# ---------------------------------------------------------------------------

# --- Notebook code cell 104 ---
# Tool helper: turn Weaviate product result objects into a newline-separated
# text block of product fields (ID, name, category, usage, gender, type,
# color, season, year) that query_on_products puts into the final prompt.
@tracer.tool
def generate_items_context(results):
    """
    Compile detailed product information from a list of result objects into a formatted string.

    Parameters:
    results (list): A list of result objects, each having a `properties` attribute that is a dictionary 
                    containing product attributes such as 'product_id', 'productDisplayName', 
                    'masterCategory', 'usage', 'gender', 'articleType', 'subCategory', 
                    'baseColour', 'season', and 'year'.

    Returns:
    str: A multi-line string where each line contains the formatted details of a single product.
         Each product detail includes the product ID, name, category, usage, gender, type, color, 
         season, and year.
    """
    t = ""  # Initialize an empty string to accumulate product information

    for item in results:  # Iterate through each item in the results list
        item = item.properties  # Access the properties dictionary of the current item

        # Append formatted product details to the output string
        t += (
            f"Product ID: {item['product_id']}. "
            f"Product name: {item['productDisplayName']}. "
            f"Product Category: {item['masterCategory']}. "
            f"Product usage: {item['usage']}. "
            f"Product gender: {item['gender']}. "
            f"Product Type: {item['articleType']}. "
            f"Product Category: {item['subCategory']} "
            f"Product Color: {item['baseColour']}. "
            f"Product Season: {item['season']}. "
            f"Product Year: {item['year']}.\n"
        )

    return t  # Return the complete formatted string with product details

# --- Notebook code cell 105 ---
# Notebook inspection: preview the product context text built from the last
# retrieval result t.
print(generate_items_context(t)[:1000])

# ---------------------------------------------------------------------------
# 5.5 Query on Products
# ---------------------------------------------------------------------------

# --- Notebook code cell 107 ---
# Build the final product-answer prompt. Pipeline: route task nature to pick
# sampling parameters, retrieve relevant products, format them as context, and
# ask the LLM to answer using those products and cite their IDs.
# Returns (kwargs, total_tokens) for the final call; total_tokens accumulates
# routing + metadata costs, not the final answer's own tokens.
@tracer.tool
def query_on_products(query, simplified = False):
    """
    Execute a product query process to generate a response based on the nature of the query.

    Parameters:
    query (str): The input query string that needs to be analyzed and answered using product data.
    task_nature_prompt_function (func): The prompt function to be used to decide the task nature (if creative of technical)
    simplified (bool): If True, does not use LLM to generate metadata for filtering

    Returns:
    dict: A dictionary of keyword arguments (`kwargs`) containing the prompt and additional settings 
          for creating a response, suitable for input to an LLM or other processing system.
    int: Number of tokens used in the process to create the kwargs dictionary

    Outputs:
    str: The content of the generated response from the LLM based on the provided query and product 
         information.
    """
    # Tracks tokens spent in routing and metadata generation; the final answer
    # call's tokens are added by the caller after the LLM call.
    total_tokens = 0
    # Determine if the query is technical or creative in nature
    
    query_label, tokens = decide_task_nature(query, simplified = simplified)
    
    # Sum the tokens used to decide the task nature (creative or technical)
    total_tokens += tokens

    # Obtain necessary parameters based on the query type
    parameters_dict = get_params_for_task(query_label)
    
    # Retrieve products that are relevant to the query
    relevant_products, tokens = get_relevant_products_from_query(query, simplified = simplified)
    
    # Sum the tokens used to get relevant products 
    total_tokens += tokens
     
    # Create a context string from the relevant products
    context = generate_items_context(relevant_products)

    # Construct a prompt including product details and the query. Remember to add the context and the query in the prompt, also, ask the LLM to provide the product ID in the answer
    PROMPT = (
        f"Given the available set of clothing products given by: "
        f"CLOTHING PRODUCTS AVAILABLE:\n{context}\n"
        f"Answer the question that follows.\n"
        f"Never use more than 5 clothing products available below to compose your answer.\n"
        f"Provide the item ID in your answers.\n"
        f"The other information might be provided but not necessarily all of them, pick only the relevant ones for the given query.\n"
        
        f"QUERY: {query}"
    )
    
    # Generate kwargs (parameters dict) for parameterized input to the LLM with , Prompt, role = 'assistant' and **parameters_dict
    # Merging **parameters_dict adds the task-specific temperature/top_p from
    # get_params_for_task on top of the prompt and role settings.
    kwargs = generate_params_dict(PROMPT, role='assistant', **parameters_dict) 

    
    # Hand back final-answer call params plus routing/metadata token cost.
    return kwargs, total_tokens

# ---------------------------------------------------------------------------
# Previous setup with simplified = False
# ---------------------------------------------------------------------------

# --- Notebook code cell 109 ---
# Standard product pipeline: routing + metadata-filtered retrieval build kwargs.
kwargs, total_tokens = query_on_products('Make a wonderful look for a man attending a wedding party happening during night.', simplified = False)

# --- Notebook code cell 110 ---
# Send the assembled kwargs to the LLM and print the answer text.
result = generate_with_single_input(**kwargs)
print(result['choices'][0]['message']['content'])

# --- Notebook code cell 112 ---
# Total query cost = accumulated tool tokens + final answer call tokens.
print(f"Total tokens used in the query is: {total_tokens + result['usage']['total_tokens']}")

# --- Notebook code cell 114 ---
# Simplified product pipeline: no metadata LLM, plain semantic retrieval.
kwargs, total_tokens = query_on_products('Make a wonderful look for a man attending a wedding party happening during night.', simplified = True)

# --- Notebook code cell 115 ---
# Notebook inspection: accumulated routing/retrieval tokens for simplified path.
total_tokens

# --- Notebook code cell 116 ---
# Call the LLM with the simplified kwargs and print the answer.
result = generate_with_single_input(**kwargs)
print(result['choices'][0]['message']['content'])

# --- Notebook code cell 117 ---
# Compare total query cost for the simplified path against the standard one.
print(f"Total tokens used in the query is: {total_tokens + result['usage']['total_tokens']}")

# ---------------------------------------------------------------------------
# 6 - The final function! / 6.1 The function to rule them all
# ---------------------------------------------------------------------------

# --- Notebook code cell 120 ---
# Final orchestrator used by the chatbot. Routes FAQ vs Product, delegates to
# the matching prompt builder (query_on_faq or query_on_products), swaps in the
# stronger answer model, and returns (kwargs, total_tokens) for
# generate_with_single_input. @tracer.tool records it as a tool span.
@tracer.tool
def answer_query(query, model = "meta-llama/Llama-3.3-70B-Instruct-Turbo",simplified=False):
    """
    Processes a user's query to determine its type (FAQ or Product) and executes the appropriate workflow.
    
    Parameters:
    - query (str): The query string provided by the user.
    - model (str): The model that will answer the question. Defaults to meta-llama/Llama-3.3-70B-Instruct-Turbo'
    - simplified (bool): If True, uses a simplified version of the method. Defaults to False.
    
    Returns:
    - dict: A dictionary containing keyword arguments for further processing.
      If the query is neither FAQ nor Product-related, returns a default response dictionary instructing
      the assistant to answer based on existing context.
    """
    # Initialize the total tokens used to zero
    total_tokens = 0
    
    # Determine if the query is FAQ or Product and get the token count for this step
    label, tokens = check_if_faq_or_product(query, simplified=simplified)
    
    # Sum the tokens
    total_tokens += tokens
    
    # If the query is neither FAQ nor Product, return a default response
    # Fallback branch: this path returns just the prompt dict (not a tuple),
    # instructing the assistant to answer from its existing context.
    if label not in ['FAQ', 'Product']:
        return {
            "role": "assistant",
            "prompt": (f"User provided a question that does not fit FAQ or Product-related categories. "
                       f"Answer it based on the context you already have. Query provided by the user: {query}")
        }
    
    # Process the query based on its label
    if label == 'FAQ':
        # Handle FAQ-related queries
        # query_on_faq returns only kwargs; routing tokens are already counted.
        kwargs = query_on_faq(query, simplified=simplified)
    elif label == 'Product':
        try:
            # Handle Product-related queries, with error handling in place
            # query_on_products also returns tokens spent on task routing and
            # metadata filters; add them to the running total.
            kwargs, tokens = query_on_products(query, simplified=simplified)
            # Add the tokens to the total tokens
            total_tokens += tokens
        except Exception:
            # Return an error response if an exception occurs during querying
            return {
                "role": "assistant",
                "prompt": (f"User provided a question that broke the querying system. "
                           f"Instruct them to rephrase it. Answer it based on the context you already have. "
                           f"Query provided by the user: {query}")
            }, total_tokens
    # Set the model to answer the final query - usually a better one         
    # Override the model chosen during routing with the stronger answer model.
    kwargs['model'] = model
    # Return the kwargs and total_tokens for further processing
    return kwargs, total_tokens

# --- Notebook code cell 121 ---
# Standard answer path: full router prompt and metadata-filtered product pipeline.
kwargs, total_tokens = answer_query("Give me three examples of blue t-shirts available on your catalogue.", simplified = False)

# --- Notebook code cell 122 ---
# Execute the final answer LLM call and print the response text.
result = generate_with_single_input(**kwargs)
print(result['choices'][0]['message']['content'])

# --- Notebook code cell 123 ---
# To get the total tokens for the call, we must sum the total_tokens to get the kwargs dictionary + total tokens from the LLM call
# Compare standard total cost: accumulated tool tokens + final answer tokens.
total_tokens +  result['usage']['total_tokens']

# --- Notebook code cell 124 ---
# Same query through the simplified paths for routing and retrieval.
kwargs, total_tokens = answer_query("Give me three examples of blue t-shirts available on your catalogue.", simplified = True)

# --- Notebook code cell 125 ---
# Call the final model with simplified kwargs and print the answer.
result = generate_with_single_input(**kwargs)
print(result['choices'][0]['message']['content'])

# --- Notebook code cell 126 ---
# Compare simplified total cost against the standard run above.
total_tokens +  result['usage']['total_tokens']

# ---------------------------------------------------------------------------
# 7 - The ChatBot
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Exercise 5 - Logging interactions for monitoring and debugging
# ---------------------------------------------------------------------------
# Logging callback passed to ChatBot/ChatWidget. Given one turn's query,
# routing/retrieval kwargs, pre-answer token total, final result dict, and the
# DataFrame, it appends a row with query, answer text, the sum of tool tokens
# plus final-call tokens, and kwargs. Returning None matches the grader.
def generate_log(query, kwargs, total_tokens, result, logging_dataset):
    """Append one query interaction to the logging DataFrame.

    The total_tokens column includes the tokens used while routing/retrieving
    (total_tokens) plus the tokens reported by the final LLM call
    (result["total_tokens"]). Returns None.
    """
    # Use current row count as the next positional index so rows append in order.
    next_index = len(logging_dataset)
    logging_dataset.loc[next_index] = {
        "query": query,
        "result": result["content"],
        "total_tokens": total_tokens + result["total_tokens"],
        "kwargs": kwargs,
    }
    return None


# The course tests log one synthetic interaction.
# Grader checks return None, query logged, and summed token count.
unittests.test_generate_log(generate_log)

# Access logs with chat_widget_standard.chat_bot.logging_dataset


# --- Notebook code cell 128 ---
# Standard chat widget: generator lambda calls answer_query with simplified=False
# (full pipeline); generate_log appends each turn to its logging_dataset.
chat_widget_standard = ChatWidget(generator_function = lambda x: answer_query(x, simplified = False), tracer = tracer, logging_function=generate_log)

# --- Notebook code cell 130 ---
# Print Phoenix UI link so traces from widget conversations can be inspected.
make_url()

# --- Notebook code cell 132 ---
# Simplified chat widget: same UI but lambda forces simplified=True for routing
# and retrieval; it has its own logging_dataset via generate_log.
chat_widget_simplified = ChatWidget(generator_function = lambda x: answer_query(x, simplified = True), tracer = tracer, logging_function=generate_log)

# --- Notebook code cell 133 ---
# Print the Phoenix UI link again.
make_url()
