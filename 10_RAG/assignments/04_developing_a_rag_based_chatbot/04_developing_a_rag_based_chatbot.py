# Module 4 - Developing a RAG-based Chatbot
# Study copy of the DeepLearning.AI graded assignment
# "Programming Assignment: Developing a RAG-based Chatbot".

# json turns the LLM's metadata text into a dict; joblib loads the saved product and FAQ lists.
# weaviate is the vector database client, tqdm prints upload progress, and the weaviate.classes
# imports name the schema, filter, and stable-UUID helpers used later in this file.
import json
import joblib
import weaviate
from tqdm import tqdm
from weaviate.classes.config import Configure, DataType, Property
from weaviate.classes.query import Filter
from weaviate.util import generate_uuid5

# unittests holds the grader's checks for the graded functions; utils supplies the LLM request
# helpers (generate_params_dict / generate_with_single_input) and the ChatBot/ChatWidget UIs.
import unittests
from utils import (
    ChatBot,
    ChatWidget,
    generate_params_dict,
    generate_with_single_input,
)

# ---------------------------------------------------------------------------
# 2 - Understanding Fashion Forward Hub data schema
# ---------------------------------------------------------------------------

# Lesson arc: this script builds a RAG chatbot from the bottom up. Sections 2-3 classify queries
# and shape prompts; section 4 adds Weaviate retrieval as context; section 5 wires those pieces
# into answer_query and exposes it through a terminal or notebook chat interface.
# Loading products data
# joblib.load restores the pickled list of product dictionaries, one per store item.
PRODUCTS_DATA = joblib.load("dataset/clothes_json.joblib")

# Let's get one example
# Indexing one item reveals the exact field names later stored as Weaviate properties.
PRODUCTS_DATA[0]

# FAQ is the list of question/answer/type dictionaries used as context for FAQ queries.
FAQ = joblib.load("dataset/faq.joblib")

# Get an example
# FAQ[:2] previews the keys ('question', 'answer', 'type') before they are flattened below.
FAQ[:2]

# ---------------------------------------------------------------------------
# 3.1 Deciding if a query is FAQ or product related
# ---------------------------------------------------------------------------

# GRADED CELL

def check_if_faq_or_product(query: str) -> str:
    """
    Determines whether a given instruction prompt is related to a frequently asked question (FAQ) or a product inquiry.

    Parameters:
    - query (str): The instruction or query to be labeled as either FAQ or product-related.

    Returns:
    - str: The label 'FAQ' if the prompt is classified as a frequently asked question, 'Product' if it relates to product information, or
      None if the label is inconclusive.
    """
    ### START CODE HERE ###

    # This function is the chatbot's router: one classification call decides whether the query
    # belongs to the FAQ path, the Product path, or neither (the fallback later in answer_query).
    # Set the hardcoded prompt. Remember to include the query, clear instructions (explicitly tell the LLM to return FAQ or Product)
    # Include examples of question / desired label pairs.
    # The few-shot examples show the boundary between policy/help questions and product questions,
    # and the final line asks for only one of the two labels.

    prompt = f'''Label the following instruction as an FAQ-related query or a product-related query.
Product-related answers are specific to product information or require using product details to answer. Products are clothes from a store. 
An FAQ question addresses common inquiries and provides answers to help users find the information they need.
Examples:
        Is there a refund for incorrectly bought clothes? Label: FAQ
        Tell me about the cheapest T-shirts that you have. Label: Product
        Do you have blue T-shirts under 100 dollars? Label: Product
        I bought a T-shirt and I didn't like it. How can I get a refund? Label: FAQ

Return only one of the two labels: FAQ or Product.
Instruction: {query}'''

    # Get the kwargs dictionary to call the LLM, with PROMPT as prompt, low temperature (0.3 - 0.5)
    # The function call is generate_params_dict, pass the PROMPT and the correct temperature
    # The kwargs dict is only a request description; the call below sends it to the LLM.

    kwargs = generate_params_dict(prompt, temperature = 0.3)

    # Call generate_with_single_input with **kwargs
    # Unpacking **kwargs passes prompt, role, sampling settings, and model into the helper, which
    # returns an OpenAI-style {'role', 'content'} dictionary. response['content'] is the label text.
    response = generate_with_single_input(**kwargs)
    # Get the label by accessing the 'content' key of the response dictionary

    label = response['content']

    ### END CODE HERE ###

    return label


# Demo queries mix FAQ, product, and one creative styling request; each call should print one
# route label so you can see how the classifier handles different phrasings.
queries = ['What is your return policy?',
           'Give me three examples of blue T-shirts you have available.',
           'How can I contact the user support?',
           'Do you have blue Dresses?',
           'Create a look suitable for a wedding party happening during dawn.']

for query in queries:
    response = check_if_faq_or_product(query)
    label = response
    print(f"Query: {query} Label: {label}")

# The grader checks that the function runs, returns a string, and emits a single-word label.
unittests.test_check_if_faq_or_product(check_if_faq_or_product)

# ---------------------------------------------------------------------------
# 3.2 Answering a FAQ question
# ---------------------------------------------------------------------------

# print the structure of the first element
# Each FAQ entry is a dict; flattening the list into one text block lets a single prompt carry
# the whole FAQ without a retrieval step.
FAQ[0]

# generate_faq_layout turns the list of FAQ dicts into one multi-line string where each line
# contains the question, answer, and type separated by newlines.
def generate_faq_layout(faq_dict: list) -> str:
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

# This is the reusable FAQ context block that query_on_faq embeds in every FAQ prompt.
FAQ_LAYOUT = generate_faq_layout(FAQ)
# Print only the start so you can verify the formatting without flooding the output.
print(FAQ_LAYOUT[:1000])

# GRADED CELL

# query_on_faq does not call the LLM itself; it builds and returns the request kwargs for a query
# using the shared FAQ_LAYOUT as context. Its caller below passes those kwargs to the LLM helper.
def query_on_faq(query: str, **kwargs) -> dict:
    """
    Constructs a prompt to query an FAQ system and generates a response.

    Parameters:
    - query (str): The query about which the function seeks to provide an answer from the FAQ.
    - **kwargs: Optional keyword arguments for extra configuration of prompt parameters.

    Returns:
    - str: The response generated from the LLM based on the input query and FAQ layout.

    """
    ### START CODE HERE ###

    # Make the prompt. Don't forget to add the FAQ_LAYOUT and the query in it!
    # The <FAQ> fence contains the whole flattened FAQ; the final Question line is the user query.
    # The prompt asks the model to answer only from that FAQ and not mention the context source.
    prompt = f'''You will be provided with an FAQ for a cloth store. 
    Answer the instruction based on it. You might use more than one question and answer to make your answer. Only answer the question and do not mention that you have access to a FAQ. 
    <FAQ>
    PROVIDED FAQ: {FAQ_LAYOUT}
    </FAQ>
    Question: {query}'''

    # Generate the parameters dict with PROMPT and **kwargs
    # temperature 0.3 keeps FAQ answers mostly repeatable. Note that this rebuilds `kwargs` from
    # the prompt, so extra **kwargs passed by the caller are not forwarded here.

    kwargs = generate_params_dict(prompt, temperature = 0.3)

    ### END CODE HERE ###

    return kwargs

# Demo: get the kwargs for one FAQ question, then send that dict to the LLM helper and print the
# assistant's 'content'. The dict returned by query_on_faq is not yet an answer.
kwargs = query_on_faq("I got my cloth but I didn't like it. How can I return it?")

content = generate_with_single_input(**kwargs)

print(content['content'])

# The grader checks only that query_on_faq runs and returns a dict (its kwargs payload).
unittests.test_query_on_faq(query_on_faq)

# ---------------------------------------------------------------------------
# 3.3 Decide the nature of a product-related question
# ---------------------------------------------------------------------------

# GRADED CELL

# decide_task_nature labels a product query as "creative" or "technical" so
# get_params_for_task can choose sampling settings for it in the next section.
def decide_task_nature(query: str) -> str:
    """
    Determines whether a query is creative or technical.

    This function constructs a prompt for an LLM to decide if a given query requires a creative response,
    such as making suggestions or composing ideas, or a technical response, such as providing product details or prices.

    Parameters:
    - query (str): The query to be evaluated for its nature.

    Returns:
    - str: The label 'creative' if the query requires creative input, or 'technical' if it requires technical information.
    """

    ### START CODE HERE ###

    # Product questions split into creative requests (suggest/combine items) and technical ones
    # (facts, prices, availability). The few-shot examples teach that boundary.
    # Create the prompt. Remember to include the query, examples, and clear instructions (not necessarily in this order!)
    prompt = f'''
Decide if the following query is a query that requires creativity (creating, composing, making new things) or technical (information about products, prices, etc.). Label it as creative or technical.
Examples:
Give me suggestions on a nice look for a nightclub. Label: creative
What are the blue dresses you have available? Label: technical
Give me three T-shirts for summer. Label: technical
Give me a look for attending a wedding party. Label: creative
Query to be analyzed: {query}. Only output one token: the label.'''

    # Generate the kwargs dictionary by passing the PROMPT, setting temperature to 0 and max_tokens to 1
    # temperature 0 makes the classification deterministic and max_tokens 1 limits the answer to
    # the single label token. generate_params_dict returns request kwargs, not a response.
    kwargs = generate_params_dict(prompt, temperature = 0, max_tokens = 1)

    # Generate the response using generate_with_single_input and **kwargs
    # The helper returns {'role', 'content'}; 'content' should be "creative" or "technical".
    response = generate_with_single_input(**kwargs)

    # Get the label
    label = response['content']

    ### END CODE HERE ###

    return label

# Demo queries include both creative styling asks and technical catalogue lookups; printing pairs
# lets you verify the labels before the grader check.
queries = ["Give me two sneakers with vibrant colors.",
           "What are the most expensive clothes you have in your catalogue?",
           "I have a green dress and I like a suggestion on an accessory to match with it.",
           "Give me three trousers with vibrant colors you have in your catalogue.",
           "Create a look for a woman walking in a park on a sunny day. It must be fresh due to hot weather."
           ]

for query in queries:
    label = decide_task_nature(query)
    print(f"Query: {query} Label: {label}")

# The grader checks that decide_task_nature runs without exception and returns a string.
unittests.test_decide_task_nature(decide_task_nature)

# ---------------------------------------------------------------------------
# 3.4 Retrieving the parameters for a given task
# ---------------------------------------------------------------------------

# GRADED CELL

# get_params_for_task maps the label from decide_task_nature to sampling settings. Creative
# answers want variety (higher temperature), technical answers want repeatability (temperature 0),
# and unknown labels fall back to the conservative technical preset.
def get_params_for_task(task: str) -> dict:
    """
    Retrieves specific LLM parameters based on the nature of the task.

    This function returns parameter sets optimized for either creative or technical tasks.
    Creative tasks benefit from higher randomness, while technical tasks require more focus and precision.
    A default parameter set is returned for unrecognized task types.

    Parameters:
    - task (str): The nature of the task ('creative' or 'technical').

    Returns:
    - dict: A dictionary containing 'top_p' and 'temperature' settings appropriate for the task.
    """
    ### START CODE HERE ###
    # Define the parameter sets for technical and creative tasks
    # Both presets carry only top_p and temperature; the branching below selects one dict.
    PARAMETERS_DICT = {
        "creative": {"top_p": 0.5, 'temperature': 1},
        "technical": {'top_p': 0.85, 'temperature': 0},
        "default": {'top_p': 0.85, 'temperature': 0}
    }

    # Return the corresponding parameter set based on task type
    # The default branch catches None or any unexpected label so callers always get a dict.
    if task == 'technical':
        param_dict = PARAMETERS_DICT['technical']
    elif task == 'creative':
        param_dict = PARAMETERS_DICT['creative']
    else:
        # Fallback to a default parameter set for unrecognized task types
        param_dict = PARAMETERS_DICT['default']
    ### END CODE HERE ###

    return param_dict

# Demo one lookup; the dict is later spread into generate_params_dict by query_on_products.
get_params_for_task("technical")

# The grader checks the dict keys and sampling bounds for technical, creative, and an unknown task.
unittests.test_get_params_for_task(get_params_for_task)

# ---------------------------------------------------------------------------
# 4 - Retrieving items based on metadata inferred from a query
# ---------------------------------------------------------------------------

# Section 4 moves from prompt building to retrieval: infer metadata filters from the query,
# fetch matching products from Weaviate, and format them as context for the final answer.
# Let's remember the data structure of a product
# One document shows the property names that metadata filters can reference.
PRODUCTS_DATA[0]

# Run this cell to generate the dictionary with the possible values for each key
# This builds a vocabulary of observed values for categorical fields so the metadata prompt can
# list allowed choices. Fields skipped here are IDs, prices, names, subcategories, or years,
# which are too unique/free-form/numeric to constrain as categorical filter values.
values = {}
for d in PRODUCTS_DATA:
    for key, val in d.items():
        if key in ('product_id', 'price', 'productDisplayName', 'subCategory', 'year'):
            continue
        if key not in values.keys():
            values[key] = set()
        values[key].add(val)

# Example of possible values for the feature 'season'
# values['season'] shows the set of season tokens the LLM is allowed to choose from.
values['season']

# GRADED CELL

# generate_metadata_from_query asks the LLM to translate a shopping query into a JSON metadata
# filter specification; it returns the raw JSON string, which parse_json_output will decode next.
def generate_metadata_from_query(query: str) -> str:
    """
    Generates metadata in JSON format based on a given query to filter clothing items.

    This function constructs a prompt for an LLM to produce a JSON object
    that will guide filtering in a vector database query for clothing items.
    It uses possible values from a predefined set and ensures that only relevant metadata
    is included in the output JSON.

    Parameters:
    - query (str): A description of specific clothing-related needs.

    Returns:
    - str: A JSON string representing metadata with keys such as gender, masterCategory,
      articleType, baseColour, price, usage, and season. Each value in the JSON is a list.
      The price is specified as a dictionary with "min" and "max" keys.
      For unrestricted categories, use ["Any"], and if no price is specified,
      default to {"min": 0, "max": "inf"}.
    """
    ### START CODE HERE ###

    # The prompt embeds the allowed field names, the observed vocabulary {values}, the output shape
    # (lists, except price as a {"min","max"} dict), and one worked example so the model returns
    # JSON only. The query is appended at the end as the text to extract metadata from.
    prompt = f"""Given a user query, extract product metadata and output only JSON.
Possible values by field:
{values}

Instructions:
- Use exactly these keys: "gender", "masterCategory", "articleType", "baseColour", "price", "usage", "season".
- Every value is a list of strings except "price".
- "price" is a dictionary with "min" and "max". If no price is given, use {{"min": 0, "max": "inf"}}.
- Use ["Any"] when a field is not constrained.
- Return valid JSON only, with no extra text.

Example:
{{
    "gender": ["Women"],
    "masterCategory": ["Apparel"],
    "articleType": ["Dresses"],
    "baseColour": ["Blue"],
    "price": {{"min": 0, "max": "inf"}},
    "usage": ["Formal"],
    "season": ["All seasons"]
}}

Query: {query}"""

    # temperature 0.0 favors repeatable formatting and max_tokens 1500 leaves room for the JSON.
    response = generate_with_single_input(
        prompt=prompt, temperature=0.0, max_tokens=1500
    )
    # .get("content") pulls the assistant text out of the response wrapper; the function returns
    # that raw string, not a parsed dict.
    content = response.get("content")

    ### END CODE HERE ###

    return content

# Demo: print the JSON string generated for a price-constrained styling query.
print(generate_metadata_from_query("Create a look for a man that suits a sunny day in the park. I don't want to spend more than 300 dollars on each piece."))

# The grader tries several queries and requires at least one output to be parseable as JSON.
unittests.test_generate_metadata_from_query(generate_metadata_from_query)

# parse_json_output is the other half of the metadata step: it takes the raw LLM text, cleans
# formatting slips, and json.loads it into the dict consumed by get_filter_by_metadata.
def parse_json_output(llm_output: str) -> dict:
    """
    Parses a string output from an LLM into a JSON object.

    This function attempts to clean and parse a JSON-formatted string produced by an LLM.
    The input string might contain minor formatting issues, such as unnecessary newlines or single quotes
    instead of double quotes. The function attempts to correct such issues before parsing.

    Parameters:
    - llm_output (str): The string output from the LLM that is expected to be in JSON format.

    Returns:
    - dict or None: A dictionary if parsing is successful, or None if the input string cannot be parsed into valid JSON.

    Exception Handling:
    - In case of a JSONDecodeError during parsing, an error message is printed, and the function returns None.
    """
    # The cleanup below is a small guard against common LLM formatting slips (newlines, single
    # quotes, doubled braces). If the text is still invalid JSON, the except returns None so the
    # caller can skip metadata filtering instead of crashing.
    try:
        # Since the input might be improperly formatted, ensure any single quotes are removed
        llm_output = llm_output.replace("\n", '').replace("'",'').replace("}}", "}").replace("{{", "{")  # Remove any erroneous structures

        # Attempt to parse JSON directly provided it is a properly-structured JSON string
        # json.loads returns the Python dict (with list values and a price dict) for filtering.
        parsed_json = json.loads(llm_output)
        return parsed_json
    # A decode failure is reported and folded into None rather than raising to the pipeline.
    except json.JSONDecodeError as e:
        print(f"JSON parsing failed: {e}")
        return None

# Demo: run the full metadata chain on a query, producing a raw JSON string then a parsed dict.
json_string = generate_metadata_from_query("Give me three blue dresses suitable for a wedding party, less than 200 dollars and at least 50 dollars")
json_output = parse_json_output(json_string)

# Display the parsed dict that the filter builder will read next.
json_output

# ---------------------------------------------------------------------------
# 4.2 Loading the Weaviate product collection
# ---------------------------------------------------------------------------
# The course notebook imports flask_app and weaviate_server at the top, then
# connects with weaviate.connect_to_local(port=8079, grpc_port=50050).
# Those imports start the inference server and embedded Weaviate. This study
# copy keeps them here so the LLM exercises above can run without downloading
# the BGE models. Importing flask_app stops with an explanatory message while
# model downloads are disabled.

# In the course notebook, importing the next two modules starts the Flask inference server and
# embedded Weaviate before connecting. The study copy note above explains that these imports are
# disabled here; the lines below still document the course connection and schema setup flow.
import flask_app
import weaviate_server

# connect_to_local returns a WeaviateClient pointed at the embedded HTTP port 8079 and gRPC port
# 50050. This handle reaches the "products" collection and later runs filtered near_text queries.
client = weaviate.connect_to_local(port=8079, grpc_port=50050)

# The course environment already contains the "products" collection.
# Locally it is created once from dataset/clothes_json.joblib.
# If the collection is missing (for example on a first local run), create the "products" schema.
# NamedVectors.text2vec_transformers configures the named vector "vector": source_properties are
# the fields embedded for semantic search, inference_url points at the Flask /vectors endpoint,
# and vectorize_collection_name=False keeps the collection name out of the vector text.
if not client.collections.exists("products"):
    products_collection = client.collections.create(
        name="products",
        vectorizer_config=[
            Configure.NamedVectors.text2vec_transformers(
                name="vector",
                source_properties=[
                    "productDisplayName",
                    "masterCategory",
                    "subCategory",
                    "articleType",
                    "baseColour",
                    "gender",
                    "usage",
                    "season",
                ],
                vectorize_collection_name=False,
                inference_url="http://127.0.0.1:5000",
            )
        ],
        # properties declares each stored field and its Weaviate datatype. These names must match
        # the keys in every dict from PRODUCTS_DATA and the property names used by filters later.
        properties=[
            Property(name="gender", data_type=DataType.TEXT),
            Property(name="masterCategory", data_type=DataType.TEXT),
            Property(name="subCategory", data_type=DataType.TEXT),
            Property(name="articleType", data_type=DataType.TEXT),
            Property(name="baseColour", data_type=DataType.TEXT),
            Property(name="season", data_type=DataType.TEXT),
            Property(name="usage", data_type=DataType.TEXT),
            Property(name="productDisplayName", data_type=DataType.TEXT),
            Property(name="year", data_type=DataType.NUMBER),
            Property(name="price", data_type=DataType.NUMBER),
            Property(name="product_id", data_type=DataType.INT),
        ],
    )
    # fixed_size opens a batched writer that groups inserts (64 objects per request, one request
    # at a time). add_object stores one product dict as a Weaviate object; generate_uuid5 derives
    # a stable UUID from the document so re-inserts target the same object.
    with products_collection.batch.fixed_size(batch_size=64, concurrent_requests=1) as batch:
        for document in tqdm(PRODUCTS_DATA):
            batch.add_object(
                properties=document,
                uuid=generate_uuid5(document),
            )

# Fetch the collection handle after the optional creation so both branches use the same object.
products_collection = client.collections.get("products")

# len() asks Weaviate for the object count, confirming the batch upload populated the collection.
len(products_collection)

# ---------------------------------------------------------------------------
# 4.3 Filtering by metadata (NOT GRADED)
# ---------------------------------------------------------------------------

# get_filter_by_metadata converts the parsed metadata dict into a list of Weaviate Filter objects.
# It ignores unknown keys and only emits conditions for meaningful bounds/values; returning an
# empty list means no metadata filters apply. Callers must also handle None input.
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

# generate_filters_from_query chains the metadata helpers: query -> LLM JSON string -> parsed dict
# -> list of Filter objects. Keeping the steps separate lets you inspect the inferred metadata.
def generate_filters_from_query(query: str) -> list:
    json_string = generate_metadata_from_query(query)
    json_output = parse_json_output(json_string)
    filters = get_filter_by_metadata(json_output)
    return filters

# Demo: inspect the filter objects inferred from a sample T-shirt query.
filters = generate_filters_from_query("Give me three T-shirts to use in sunny days")

filters

# get_relevant_products_from_query runs the metadata-filtered near_text search and broadens it if
# too few products match. It returns a list of Weaviate objects (each with .properties), which
# generate_items_context turns into prompt text.
def get_relevant_products_from_query(query: str):
    """
    Retrieve products that are most relevant to a given query by applying filters.

    This function generates filters based on the provided query and uses them to find
    products that closely match the query criteria. If no filters are applicable or if
    the initial search returns a small number of products, the function dynamically reduces
    the filtering constraints based on a predefined order of filter importance.

    Parameters:
    query (str): The query string used to search for relevant products.

    Returns:
    list: A list of product objects that are most relevant to the query. If filters are not effective,
          it adjusts them to ensure a minimum return of products.
    """
    filters = generate_filters_from_query(query)  # Generate filters based on query

    # Check if there are no applicable filters
    if filters is None or len(filters) == 0:
        # Query the collection without filters, using the query text for relevance
        # near_text embeds the query and returns the closest objects; .objects unwraps the response.
        res = products_collection.query.near_text(query, limit=20).objects
        return res

    # Query with filters and limit to top 20 relevant objects
    # Filter.all_of combines the metadata conditions with AND before semantic ranking runs.
    res = products_collection.query.near_text(query, filters=Filter.all_of(filters), limit=20).objects

    # If the result set is fewer than 10 products, try reducing filters to broaden the search
    importance_order = ['baseColour', 'masterCategory', 'usage', 'masterCategory', 'season', 'gender']

    if len(res) < 10:
        # Iterate through the importance order of filters
        # Each pass drops the later/less important filter targets and re-runs near_text, so
        # strict metadata inference does not leave the prompt with too little context.
        for i in range(len(importance_order)):
            # Create a list of filters that excludes less important ones
            filtered_filters = [x for x in filters if x.target not in importance_order[i+1:]]

            # Re-query with the reduced set of filters
            res = products_collection.query.near_text(query, filters=Filter.all_of(filtered_filters), limit=20).objects

            # If sufficient products have been found, return early
            if len(res) >= 5:
                return res
        # If there are no enough results, perform a basic near_text with only the query.
        # This final fallback ignores metadata entirely so the product answer still has context.
        if len(res) < 5:
            res = products_collection.query.near_text(query, limit=20).objects

    return res  # Return the final set of relevant products

# Demo: run retrieval for a T-shirt query and show the first matched object's stored properties
# (the same dict generate_items_context will format).
query = "Give me three T-shirts to use in sunny days"

t = get_relevant_products_from_query("Give me three T-shirts to use in sunny days")

# Check if t is non-empty
if len(t) > 0:
    print(t[0].properties)

# ---------------------------------------------------------------------------
# 4.4 Generating the retrieved items as a context (NOT GRADED)
# ---------------------------------------------------------------------------

# generate_items_context turns the retriever's Weaviate objects into one plain-text catalog block
# for the product prompt. Each line includes product_id so the final LLM answer can cite items.
def generate_items_context(results: list) -> str:
    """
    Compile detailed product information from a list of result objects into a formatted string.

    This function takes a list of results, each containing various product attributes, and constructs
    a human-readable summary for each product. Each product's details, including ID, name, category,
    usage, gender, type, and other characteristics, are concatenated into a string that describes
    all products in the list.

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

# Demo: format the retrieved results from `t`; slicing to 1000 chars previews the catalog block.
print(generate_items_context(t)[:1000])

# ---------------------------------------------------------------------------
# 4.5 Query on products (NOT GRADED)
# ---------------------------------------------------------------------------

# query_on_products is the product RAG pipeline: classify the query's nature, choose matching
# sampling parameters, retrieve and format product context, then build the request kwargs. Like
# query_on_faq it returns kwargs rather than calling the LLM itself.
def query_on_products(query: str) -> dict:
    """
    Execute a product query process to generate a response based on the nature of the query.

    This function analyzes the type of query — whether it is technical or creative — and retrieves
    relevant product information accordingly. It constructs a prompt that includes product details
    and the original query, and then generates parameters for querying an LLM.
    Finally, it generates a response based on the prompt and returns the content of the response.

    Parameters:
    query (str): The input query string that needs to be analyzed and answered using product data.

    Returns:
    dict: A dictionary of keyword arguments (`kwargs`) containing the prompt and additional settings
          for creating a response, suitable for input to an LLM or other processing system.

    Outputs:
    dict: A dictionary with the parameters to call an LLM
    """


    # Determine if the query is technical or creative in nature
    query_label = decide_task_nature(query)

    # Obtain necessary parameters based on the query type
    parameters_dict = get_params_for_task(query_label)

    # Retrieve products that are relevant to the query
    relevant_products = get_relevant_products_from_query(query)

    # Create a context string from the relevant products
    context = generate_items_context(relevant_products)

    # Construct a prompt including product details and the query. Remember to add the context and the query in the prompt, also, ask the LLM to provide the product ID in the answer
    # `context` is the catalog text from retrieval and `query` is the user request; the prompt asks
    # for item IDs and caps the answer at five products when the query doesn't specify a count.
    prompt = (
    f"Given the available set of cloth products, answer the question that follows, providing the item ID in your answers. "
    f"Other information might be provided but not necessarily all of them; pick only the relevant ones for the given query and avoid being too long when describing the items' features. "
    f"If no number of products is mentioned in the query, select at most five to show. "
    f"CLOTH PRODUCTS AVAILABLE: {context} "
    f"QUERY: {query}"
        )

    # Generate kwargs (parameters dict) for parameterized input to the LLM with , Prompt, role = 'assistant' and **parameters_dict
    # **parameters_dict spreads the top_p/temperature chosen from the query's nature into this
    # kwargs dict alongside the prompt and role. The caller below sends it to the LLM.
    kwargs = generate_params_dict(prompt, role='assistant', **parameters_dict)


    return kwargs

# Demo 1: a creative styling request should go through the creative sampling preset and product
# retrieval, then print the assistant answer containing suggested items.
kwargs = query_on_products('Make a wonderful look for a man attending a wedding party happening during night.')

result = generate_with_single_input(**kwargs)
print(result['content'])

# Demo 2: a technical request asking for a count of T-shirts exercises the technical preset path.
kwargs = query_on_products('Give me three T-shirts for sunny days')

result = generate_with_single_input(**kwargs)
print(result['content'])

# ---------------------------------------------------------------------------
# 5 - The final function
# ---------------------------------------------------------------------------

# answer_query is the single entry point the chat UI calls. It routes the query via
# check_if_faq_or_product to the FAQ or product prompt builder, with fallbacks for unknown labels
# and product-pipeline errors. Every path returns a kwargs dict for generate_with_single_input.
def answer_query(query: str) -> dict:
    """
    Determines the type of a given query (FAQ or Product) and executes the appropriate workflow.

    Parameters:
    - query (str): The user's query string.

    Returns:
    - dict: A dictionary of keyword arguments to be used for further processing.
      If the query is neither FAQ nor Product-related, returns a default response dictionary
      instructing the assistant to answer based on existing context.
    """
    label = check_if_faq_or_product(query)
    # Anything other than the two known labels falls back to a generic prompt that lets the chat
    # model answer from prior conversation context instead of running either RAG path.
    if label not in ['FAQ', 'Product']:
        return {
            "role": "assistant",
            "prompt": f"User provided a question that does not fit FAQ or Product related questions. "
                      f"Answer it based on the context you already have so far. Query provided by the user: {query}"
        }
    # FAQ branch uses the flattened FAQ prompt builder.
    if label == 'FAQ':
        kwargs = query_on_faq(query)
    # Product branch runs classification + retrieval; if retrieval or parsing breaks, turn the
    # exception into a prompt asking the model to tell the user to rephrase instead of crashing chat.
    if label == 'Product':
        try:
            kwargs = query_on_products(query)
        except:
            return {
            "role": "assistant",
            "prompt": f"User provided a question that broke the querying system. Instruct them to rephrase it."
                      f"Answer it based on the context you already have so far. Query provided by the user: {query}"
        }

    return kwargs

# Demo: "What are your working hours?" is phrased as an FAQ, so answer_query returns FAQ kwargs;
# generate_with_single_input executes them and prints the model's answer text.
kwargs = answer_query("What are your working hours?")

result = generate_with_single_input(**kwargs)
print(result['content'])

# ---------------------------------------------------------------------------
# 5.2 The chatbot
# ---------------------------------------------------------------------------
# The course notebook opens an ipywidgets ChatWidget, which needs Jupyter.
# A terminal session uses ChatBot with the same generator. Type
# "end conversation" to leave it.

# Detect whether this script is running inside a Jupyter kernel: get_ipython exists there, and a
# non-terminal shell means an ipywidgets UI can be displayed. Outside IPython this import fails or
# returns None, and the terminal ChatBot below is used instead.
try:
    from IPython import get_ipython
    _ipython = get_ipython()
except Exception:
    _ipython = None

# Jupyter/Colab gets the widget UI, which wraps answer_query; a terminal session gets the blocking
# ChatBot loop. Both pass answer_query as the generator_function that converts a user prompt into
# that turn's LLM request kwargs.
if _ipython is not None and _ipython.__class__.__name__ != "TerminalInteractiveShell":
    chat_widget = ChatWidget(generator_function=answer_query)
else:
    ChatBot(answer_query).start_conversation()
