# Module 1 Graded Assignment - Introduction to RAG Systems
# Study copy of the DeepLearning.AI *Retrieval Augmented Generation (RAG)*
# programming assignment "Introduction to RAG systems".
#
# The notebook is a Jupyter lab with two GRADED CELLS:
#   1. get_relevant_data(query, top_k)
#   2. format_relevant_data(relevant_data)
# The remaining cells are walkthroughs and an editable prompt cell.
# See README.md for the course links and local adaptations.

# The lesson moves from the raw NEWS_DATA table to index-based lookup, adds
# embedding retrieval, formats retrieved rows into prompt text, and finally
# sends a RAG prompt (and a no-RAG baseline) to the LLM.

# ---------------------------------------------------------------------------
# Study copy: model downloads are disabled to keep this repository light.
# `utils.get_embedding_model()` loads BAAI/bge-base-en-v1.5 to embed queries.
# Remove this guard once that model is available locally or on Hugging Face.
# ---------------------------------------------------------------------------
raise SystemExit(
    "Model loading is disabled in this study copy. "
    "See the comments in 01_introduction_to_rag_systems.py to enable the "
    "BAAI/bge-base-en-v1.5 embedding model."
)

# ---------------------------------------------------------------------------
# 1 - Loading the libraries
# ---------------------------------------------------------------------------
# Import lesson helpers: read_dataframe loads the CSV into row dicts, retrieve
# embeds a query and returns document positions, generate_with_single_input
# calls the Together LLM, display_widget builds the notebook UI, and unittests
# grades the two exercises below.
from utils import (
    display_widget,
    generate_with_single_input,
    pprint,
    read_dataframe,
    retrieve,
)
import unittests

# ---------------------------------------------------------------------------
# 2 - Loading the dataset
# ---------------------------------------------------------------------------
# Load the deduplicated news CSV as a list of row dicts, check the row count,
# and preview two records so the field names used later are visible.
NEWS_DATA = read_dataframe("news_data_dedup.csv")
len(NEWS_DATA)
pprint(NEWS_DATA[9:11])


# ---------------------------------------------------------------------------
# 3.1 - Query news by index
# ---------------------------------------------------------------------------
# query_news converts a list of integer positions into the matching NEWS_DATA
# row dicts. It bridges retrieval helpers that return indices and the prompt
# formatter that needs document fields such as title and description.
def query_news(indices):
    """Retrieve elements from NEWS_DATA using a list of indices."""
    output = [NEWS_DATA[index] for index in indices]
    return output


# Try query_news with hand-picked positions, then run the retrieve helper:
# it embeds "Concerts in North America", returns the single best-matching
# dataset index, and query_news expands that index back into a full row.
indices = [3, 6, 9]
pprint(query_news(indices))

# Let's test the retrieve function from utils.
indices = retrieve("Concerts in North America", top_k=1)
print(indices)

retrieved_documents = query_news(indices)
pprint(retrieved_documents)


# ---------------------------------------------------------------------------
# 3.3 - Get relevant data (GRADED EXERCISE 1)
# ---------------------------------------------------------------------------
# Graded exercise 1 chains the two earlier ideas: retrieve returns the top_k
# closest document positions for the query, and query_news expands those
# positions into full row dicts. The unittest checks that the returned rows
# have the expected GUIDs for a fixed query and top_k.
def get_relevant_data(query: str, top_k: int = 5) -> list[dict]:
    """Retrieve the top relevant news items for a query."""
    ### START CODE HERE ###

    # Retrieve the indices of the top_k relevant items given the query.
    # retrieve takes the query text, embeds it with the shared model, and
    # returns positions into NEWS_DATA ordered best first.
    relevant_indices = retrieve(query=query, top_k=top_k)

    # Obtain the data related to the items using the indices.
    relevant_data = query_news(relevant_indices)

    ### END CODE HERE ###
    return relevant_data


# Demo the exercise with a real query and run its grader.
query = "Greatest storms in the US"
relevant_data = get_relevant_data(query, top_k=1)
pprint(relevant_data)
unittests.test_get_relevant_data(get_relevant_data)


# ---------------------------------------------------------------------------
# 3.4 - Formatting the relevant data (GRADED EXERCISE 2)
# ---------------------------------------------------------------------------
# Graded exercise 2 turns each retrieved row dict into a readable text block
# with Title, Description, Published at, and URL lines, then joins all blocks
# with newlines. The returned string is what the prompt will embed, and the
# unittest checks each of those keywords appears once per document.
def format_relevant_data(relevant_data):
    """Format retrieved documents into a prompt-readable string."""
    ### START CODE HERE ###

    # Create a list to store the formatted documents.
    formatted_documents = []

    # Iterate over each relevant document.
    for document in relevant_data:
        # Required fields: title, description, published date, URL.
        formatted_document = (
            f"Title: {document['title']}, "
            f"Description: {document['description']}, "
            f"Published at: {document['published_at']}\n"
            f"URL: {document['url']}"
        )
        formatted_documents.append(formatted_document)

    ### END CODE HERE ###

    # Join the per-document blocks into one string separated by newlines.
    return "\n".join(formatted_documents)


# Format a small slice of NEWS_DATA directly and run the formatter's grader.
example_data = NEWS_DATA[4:8]
example_data
print(format_relevant_data(example_data))
unittests.test_format_relevant_data(format_relevant_data)


# ---------------------------------------------------------------------------
# 3.5 - Generate the final prompt (EDITABLE CELL)
# ---------------------------------------------------------------------------
# Build the LLM prompt in two modes. With use_rag=False it returns the bare
# query so the model answers without retrieved context. With use_rag=True it
# retrieves top_k rows, formats them, and inserts the text into a prompt that
# tells the model to treat the 2024 news as extra knowledge. A custom prompt
# string may be passed with {query} and {documents} placeholders; the default
# prompt is already an f-string with those values filled in.
def generate_final_prompt(query, top_k=5, use_rag=True, prompt=None):
    """Build either the bare query or the RAG prompt with retrieved news."""
    if not use_rag:
        return query

    # Retrieve documents and turn them into the text block for the prompt.
    relevant_data = get_relevant_data(query, top_k=top_k)
    retrieve_data_formatted = format_relevant_data(relevant_data)

    if prompt is None:
        # Default RAG instruction prompt with the query and retrieved news.
        prompt = (
            "Answer the user query below. There will be provided additional "
            "information for you to compose your answer. The relevant "
            "information provided is from 2024 and it should be added as your "
            "overall knowledge to answer the query, you should not rely only on "
            "this information to answer the query, but add it to your overall "
            "knowledge.\n"
            f"Query: {query}\n"
            f"2024 News: {retrieve_data_formatted}"
        )
    else:
        # Fill the caller's template slots with the query and formatted docs.
        prompt = prompt.format(query=query, documents=retrieve_data_formatted)

    return prompt


# Preview the resulting prompt for a GDP question before calling the LLM.
print(generate_final_prompt("Tell me about the US GDP in the past 3 years."))


# ---------------------------------------------------------------------------
# 3.6 - LLM call
# ---------------------------------------------------------------------------
# llm_call is the complete RAG pipeline: generate_final_prompt builds the text,
# generate_with_single_input sends it to Together's chat endpoint and returns a
# dict with role and content, and the content string is handed back.
def llm_call(query, top_k=5, use_rag=True, prompt=None):
    """Generate a response with or without RAG context."""
    prompt = generate_final_prompt(query, top_k, use_rag, prompt)
    generated_response = generate_with_single_input(prompt)
    return generated_response["content"]


# Run the same query twice: the first call includes retrieved context, the
# second is the no-RAG baseline, so the two answers can be compared.
query = "Tell me about the US GDP in the past 3 years."
print(llm_call(query, use_rag=True))
print(llm_call(query, use_rag=False))

# The course notebook opens an ipywidgets UI here. In a notebook, run:
# display_widget(llm_call)
