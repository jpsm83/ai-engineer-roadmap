# Module 4 - Exploring LLM Capabilities
# Study copy of the DeepLearning.AI / Weaviate RAG course ungraded lab.

# ---------------------------------------------------------------------------
# 1 - Importing the Libraries
# ---------------------------------------------------------------------------

import json
import random

# Both helpers call the same chat endpoint and return {'role', 'content'}.
# The single-input helper sends one prompt with a role; the multiple-input
# helper sends a full list of role-tagged messages.
from utils import (
    generate_with_single_input, 
    generate_with_multiple_input
)

# ---------------------------------------------------------------------------
# 2 - Recap on generation functions
# ---------------------------------------------------------------------------

# 2.1 `generate_with_single_input` and `generate_with_multiple_input`

# The system message sets the model's behavior; the user message is the task.
# The helper returns the assistant's reply in the same role/content dict shape.
# The output is a dictionary with the role and content from the LLM call:
generate_with_single_input("Explain to me very briefly what is a Cyclotomic Polynomial. No more than 5 sentences.")

system_dict = {"role": 'system', 'content': 'You are a very ironic, but helpful assistant.'}
user_dict = {"role":"user", 'content': "Explain to me very briefly what is a Cyclotomic Polynomial. No more than 5 sentences."}
messages = [system_dict, user_dict]
generate_with_multiple_input(messages)

# Any keyword accepted by generate_with_single_input can be spread from a dict.
# Here sampling parameters (top_p, temperature) and a max_tokens cap are passed.
kwargs = {"prompt": "Write a poem about a flying rabbit.", 'top_p': 0.7, 'temperature': 1.4, 'max_tokens': 100}
generate_with_single_input(**kwargs)

# generate_params_dict does not call the model: it builds the kwargs dict that
# a later helper call unpacks. Defaults leave temperature and top_p as None so
# the caller can omit them or override them per task. It returns that dict.
# 2.2 Generating a kwargs with desired parameters

def generate_params_dict(
    prompt: str, 
    temperature: float = None, 
    role = 'user',
    top_p: float = None,
    max_tokens: int = 500,
    model: str = "Qwen/Qwen3.5-9B"
):
    """
    Call an LLM with different sampling parameters to observe their effects.
    
    Args:
        prompt: The text prompt to send to the model
        temperature: Controls randomness (lower = more deterministic)
        top_p: Controls diversity via nucleus sampling
        max_tokens: Maximum number of tokens to generate
        model: The model to use
        
    Returns:
        The LLM response
    """
    
    # Create the dictionary with the necessary parameters
    kwargs = {"prompt": prompt, 'role':role, "temperature": temperature, "top_p": top_p, "max_tokens": max_tokens, 'model': model} 


    return kwargs


# Build the kwargs dict, inspect it, then unpack it into the LLM helper.
kwargs = generate_params_dict("Solve 2x + 1 = 0.")
print(kwargs)

# Passing it to the LLM
result = generate_with_single_input(**kwargs)
print(result['content'])

# call_llm_with_context is the manual chat loop: it appends the new user
# message to the shared context list, sends the whole list, then appends the
# assistant's reply so the next call sees both sides of the turn. It mutates
# context in place and returns the assistant response dict.
# 2.3 Allowing the LLM to keep a conversation

def call_llm_with_context(prompt: str, context: list,  role: str = 'user', **kwargs):
    """
    Calls a language model with the given prompt and context to generate a response.

    Parameters:
    - prompt (str): The input text prompt provided by the user.
    - role (str): The role of the participant in the conversation, e.g., "user" or "assistant".
    - context (list): A list representing the conversation history, to which the new input is added.
    - **kwargs: Additional keyword arguments for configuring the language model call (e.g., top_k, temperature).

    Returns:
    - response (str): The generated response from the language model based on the provided prompt and context.
    """

    # Append the dictionary {'role': role, 'content': prompt} into the context list
    context.append({'role': role, 'content': prompt})

    # Call the llm with multiple input passing the context list and the **kwargs
    response = generate_with_multiple_input(context, **kwargs)

    # Append the LLM response in the context dict
    context.append(response) 
    
    return response

# Example usage: context starts with a system instruction and an assistant
# greeting. Each call adds one user turn plus the assistant's reply to the same
# list, so the second question can refer back to the first request.
context = [{"role": 'system', 'content': 'You are an ironic but helpful assistant.'}, 
           {'role': 'assistant', 'content': "How can I help you, majesty?"}]
response = call_llm_with_context("Make a 2 sentence poem", role = 'user', context = context)
print(response['content'])

# Let's inspect now the context list. It now includes the prompt and reply.
print(context)

# Now we can keep the conversation. The prompt refers to the earlier poem, so
# the model sees why the context list matters.
response = call_llm_with_context("Now add two more sentences.", context = context)
print(response['content'])

# ---------------------------------------------------------------------------
# 3 - Understanding the Parameters
# ---------------------------------------------------------------------------

# 3.1 Introduction
#
# Greedy decoding is deterministic: the model always selects the most likely
# next token. The parameters below introduce randomness into that process.

# 3.2 Nucleus Sampling - `top_p`

# Three calls with top_p = 0: nucleus sampling keeps only the most likely
# token (top_p close to 0 is near-deterministic), so the responses should be
# very similar. The random max_tokens only prevents service-side caching.
query = "In one sentence, explain to me what is RAG (Retrieval Augmented Generation)."
# Generate three responses
results = [generate_with_single_input(query, top_p = 0, max_tokens = 500 + random.randint(1,200)) for _ in range(3)] # The max_tokens parameter is to bypass the caching system, you may ignore it.
for i,result in enumerate(results):
    print(f"Call number {i+1}:\nResponse: {result['content']}")

# top_p = 0.8 keeps 80% of the probability mass before sampling, so the
# three responses should vary more than the top_p = 0 group above.
# Generate three responses
results = [generate_with_single_input(query, top_p = 0.8, max_tokens = 500 + random.randint(1,200)) for _ in range(3)] # The max_tokens parameter is to bypass the caching system, you may ignore it.
for i,result in enumerate(results):
    print(f"Call number {i+1}:\nResponse: {result['content']}")

# 3.3 Top-k sampling

# top_k = 0 disables top-k truncation, leaving other sampling parameters in
# control; the three calls show the output for that setting.
query = "In one sentence, explain to me what is RAG (Retrieval Augmented Generation)."
# Generate three responses
results = [generate_with_single_input(query, top_k = 0, max_tokens = 500 + random.randint(1,200)) for _ in range(3)]
for i,result in enumerate(results):
    print(f"Call number {i+1}:\nResponse: {result['content']}")

# top_k = 10 limits each next-token choice to the 10 most likely tokens before
# sampling; comparing these answers with the previous group shows its effect.
query = "In one sentence, explain to me what is RAG (Retrieval Augmented Generation)."
# Generate three responses
results = [generate_with_single_input(query, top_k = 10, max_tokens = 500 + random.randint(1, 200)) for _ in range(3)]
for i,result in enumerate(results):
    print(f"Call number {i+1}:\nResponse: {result['content']}")

# 3.4 Temperature

# Temperature scales the token probability distribution: low values make the
# model more predictable, high values flatten it and produce more variety.
# Generate three responses, one at each temperature.
results = [generate_with_single_input(query, temperature = t) for t in [0.3, 1.5, 2.0]]
print(f"Query: {query}")
for i,(result,temperature) in enumerate(zip(results, [0.3,1.5,2.0])):
    print(f"\033[1mCall number {i+1}.\033[0m \033[1mTemperature = {temperature}\033[0m\nResponse: {result['content']}\n\n\n")

# Temperature and top_p interact. Each pair below pairs a temperature with a
# top_p cutoff so the effect of balancing the two controls is visible.
# Generate three responses
query = "Write a small poem about a flying rabbit."
params = ((0.3, 0.8), (1.5, 0.5), (2.0, 0.05))
results = [generate_with_single_input(query, temperature = t, top_p = p) for (t,p) in params]
for i,(result,(temperature, top_p)) in enumerate(zip(results, params)):
    print(f"\033[1mCall number {i+1}.\033[0m \033[1mTemperature = {temperature}\033[0m, \033[1mtop_p = {top_p}\033[0m\nResponse: {result['content']}\n\n\n")

# 3.5 Repetition penalty

# Repetition penalty discourages reusing the same tokens: None means the
# endpoint default, values above 1 penalize repeated tokens more strongly.
# The three calls compare the default with 1.2 and 2.
# Generate three responses
query = "List healthy breakfast options."

results = [generate_with_single_input(query, repetition_penalty = r, max_tokens = 500 + random.randint(1,200)) for r in [None, 1.2, 2]]
print(f"Query: {query}")
for i,(result,repetition_penalty) in enumerate(zip(results, [None, 1.2, 2])):
    print(f"\033[1mCall number {i+1}.\033[0m \033[1mRepetition Penalty = {repetition_penalty}\033[0m\nResponse: {result['content']}\n\n\n")

# ---------------------------------------------------------------------------
# 4 - Bonus: Creating a Simple Chatbot
# ---------------------------------------------------------------------------

def print_response(response):
    """
    Prints a formatted chatbot response with color-coded roles.

    The function uses ANSI escape codes to apply text styles. Each role 
    (either 'assistant' or 'user') is printed in bold, with the 'assistant' 
    role in green and the 'user' role in blue. The content of the response 
    follows the role name.

    Parameters:
        response (dict): A dictionary containing two keys:
                         - 'role': A string that specifies the role of the speaker ('assistant' or 'user').
                         - 'content': A string with the message content to be printed.
    """
    # ANSI escape codes
    BOLD = "\033[1m"
    BLUE = "\033[34m"
    GREEN = "\033[32m"
    RESET = "\033[0m"

    if response['role'] == 'assistant':
        color = GREEN
    if response['role'] == 'user':
        color = BLUE

    s = f"{BOLD}{color}{response['role'].capitalize()}{RESET}: {response['content']}"
    print(s)

# Interactive chat loop using the shared context list. It receives the four
# sampling settings as optional parameters, forwards them to each LLM call,
# and keeps the conversation until the user types STOP. The loop splits the
# process into a manual append of the user prompt and assistant reply, so it is
# the same history pattern as call_llm_with_context with extra bookkeeping.
def chat(temperature = None, 
         top_k = None, 
         top_p = None,
         repetition_penalty = None):
    """
    Runs an interactive chat session between the user and an AI assistant.

    The chat continues in a loop until the user types 'STOP'. The assistant
    starts the conversation with a predefined cheerful prompt. User inputs 
    are processed and contextually responded to by the assistant. Both user 
    and assistant messages are printed with respective roles, and stored
    in context to maintain conversation history.

    Usage:
        Run the function and type your prompts. Type 'STOP' to end the chat.
    """
    # The current turn is passed to call_llm_with_context, which appends the
    # prompt and the reply to context and returns the reply. The two appends
    # below repeat that bookkeeping, so the lesson's live history contains each
    # turn twice; the display lines read the recent entries back out.
    # Start by printing the initial assistant prompt
    print_response(context[-1])
    
    # Continues until the user types 'STOP'
    while True:
        prompt = input()
        if prompt == 'STOP':
            break

        # Generate the response based on the user's prompt and existing context
        response = call_llm_with_context(prompt=prompt, context=context, temperature = temperature, top_k = top_k, top_p = top_p, repetition_penalty = repetition_penalty)

        # Append the user's prompt and the assistant's response to the context
        context.append({"role": "user", "content": prompt})
        context.append(response)

        # Print the most recent user output, followed by the assistant response
        print_response(context[-2])
        print_response(context[-1])

# The shared context starts with a system instruction and a greeting from the
# assistant. chat() reads and appends to this list, and the final call starts
# the interactive session; type STOP to exit it.
# Setting up a list to serve as the context. It will contain a system prompt and an initial assistant prompt.
system_prompt = {"role": "system", 'content': "You're a friendly and funny assistant who always adds a touch of humor when answering questions."}
assistant_prompt = {"role": "assistant", "content": "Hey there, fabulous! Ready to have some fun and get things done? How can this charming assistant help you today?"}
context = [system_prompt, assistant_prompt]


# To run again with different parameters, either write STOP or click the stop button in the Jupyter Lab panel
chat()
