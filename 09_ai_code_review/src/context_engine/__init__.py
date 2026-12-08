"""
Context engine for code review.
Handles chunking, embedding, and retrieval of relevant code context.
"""

# Lessons import ContextRetriever, chunk_repository, and embed_chunks
# from this package. Chunk is the dataclass those chunks are.
# The three names in __all__ are the public surface.
from .chunker import chunk_repository, Chunk
from .embedder import embed_chunks
from .retriever import ContextRetriever

__all__ = ['chunk_repository', 'Chunk', 'embed_chunks', 'ContextRetriever']
