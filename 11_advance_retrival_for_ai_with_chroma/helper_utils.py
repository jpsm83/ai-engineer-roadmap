import chromadb

# Try the older langchain.text_splitter import path first, then fall back to
# the standalone package installed by the pinned requirements.
try:
    from langchain.text_splitter import RecursiveCharacterTextSplitter, SentenceTransformersTokenTextSplitter
except ModuleNotFoundError:
    from langchain_text_splitters import RecursiveCharacterTextSplitter, SentenceTransformersTokenTextSplitter
import numpy as np
from pypdf import PdfReader
from tqdm import tqdm


# Read the PDF, extract text per page, strip it, and drop pages with no text.
# Returns a list of page strings for the chunking step.
def _read_pdf(filename):
    reader = PdfReader(filename)
    
    pdf_texts = [p.extract_text().strip() for p in reader.pages]

    # Filter the empty strings
    pdf_texts = [text for text in pdf_texts if text]
    return pdf_texts


# Chunk the joined page text twice: first into ~1000-character chunks on
# paragraph/line/sentence/word boundaries, then into <=256-token chunks so
# each piece fits the embedding model's token limit. Returns one flat list of
# chunk strings ready to embed.
def _chunk_texts(texts):
    character_splitter = RecursiveCharacterTextSplitter(
        separators=["\n\n", "\n", ". ", " ", ""],
        chunk_size=1000,
        chunk_overlap=0
    )
    character_split_texts = character_splitter.split_text('\n\n'.join(texts))

    token_splitter = SentenceTransformersTokenTextSplitter(chunk_overlap=0, tokens_per_chunk=256)

    token_split_texts = []
    for text in character_split_texts:
        token_split_texts += token_splitter.split_text(text)

    return token_split_texts


# Build a fresh in-memory Chroma collection from the PDF and return it.
# _read_pdf/_chunk_texts produce the chunks; create_collection stores the
# embedding function Chroma will use to embed both added documents and later
# queries (the scripts 02-05 pass a SentenceTransformerEmbeddingFunction).
def load_chroma(filename, collection_name, embedding_function):
    texts = _read_pdf(filename)
    chunks = _chunk_texts(texts)

    chroma_cliet = chromadb.Client()
    chroma_collection = chroma_cliet.create_collection(name=collection_name, embedding_function=embedding_function)

    # One string id per chunk; ids and documents must be the same length.
    ids = [str(i) for i in range(len(chunks))]

    # add() embeds and stores each chunk in the collection.
    chroma_collection.add(ids=ids, documents=chunks)

    return chroma_collection

# Recursively break a string at spaces so lines stay near n_chars wide.
# Returns the wrapped string for nicer terminal printing.
def word_wrap(string, n_chars=72):
    # Wrap a string at the next space after n_chars
    if len(string) < n_chars:
        return string
    else:
        return string[:n_chars].rsplit(' ', 1)[0] + '\n' + word_wrap(string[len(string[:n_chars].rsplit(' ', 1)[0])+1:], n_chars)

   

# Map embeddings into 2D with a fitted UMAP transform for plotting only.
# transform() takes a list and returns a (1, 2) row, so each embedding is fed
# in alone and placed into a row of the (n, 2) output array. Returns that array.
def project_embeddings(embeddings, umap_transform):
    umap_embeddings = np.empty((len(embeddings),2))
    for i, embedding in enumerate(tqdm(embeddings)): 
        umap_embeddings[i] = umap_transform.transform([embedding])
    return umap_embeddings
