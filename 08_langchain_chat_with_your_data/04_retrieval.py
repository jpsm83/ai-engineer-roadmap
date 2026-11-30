import concurrent.futures
import os
import openai
import sys
from typing import Any

import numpy as np
from langchain_chroma import Chroma
from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.retrievers import BaseRetriever
from langchain_core.structured_query import (
    Comparator,
    Comparison,
    Operation,
    Operator,
    StructuredQuery,
    Visitor,
)
from langchain_openai import OpenAIEmbeddings
from langchain_openai import ChatOpenAI
from langchain_classic.retrievers.self_query.base import SelfQueryRetriever
from langchain_classic.chains.query_constructor.base import AttributeInfo
from langchain_classic.retrievers import ContextualCompressionRetriever
from langchain_classic.retrievers.document_compressors import LLMChainExtractor
from langchain_pymupdf4llm import PyMuPDF4LLMLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import ConfigDict
from rich import print

sys.path.append('../..')

from dotenv import load_dotenv, find_dotenv
_ = load_dotenv(find_dotenv()) # read local .env file

openai.api_key  = os.environ['OPENAI_API_KEY']

# ==============================================================
# ===================================== Similarity Search
# ==============================================================

# Open the Chroma index written by the previous lesson. embedding_function
# has to be the same model that built those vectors, or the distances are
# meaningless. The print would be how many chunks are stored.
persist_directory = 'docs/chroma/'

embedding = OpenAIEmbeddings()

vectordb = Chroma(
    persist_directory=persist_directory,
    embedding_function=embedding
)

# print(vectordb._collection.count())

# Three mushroom sentences in a tiny in-memory Chroma, not the lecture index.
# from_texts embeds the strings and stores them. The question matches the
# second sentence almost word for word, and the first by meaning.
# similarity_search returns the nearest k. max_marginal_relevance_search
# still starts from the nearest, then keeps the ones that add new information.
# fetch_k=3 is how many nearest chunks it considers before picking k=2.
texts = [
    """The Amanita phalloides has a large and imposing epigeous (aboveground) fruiting body (basidiocarp).""",
    """A mushroom with a large fruiting body is the Amanita phalloides. Some varieties are all-white.""",
    """A. phalloides, a.k.a Death Cap, is one of the most poisonous of all known mushrooms.""",
]

smalldb = Chroma.from_texts(texts, embedding=embedding)

question = "Tell me about all-white mushrooms with large fruiting bodies"

# print(smalldb.similarity_search(question, k=2))

# print(smalldb.max_marginal_relevance_search(question,k=2, fetch_k=3))

# ==============================================================
# ===================================== Addressing Diversity: Maximum marginal relevance
# ==============================================================

# The question is still the mushroom sentence, now searched in the lecture index,
# so the comparison is the two methods on the same store. docs_ss is plain
# nearest-neighbor, so the top hits can repeat one passage. docs_mmr asks for
# 3 chunks that are relevant and different from each other. The prints would
# be the first 100 characters of the first two hits from each search.
docs_ss = vectordb.similarity_search(question,k=3)

# print(docs_ss[0].page_content[:100])

# print(docs_ss[1].page_content[:100])

docs_mmr = vectordb.max_marginal_relevance_search(question,k=3)

# print(docs_mmr[0].page_content[:100])

# print(docs_mmr[1].page_content[:100])

# ==============================================================
# ===================================== Addressing Specificity: working with metadata
# ==============================================================

# The question names lecture 03. filter keeps only chunks whose metadata
# source is that PDF path, the path the loader stored when the index was built.
# The loop would print metadata for the three hits; each source should be lecture 03.
question = "what did they say about regression in the third lecture?"

docs = vectordb.similarity_search(
    question,
    k=3,
    filter={"source":"docs/cs229_lectures/MachineLearning-Lecture03.pdf"}
)

'''
for d in docs:
    print(d.metadata)
'''

# ==============================================================
# ===================================== Addressing Specificity: working with metadata using self-query retriever
# ==============================================================

# The model writes a structured query. This class turns that filter into the
# dict Chroma expects. The model never sees this class. SelfQueryRetriever
# calls it after the model answers. AND/OR become {"$and": [...]} / {"$or": [...]}.
# A comparison becomes {field: {"$eq": value}}, and the same for the other comparators.
class ChromaTranslator(Visitor):
    """Turn a self-query filter into a Chroma `where` dict."""

    allowed_operators = [Operator.AND, Operator.OR]
    allowed_comparators = [
        Comparator.EQ,
        Comparator.NE,
        Comparator.GT,
        Comparator.GTE,
        Comparator.LT,
        Comparator.LTE,
    ]

    def _format_func(self, func: Operator | Comparator) -> str:
        self._validate_func(func)
        return f"${func.value}"

    def visit_operation(self, operation: Operation) -> dict:
        args = [arg.accept(self) for arg in operation.arguments]
        return {self._format_func(operation.operator): args}

    def visit_comparison(self, comparison: Comparison) -> dict:
        return {
            comparison.attribute: {
                self._format_func(comparison.comparator): comparison.value
            }
        }

    def visit_structured_query(
        self, structured_query: StructuredQuery
    ) -> tuple[str, dict]:
        # The retriever wants two things back: the text to embed, and the filter kwargs.
        # No filter means an empty dict, so the search is similarity only.
        if structured_query.filter is None:
            kwargs: dict = {}
        else:
            kwargs = {"filter": structured_query.filter.accept(self)}
        return structured_query.query, kwargs


# The model reads metadata_field_info and document_content_description, not the store.
# name is the metadata key on the chunks. description lists the legal values,
# including the three lecture paths. type is the field type.
# document_content_description says what the chunk text is, so the model can
# separate a topic ("matlab") from a constraint ("third lecture").
# This question is replaced before the retriever is called.
question = "what did they say about matlab?"

metadata_field_info = [
    AttributeInfo(
        name="source",
        description="The lecture the chunk is from, should be one of `docs/cs229_lectures/MachineLearning-Lecture01.pdf`, `docs/cs229_lectures/MachineLearning-Lecture02.pdf`, or `docs/cs229_lectures/MachineLearning-Lecture03.pdf`",
        type="string",
    ),
    AttributeInfo(
        name="page",
        description="The page from the lecture",
        type="integer",
    ),
]

document_content_description = "Lecture notes"

llm = ChatOpenAI(model="gpt-5-nano")

# from_llm builds a retriever that asks llm to split the question into search
# text plus a metadata filter, then translates that filter with ChromaTranslator
# and runs it against vectordb. verbose=True prints the inferred query and filter.
retriever = SelfQueryRetriever.from_llm(
    llm,
    vectordb,
    document_content_description,
    metadata_field_info,
    structured_query_translator=ChromaTranslator(),
    verbose=True
)

# The question the retriever would actually see. "third lecture" is the
# constraint the model should turn into a source filter. "regression" is
# what gets embedded. invoke is off. The loop would print each hit's metadata.
question = "what did they say about regression in the third lecture?"

'''
docs = retriever.invoke(question)

for d in docs:
    print(d.metadata)
'''

# ==============================================================
# ===================================== Additional tricks: compression
# ==============================================================

# Joins chunks with a dashed line so a compressed result is readable.
# Used only by the commented prints below.
def pretty_print_docs(docs):
    print(f"\n{'-' * 100}\n".join([f"Document {i+1}:\n\n" + d.page_content for i, d in enumerate(docs)]))

# ==============================================================
# ===================================== Wrap our vectorstore
# ==============================================================

# LLMChainExtractor asks the model to keep only the sentences in a chunk that
# bear on the question. ContextualCompressionRetriever runs the base retriever
# first, then that extractor. as_retriever() wraps the lecture index.
# The invoke is off. pretty_print_docs would show the shortened chunks.
compressor = LLMChainExtractor.from_llm(llm)

compression_retriever = ContextualCompressionRetriever(
    base_compressor=compressor,
    base_retriever=vectordb.as_retriever()
)

# compressed_docs = compression_retriever.invoke(question)

# pretty_print_docs(compressed_docs)

# ==============================================================
# ===================================== Combining various techniques
# ==============================================================

# Same compressor. The base retriever is now MMR, so the chunks that get
# compressed are already chosen to be different from each other.
# This assignment replaces the compression_retriever above.
compression_retriever = ContextualCompressionRetriever(
    base_compressor=compressor,
    base_retriever=vectordb.as_retriever(search_type = "mmr")
)

# compressed_docs = compression_retriever.invoke(question)

# pretty_print_docs(compressed_docs)

# ==============================================================
# ===================================== Other types of retrieval
# ==============================================================

# Embeds each string on its own thread and stacks the vectors as rows.
# SVMRetriever.from_texts stores that matrix as index.
def _embed_texts(texts: list[str], embeddings: Embeddings) -> np.ndarray:
    with concurrent.futures.ThreadPoolExecutor() as executor:
        return np.array(list(executor.map(embeddings.embed_query, texts)))


# Ranks chunks without a vector store. from_texts embeds the corpus once.
# _get_relevant_documents treats the query as class 1 and every chunk as class 0,
# fits a linear SVM, and returns the k corpus rows the decision function ranks highest.
class SVMRetriever(BaseRetriever):
    """Rank chunks by fitting a linear SVM that separates the query from the corpus."""

    embeddings: Embeddings
    index: Any = None
    texts: list[str]
    metadatas: list[dict] | None = None
    k: int = 4
    relevancy_threshold: float | None = None

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @classmethod
    def from_texts(
        cls,
        texts: list[str],
        embeddings: Embeddings,
        metadatas: list[dict] | None = None,
        **kwargs: Any,
    ) -> "SVMRetriever":
        return cls(
            embeddings=embeddings,
            index=_embed_texts(texts, embeddings),
            texts=texts,
            metadatas=metadatas,
            **kwargs,
        )

    def _get_relevant_documents(
        self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> list[Document]:
        from sklearn import svm

        # Row 0 is the query vector. The rest are the chunk rows from from_texts.
        # y marks the query as the positive class and every chunk as the negative class.
        query_embeds = np.array(self.embeddings.embed_query(query))
        x = np.concatenate([query_embeds[None, ...], self.index])
        y = np.zeros(x.shape[0])
        y[0] = 1

        # class_weight="balanced" matters because there is one query and many chunks.
        clf = svm.LinearSVC(
            class_weight="balanced", verbose=False, max_iter=10000, tol=1e-6, C=0.1
        )
        clf.fit(x, y)

        # A higher decision_function score means "more like the query."
        similarities = clf.decision_function(x)
        sorted_ix = np.argsort(-similarities)

        # LinearSVC is not deterministic. If the query row is not first, swap it
        # back so the corpus rows stay aligned with `texts`.
        zero_index = np.where(sorted_ix == 0)[0][0]
        if zero_index != 0:
            sorted_ix[0], sorted_ix[zero_index] = sorted_ix[zero_index], sorted_ix[0]

        # Scale scores to 0–1 so relevancy_threshold means the same across queries.
        denominator = np.max(similarities) - np.min(similarities) + 1e-6
        normalized_similarities = (similarities - np.min(similarities)) / denominator

        # Skip row 0, the query. row - 1 lines the remaining rows up with texts.
        top_k_results = []
        for row in sorted_ix[1 : self.k + 1]:
            if (
                self.relevancy_threshold is None
                or normalized_similarities[row] >= self.relevancy_threshold
            ):
                metadata = self.metadatas[row - 1] if self.metadatas else {}
                top_k_results.append(
                    Document(page_content=self.texts[row - 1], metadata=metadata)
                )
        return top_k_results


# Ranks by word overlap, so it never calls an embedding model.
# from_texts fits a TfidfVectorizer on the chunks and stores one Document each.
# The query later goes through that same vectorizer, not through OpenAIEmbeddings.
class TFIDFRetriever(BaseRetriever):
    """Rank chunks by TF-IDF cosine similarity. No embedding model."""

    vectorizer: Any = None
    docs: list[Document]
    tfidf_array: Any = None
    k: int = 4

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @classmethod
    def from_texts(
        cls,
        texts: list[str],
        metadatas: list[dict] | None = None,
        tfidf_params: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> "TFIDFRetriever":
        from sklearn.feature_extraction.text import TfidfVectorizer

        vectorizer = TfidfVectorizer(**(tfidf_params or {}))
        tfidf_array = vectorizer.fit_transform(texts)
        metadatas = metadatas or [{} for _ in texts]
        docs = [Document(page_content=t, metadata=m) for t, m in zip(texts, metadatas)]
        return cls(vectorizer=vectorizer, docs=docs, tfidf_array=tfidf_array, **kwargs)

    def _get_relevant_documents(
        self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> list[Document]:
        from sklearn.metrics.pairwise import cosine_similarity

        # transform uses the vocabulary fit on the chunks. argsort is ascending,
        # so the last k indexes are the best matches, and [::-1] puts the best first.
        query_vec = self.vectorizer.transform([query])
        results = cosine_similarity(self.tfidf_array, query_vec).reshape(-1)
        return [self.docs[i] for i in results.argsort()[-self.k :][::-1]]


# Load PDF
# Lecture 01 only. The pages are joined into one string, so the page metadata
# is dropped. split_text returns strings, which is what from_texts wants.
loader = PyMuPDF4LLMLoader("docs/cs229_lectures/MachineLearning-Lecture01.pdf")

pages = loader.load()

all_page_text=[p.page_content for p in pages]

joined_page_text=" ".join(all_page_text)

#  Split

text_splitter = RecursiveCharacterTextSplitter(chunk_size = 1500,chunk_overlap = 150)

splits = text_splitter.split_text(joined_page_text)

# Retrieve
# Same chunks, two rankers. SVM uses the embedding model. TF-IDF does not.
# invoke is the retriever call. Each print is the top Document for this question.
svm_retriever = SVMRetriever.from_texts(splits,embedding)

tfidf_retriever = TFIDFRetriever.from_texts(splits)

question = "What are major topics for this class?"

docs_svm=svm_retriever.invoke(question)

print(docs_svm[0])


docs_tfidf=tfidf_retriever.invoke(question)

print(docs_tfidf[0])
