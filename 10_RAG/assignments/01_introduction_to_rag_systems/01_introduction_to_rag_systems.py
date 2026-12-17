# Module 1 Graded Assignment - Introduction to RAG Systems
# Study copy of the DeepLearning.AI *Retrieval Augmented Generation (RAG)*
# programming assignment "Introduction to RAG systems".
#
# The notebook is a Jupyter lab with two GRADED CELLS:
#   1. get_relevant_data(query, top_k)
#   2. format_relevant_data(relevant_data)
# The remaining cells are walkthroughs and an editable prompt cell.
# See README.md for the course links and local adaptations.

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
NEWS_DATA = read_dataframe("news_data_dedup.csv")
len(NEWS_DATA)
pprint(NEWS_DATA[9:11])


# ---------------------------------------------------------------------------
# 3.1 - Query news by index
# ---------------------------------------------------------------------------
def query_news(indices):
    """Retrieve elements from NEWS_DATA using a list of indices."""
    output = [NEWS_DATA[index] for index in indices]
    return output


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
def get_relevant_data(query: str, top_k: int = 5) -> list[dict]:
    """Retrieve the top relevant news items for a query."""
    ### START CODE HERE ###

    # Retrieve the indices of the top_k relevant items given the query.
    relevant_indices = retrieve(query=query, top_k=top_k)

    # Obtain the data related to the items using the indices.
    relevant_data = query_news(relevant_indices)

    ### END CODE HERE ###
    return relevant_data


query = "Greatest storms in the US"
relevant_data = get_relevant_data(query, top_k=1)
pprint(relevant_data)
unittests.test_get_relevant_data(get_relevant_data)


# ---------------------------------------------------------------------------
# 3.4 - Formatting the relevant data (GRADED EXERCISE 2)
# ---------------------------------------------------------------------------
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

    return "\n".join(formatted_documents)


example_data = NEWS_DATA[4:8]
example_data
print(format_relevant_data(example_data))
unittests.test_format_relevant_data(format_relevant_data)


# ---------------------------------------------------------------------------
# 3.5 - Generate the final prompt (EDITABLE CELL)
# ---------------------------------------------------------------------------
def generate_final_prompt(query, top_k=5, use_rag=True, prompt=None):
    """Build either the bare query or the RAG prompt with retrieved news."""
    if not use_rag:
        return query

    relevant_data = get_relevant_data(query, top_k=top_k)
    retrieve_data_formatted = format_relevant_data(relevant_data)

    if prompt is None:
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
        prompt = prompt.format(query=query, documents=retrieve_data_formatted)

    return prompt


print(generate_final_prompt("Tell me about the US GDP in the past 3 years."))


# ---------------------------------------------------------------------------
# 3.6 - LLM call
# ---------------------------------------------------------------------------
def llm_call(query, top_k=5, use_rag=True, prompt=None):
    """Generate a response with or without RAG context."""
    prompt = generate_final_prompt(query, top_k, use_rag, prompt)
    generated_response = generate_with_single_input(prompt)
    return generated_response["content"]


query = "Tell me about the US GDP in the past 3 years."
print(llm_call(query, use_rag=True))
print(llm_call(query, use_rag=False))

# The course notebook opens an ipywidgets UI here. In a notebook, run:
# display_widget(llm_call)
