# Weaviate client classes configure collections and queries; joblib loads the
# saved travel records that will become objects in the collection.
from weaviate.classes.config import Configure, Property, DataType
from weaviate.classes.query import Filter
from typing import List
from tqdm import tqdm
import joblib
import weaviate
import re
from weaviate.util import generate_uuid5
from pprint import pprint
import os

# Study copy: importing flask_app stops here while model downloads are
# disabled, before Weaviate or any model files are downloaded.
import flask_app
from utils import (
    suppress_subprocess_output, 
    generate_with_single_input, 
    print_object_properties
)

# !pip show weaviate-client

# Start an embedded Weaviate instance. The environment_variables enable the
# transformer-based vectorizer and reranker modules, which call the Flask
# inference server at 127.0.0.1:5000 for embeddings and reranking scores.
# ---------------------------------------------------------------------------
# with suppress_subprocess_output():
client = weaviate.connect_to_embedded(
    persistence_data_path="./.collections",
    environment_variables={
        "ENABLE_API_BASED_MODULES": "true", # Enable API based modules 
        "ENABLE_MODULES": 'text2vec-transformers, reranker-transformers', # We will be using a transformer model
        "TRANSFORMERS_INFERENCE_API":"http://127.0.0.1:5000/", # The endpoint the weaviate API will be using to vectorize
        "RERANKER_INFERENCE_API":"http://127.0.0.1:5000/" # The endpoint the weaviate API will be using to rerank
    }
)

# Probe the collection namespace; the print/length lines below are notebook
# inspection cells that show what the API exposes.
client

# Load the sample travel dataset as a list of dicts, one destination per
# object. print_object_properties displays the fields of the first record.
data = joblib.load("data.joblib")
print_object_properties(data[0])

len(data)

# Named vector configuration: the vector is named "vector" and Weaviate builds
# it from the listed text properties (concatenated in this order when vectorizing).
# Passing the inference URL points the text2vec-transformers module at Flask.
vectorizer_config = [
    Configure.NamedVectors.text2vec_transformers(
                name="vector", # This is the name you will need to access the vectors of the objects in your collection
                source_properties=['place', 'state', 'description', 'best_season_to_visit', 'attractions', 'budget'], # which properties should be used to generate a vector, they will be appended to each other when vectorizing
                vectorize_collection_name = False, # This tells the client to not vectorize the collection name. 
                                                   # If True, it will be appended at the beginning of the text to be vectorized
                inference_url="http://127.0.0.1:5000", # Since we are using an API based vectorizer, you need to pass the URL used to make the calls 
                                                       # This was setup in our Flask application
            )]

# Delete the collection in case it exists
if client.collections.exists("example_collection"):
    client.collections.delete("example_collection")
else:
    print("Not exist")

# Remove any collection left from an earlier run so the create call starts
# clean. properties defines the schema: text fields get vectorized/displayed,
# while user_ratings is numeric and last_updated is a date. The reranker
# config enables the transformers reranker for queries that request reranking.
if not client.collections.exists('example_collection'): # Creates only if the collection does not exist
    collection = client.collections.create(
            name='example_collection',
            vectorizer_config=vectorizer_config, # The config we defined before,
            reranker_config=Configure.Reranker.transformers(), # The reranker config

            properties=[  # Define properties
            Property(name="place",vectorize_property_name=True,data_type= DataType.TEXT),
            Property(name="state",vectorize_property_name=True, data_type=DataType.TEXT),
            Property(name="description",vectorize_property_name=True, data_type=DataType.TEXT),
            Property(name="best_season_to_visit",vectorize_property_name=True, data_type=DataType.TEXT),
            Property(name="attractions",vectorize_property_name=True, data_type=DataType.TEXT),
            Property(name="budget",vectorize_property_name=True, data_type=DataType.TEXT),
            Property(name="user_ratings", data_type=DataType.NUMBER),
            Property(name="last_updated", data_type=DataType.DATE),

        ]
        )
else:
    collection = client.collections.get("example_collection")

print(collection)

# A second create attempt shows what happens when the collection already
# exists: Weaviate raises, and the lesson catches and prints the error.
try:
    collection = client.collections.create(
        name='example_collection',

        vectorizer_config=vectorizer_config, # The config we defined before,
    
        properties=[  # Define properties
        Property(name="place",vectorize_property_name=True,data_type= DataType.TEXT),
        Property(name="state",vectorize_property_name=True, data_type=DataType.TEXT),
        Property(name="description",vectorize_property_name=True, data_type=DataType.TEXT),
        Property(name="best_season_to_visit",vectorize_property_name=True, data_type=DataType.TEXT),
        Property(name="attractions",vectorize_property_name=True, data_type=DataType.TEXT),
        Property(name="budget",vectorize_property_name=True, data_type=DataType.TEXT),
        Property(name="user_ratings", data_type=DataType.NUMBER),
        Property(name="last_updated", data_type=DataType.DATE),
                 
    ]
    )
except Exception as e:
    print(e)

# list_all returns a mapping of collection names to their configs; listing the
# keys confirms example_collection is present.
client.collections.list_all().keys()

# Insert the travel records through a fixed-size batch. Each record gets a
# deterministic UUID derived from its contents, and its dict keys must match
# the property names declared in the schema above.
# Set up a batch process with specified fixed size and concurrency
with collection.batch.fixed_size(
    batch_size=1, 
    concurrent_requests=1
) as batch:
    
    # Iterate over a subset of the dataset
    for document in tqdm(data): # tqdm is a library to show progress bars
            # Generate a UUID based on the article_content text for unique identification
            uuid = generate_uuid5(document)

            # Add the object to the batch with properties and UUID. 
            # properties expects a dictionary with the keys being the properties.
            batch.add_object(
                properties=document,
                uuid=uuid,
            )

# len(collection) reports how many objects were stored; dir() shows the
# available collection methods for notebook exploration.
len(collection)

collection.__dir__()

# Fetch objects without a query vector: here a property filter returns at most
# two records whose user_ratings value is at least 3.5. result.objects is the
# list of returned objects, each with .properties and .uuid.
# Here we are fetching 2 objects with a filter by property, filtering by 'user_ratings, only objects with value greater or equal to 3.5'
result = collection.query.fetch_objects(
    limit = 2, 
    filters = Filter.by_property('user_ratings').greater_or_equal(3.5)
)

result

result.objects

obj = result.objects[0]

obj.properties

# Semantic search: near_text embeds the query and ranks objects by vector
# similarity. The search result wraps its objects in .objects; the loop prints
# each destination's properties.
result = collection.query.near_text(query = 'I want suggestions to travel during Winter. I want cheap places.', limit = 4)

# Let's iterate over the result objects and return their properties
for obj in result.objects:
    print_object_properties(obj.properties)

# Add a metadata filter to semantic search: only objects with budget exactly
# "Low" are considered. The limit caps returned objects after filtering.
result = collection.query.near_text(
    query = 'I want suggestions to travel during Winter. I want cheap places.', 
    filters = Filter.by_property('budget').equal('Low'),
    limit = 10)

# Let's iterate over the result objects and return their properties
for obj in result.objects:
    print_object_properties(obj.properties)

# contains_any broadens the filter to either "Low" or "Moderate" budget
# objects while still using semantic ranking for the query.
result = collection.query.near_text(query = 'I want suggestions to travel during Winter. I want cheap places.', 
                                    filters = Filter.by_property('budget').contains_any(['Low','Moderate']),
                                    limit = 4)

# Let's iterate over the result objects and return their properties
for obj in result.objects:
    print_object_properties(obj.properties)

# BM25 is keyword-based ranking rather than vector search. The same budget
# filter narrows the candidate set before ranking the matching terms.
result = collection.query.bm25(
    query = 'I want suggestions to travel during Winter. I want cheap places.', 
    filters = Filter.by_property('budget').contains_any(['Low','Moderate']),
    limit = 4)

# Let's iterate over the result objects and return their properties
for obj in result.objects:
    print_object_properties(obj.properties)

# Hybrid combines BM25 keyword scores and vector similarity. alpha sets the
# blend: values near 0 favor keyword matching and values near 1 favor vectors,
# so 0.3 keeps keyword search dominant while adding semantic signal.
result = collection.query.hybrid(
    query = 'I want suggestions to travel during Winter. I want cheap places.', 
    filters = Filter.by_property('budget').contains_any(['Low','Moderate']),
    alpha = 0.3,
    limit = 4
)

# Let's iterate over the result objects and return their properties
for obj in result.objects:
    print_object_properties(obj.properties)

# Reranking runs a second, cross-encoder model over the top semantic results.
# Rerank(prop="attractions", query="Fun places") asks Weaviate to score each
# candidate's attractions text against the rerank query, then reorder them.
from weaviate.classes.query import Rerank


response = collection.query.near_text(
    query="'I want suggestions to travel during Winter. I want cheap and fun places.'",  
    limit=5,
    rerank=Rerank(
        prop="attractions",                   # The property to rerank on
        query="Fun places"  # If not provided, the original query will be used
    )
)

# The reranked result is stored in response; this loop still iterates over
# result from the previous query, as written in the lesson.
# Let's iterate over the result objects and return their properties
for obj in result.objects:
    print_object_properties(obj.properties)

# Release the embedded Weaviate resources when the script finishes.
# Don't forget to close the client!
client.close()
