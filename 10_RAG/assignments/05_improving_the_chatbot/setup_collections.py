# Local collection setup for Assignment 5.
# The course environment provides the "Faq" and "products" collections.
# This helper builds them from the bundled datasets the first time the study
# copy runs against a local Weaviate instance.

import joblib
from tqdm import tqdm
from weaviate.classes.config import Configure, DataType, Property
from weaviate.util import generate_uuid5

from utils import FOLDER


# Return the "Faq" collection, creating its schema the first time.
# The name "Faq" and the property names must match what the lesson queries.
def ensure_faq_collection(client):
    # Reuse an existing collection if a previous run already created it.
    if client.collections.exists("Faq"):
        return client.collections.get("Faq")
    # text2vec_transformers stores a named vector ("vector") embedded from the
    # question and answer fields. Weaviate calls the local inference server at
    # port 5000 to turn those properties into vectors.
    return client.collections.create(
        name="Faq",
        vectorizer_config=[
            Configure.NamedVectors.text2vec_transformers(
                name="vector",
                source_properties=["question", "answer"],
                vectorize_collection_name=False,
                inference_url="http://127.0.0.1:5000",
            )
        ],
        # Stored fields returned with each FAQ object and later copied into prompts.
        properties=[
            Property(name="question", data_type=DataType.TEXT),
            Property(name="answer", data_type=DataType.TEXT),
            Property(name="type", data_type=DataType.TEXT),
        ],
    )


# Return the "products" collection, creating the schema and loading the dataset
# the first time. Later lessons query it and filter on these metadata fields.
def ensure_products_collection(client):
    # Reuse the collection if a previous run already built and populated it.
    if client.collections.exists("products"):
        return client.collections.get("products")

    products_data = joblib.load(FOLDER / "dataset" / "clothes_json.joblib")
    # The named vector is embedded from the searchable text properties below;
    # the remaining properties (price, year, product_id) stay metadata-only.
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
        # Schema properties match the product dicts and support metadata filters.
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
    # Batch import: fixed_size collects add_object calls into fixed-size
    # requests, and leaving the with block flushes anything still queued.
    with products_collection.batch.fixed_size(
        batch_size=64, concurrent_requests=1
    ) as batch:
        for document in tqdm(products_data):
            # generate_uuid5 gives each product a deterministic UUID from its data.
            batch.add_object(
                properties=document,
                uuid=generate_uuid5(document),
            )
    return products_collection
