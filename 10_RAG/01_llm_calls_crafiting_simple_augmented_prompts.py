# Helpers from utils wrap the LLM endpoint. The single-input variant sends one
# prompt; the multiple-input variant sends a list of role/content messages.
# The proxy helpers supply the endpoint URL and headers for a direct client.
from utils import (
    generate_with_single_input, 
    generate_with_multiple_input,
    get_proxy_url,
    get_proxy_headers,
    get_together_key
)

# Example call: one prompt with the default user role.
# The helper returns a dict with the model's role and generated content.
output = generate_with_single_input(
    prompt="What is the capital of France?"
)

print("Role:", output['role'])
print("Content:", output['content'])

# Example call: a conversation history. The earlier assistant message supplies
# the antecedent for "Who was the captain?" in the final user message.
# generate_with_multiple_input sends these messages in order and returns the
# next assistant message in the same role/content dict shape.
messages = [
    {'role': 'user', 'content': 'Hello, who won the FIFA world cup in 2018?'},
    {'role': 'assistant', 'content': 'France won the 2018 FIFA World Cup.'},
    {'role': 'user', 'content': 'Who was the captain?'}
]

output = generate_with_multiple_input(
    messages=messages,
    max_tokens=100
)

print("Role:", output['role'])
print("Content:", output['content'])

# The same conversation can be sent directly through the OpenAI client.
from openai import OpenAI, DefaultHttpxClient
import httpx

# base_url points at the Together-compatible endpoint (the course proxy by
# default, or Together itself when TOGETHER_BASE_URL is configured).
base_url = get_proxy_url() # If using together endpoint, add it here https://api.together.xyz/

# Custom transport to bypass SSL verification. This is only needed if using our proxy. Otherwise you can ignore it.
transport = httpx.HTTPTransport(local_address="0.0.0.0", verify=False)

# The HTTP client carries that transport plus the proxy Authorization header;
# the OpenAI client below uses it for every request.
http_client = DefaultHttpxClient(transport=transport, headers=get_proxy_headers())

# api_key comes from TOGETHER_API_KEY when the endpoint needs one; the proxy
# ignores it. base_url and http_client route requests to the chosen endpoint.
client = OpenAI(
    api_key = get_together_key(), # Set any as our proxy does not use it. Set the together api key if using the together endpoint.
    base_url=base_url, 
    http_client=http_client, # ssl bypass to make it work via proxy calls, remove it if running with together.ai endpoint 
)

# Send the role-tagged history to the chat completions endpoint.
messages = [
    {'role': 'user', 'content': 'Hello, who won the FIFA world cup in 2018?'},
    {'role': 'assistant', 'content': 'France won the 2018 FIFA World Cup.'},
    {'role': 'user', 'content': 'Who was the captain?'}
]

# The raw response is a ChatCompletion object whose first choice holds the
# assistant message. extra_body passes the model-specific reasoning switch.
response = client.chat.completions.create(messages = messages, model ="Qwen/Qwen3.5-9B", extra_body={
        "reasoning": False
    })

print(response)

# Unwrapping the response gives the same role/content shape as the utils helper.
print(response.choices[0].message.content)

# Sample house records used as the external context for the augmented prompt.
# Each dict is one house whose fields will be rendered as text for the model.
house_data = [
    {
        "address": "123 Maple Street",
        "city": "Springfield",
        "state": "IL",
        "zip": "62701",
        "bedrooms": 3,
        "bathrooms": 2,
        "square_feet": 1500,
        "price": 230000,
        "year_built": 1998
    },
    {
        "address": "456 Elm Avenue",
        "city": "Shelbyville",
        "state": "TN",
        "zip": "37160",
        "bedrooms": 4,
        "bathrooms": 3,
        "square_feet": 2500,
        "price": 320000,
        "year_built": 2005
    }
]

# The first step of augmentation: flatten the house list into a single text
# block. Adjacent f-strings concatenate into one line per house, and the final
# newline keeps houses separated when they are pasted into a prompt.

def house_info_layout(houses):
    # Create an empty string
    layout = ''
    # Iterate over the houses
    for house in houses:
        # For each house, append the information to the string using f-strings
        # The following way using brackets is a good way to make the code readable as in each line you can start a new f-string that will appended to the previous one
        layout += (f"House located at {house['address']}, {house['city']}, {house['state']} {house['zip']} with "
            f"{house['bedrooms']} bedrooms, {house['bathrooms']} bathrooms, "
            f"{house['square_feet']} sq ft area, priced at ${house['price']}, "
            f"built in {house['year_built']}.\n") # Don't forget the new line character at the end!
    return layout

# Check the layout
print(house_info_layout(house_data))

# generate_prompt inserts that rendered house text and the user query into one
# string. The model sees the houses as plain text, not as structured records.
def generate_prompt(query, houses):
    # The code made above is modular enough to accept any list of houses, so you could also choose a subset of the dataset.
    # This might be useful in a more complex context where you want to give only some information to the LLM and not the entire data
    houses_layout = house_info_layout(houses)
    # Create a hard-coded prompt. You can use three double quotes (") in this cases, so you don't need to worry too much about using single or double quotes and breaking the code
    PROMPT = f"""
Use the following houses information to answer users queries.
{houses_layout}
Query: {query}    
             """
    return PROMPT

print(generate_prompt("What is the most expensive house?", houses = house_data))

# Compare two calls with the same question: the first sends only the query, so
# the model has no house facts; the second sends the query inside the rendered
# house context produced by generate_prompt.
query = "What is the most expensive house? And the bigger one?"
# Asking without the augmented prompt, let's pass the role as user
query_without_house_info = generate_with_single_input(prompt = query, role = 'user')
# With house info, given the prompt structuer, let's pass the role as assistant
enhanced_query = generate_prompt(query, houses = house_data)
query_with_house_info = generate_with_single_input(prompt = enhanced_query, role = 'user')

# Without house info
print(query_without_house_info['content'])

# With house info
print(query_with_house_info['content'])




# A leftover sample news record (same shape as the article data used in later
# lessons); it is plain data in this file and is not sent to the model.
[
  {
    "guid": "3ca548fe82c3fcae2c4c0c635d03eb2e",
    "title": "Large tornado seen touching down in Nebraska",
    "description": "Severe and powerful storms have moved across several US states, leaving many experiencing power shortages.",
    "venue": "BBC",
    "url": "https://www.bbc.co.uk/news/world-us-canada-68860070",
    "published_at": "2024-04-26",
    "updated_at": "2024-04-28"
  }
]




