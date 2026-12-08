"""
Context retriever using Chroma vector database.
"""

import os
from typing import List, Optional
import chromadb
from chromadb.config import Settings
from openai import OpenAI


# In-memory search over the embedded chunks. Lessons construct this, call
# create_index once, then retrieve or retrieve_for_pr per pull request.
class ContextRetriever:
    """Retrieves relevant code context using vector similarity search."""

    # chromadb.Client with is_persistent=False keeps the index in memory.
    # It is gone when the process ends. collection stays None until
    # create_index. The OpenAI client here is only for embedding queries,
    # and it reads OPENAI_API_KEY. collection_name is the Chroma name
    # create_index deletes and recreates.
    def __init__(self, collection_name: str = "code_chunks"):
        """Initialize retriever with in-memory Chroma database."""
        self.client = chromadb.Client(Settings(
            anonymized_telemetry=False,
            is_persistent=False
        ))
        self.collection_name = collection_name
        self.collection = None
        self.openai_client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

    # embedded_chunks is the list embed_chunks returned. Each item has
    # embedding, text, and metadata. add() wants four parallel lists.
    # ids are chunk_0, chunk_1, in enumerate order. documents are the
    # text strings, not the Chunk objects. A previous collection with the
    # same name is deleted first so a second call replaces the index.
    def create_index(self, embedded_chunks: List[dict]):
        """
        Create vector index from embedded chunks.

        Args:
            embedded_chunks: List of dicts with 'chunk', 'embedding', 'text', 'metadata'
        """
        # Delete existing collection if it exists
        try:
            self.client.delete_collection(self.collection_name)
        except:
            pass

        # Create new collection
        self.collection = self.client.create_collection(
            name=self.collection_name,
            metadata={"description": "Code chunks for review context"}
        )

        # Add documents to collection
        ids = []
        embeddings = []
        documents = []
        metadatas = []

        for i, item in enumerate(embedded_chunks):
            ids.append(f"chunk_{i}")
            embeddings.append(item['embedding'])
            documents.append(item['text'])
            metadatas.append(item['metadata'])

        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas
        )

    # Embeds the query with text-embedding-3-large. embed_chunks defaults
    # to that same model, which is what the lessons use, so the query
    # vector matches the index. Then Chroma returns the nearest rows.
    # query() takes a list of embeddings and wraps each result list in
    # one more list, so the hits for this single query are results['ids'][0].
    # distance is set when Chroma returns distances. where=filter_dict is
    # an optional metadata filter. The lessons pass None.
    # Each returned dict has content, metadata, and distance.
    def retrieve(
        self,
        query: str,
        n_results: int = 5,
        filter_dict: Optional[dict] = None
    ) -> List[dict]:
        """
        Retrieve relevant chunks for a query.

        Args:
            query: Search query (e.g., PR title + diff)
            n_results: Number of results to return
            filter_dict: Optional metadata filter

        Returns:
            List of dicts with 'content', 'metadata', 'distance'
        """
        if self.collection is None:
            raise ValueError("Index not created. Call create_index() first.")

        # Embed the query
        response = self.openai_client.embeddings.create(
            model="text-embedding-3-large",
            input=query
        )
        query_embedding = response.data[0].embedding

        # Search
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=filter_dict
        )

        # Format results
        retrieved = []
        for i in range(len(results['ids'][0])):
            retrieved.append({
                'content': results['documents'][0][i],
                'metadata': results['metadatas'][0][i],
                'distance': results['distances'][0][i] if 'distances' in results else None
            })

        return retrieved

    # What the review lessons pass as context. The query is the PR title
    # plus the diff, the same string lesson 02 builds by hand.
    # The stored text starts with "type: name" and a blank line. This
    # drops that header and joins the code into one string. review()
    # receives that string. It does not receive the distance.
    def retrieve_for_pr(
        self,
        pr: dict,
        n_results: int = 5
    ) -> str:
        """
        Retrieve context for a PR and format as a string.

        Args:
            pr: PR dict with 'title' and 'diff'
            n_results: Number of chunks to retrieve

        Returns:
            Formatted context string
        """
        # Build query from PR
        query = f"{pr['title']}\n\n{pr['diff']}"

        # Retrieve relevant chunks
        results = self.retrieve(query, n_results)

        # Format as context string
        context_parts = []
        for result in results:
            chunk_type = result['metadata']['type']
            chunk_name = result['metadata']['name']
            content = result['content']

            # Extract just the code part (after the "type: name" header)
            if '\n\n' in content:
                code = content.split('\n\n', 1)[1]
            else:
                code = content

            context_parts.append(f"# {chunk_type}: {chunk_name}\n{code}")

        return '\n\n'.join(context_parts)
