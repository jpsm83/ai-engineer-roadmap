from pathlib import Path

from dotenv import load_dotenv, find_dotenv
from langchain_core.documents import Document
from langchain_pymupdf4llm import PyMuPDF4LLMLoader
from langchain_text_splitters import (
    CharacterTextSplitter,
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
    TokenTextSplitter,
)
from openai import OpenAI

# Load OPENAI_API_KEY from a local .env file.
# The client below reads that key; this lesson does not call the API.
_ = load_dotenv(find_dotenv())  # read local .env file
client = OpenAI()

# Two splitters with the same tiny budget, so the cuts are easy to see.
# chunk_size is the target length in characters. chunk_overlap is how many
# characters repeat at the start of the next chunk, so a fact on the cut survives.
# With no separators argument, the recursive splitter tries ["\n\n", "\n", " ", ""]
# in that order. The character splitter uses one separator, a blank line ("\n\n").
chunk_size =26
chunk_overlap = 4

r_splitter = RecursiveCharacterTextSplitter(
    chunk_size=chunk_size,
    chunk_overlap=chunk_overlap
)

c_splitter = CharacterTextSplitter(
    chunk_size=chunk_size,
    chunk_overlap=chunk_overlap
)

# text1 is 26 characters, so it fits in one chunk.
# text2 is longer than chunk_size, so the recursive splitter cuts it and overlaps the edge.
# split_text returns a list of strings. Nothing is printed; a notebook would show that list.
text1 = 'abcdefghijklmnopqrstuvwxyz'

r_splitter.split_text(text1)

text2 = 'abcdefghijklmnopqrstuvwxyzabcdefg'

r_splitter.split_text(text2)

# The same letters, now with spaces. The recursive splitter can break on those spaces.
# The character splitter still looks for a blank line, which this string does not
# have, so it comes back as one chunk even though it is past chunk_size.
text3 = "a b c d e f g h i j k l m n o p q r s t u v w x y z"

r_splitter.split_text(text3)

c_splitter.split_text(text3)

# This replaces the character splitter above. separator=' ' makes it cut on spaces,
# so split_text now returns the letters as separate pieces, with the overlap.
c_splitter = CharacterTextSplitter(
    chunk_size=chunk_size,
    chunk_overlap=chunk_overlap,
    separator = ' '
)

c_splitter.split_text(text3)

# Recursive splitting details
# A short essay whose structure is the point: blank lines, newlines, periods, and spaces.
# len is the character count the splitters below measure against.
some_text = """When writing documents, writers will use document structure to group content. \
This can convey to the reader, which idea's are related. For example, closely related ideas \
are in sentances. Similar ideas are in paragraphs. Paragraphs form a document. \n\n  \
Paragraphs are often delimited with a carriage return or two carriage returns. \
Carriage returns are the "backslash n" you see embedded in this string. \
Sentences have a period at the end, but also, have a space.\
and words are separated by space."""

len(some_text)

# Same 450-character budget, no overlap. The character splitter cuts only on spaces,
# so a piece can stop mid-sentence. The recursive splitter tries separators in order:
# blank line, newline, space, then one character at a time. The second split_text
# should prefer the paragraph breaks.
c_splitter = CharacterTextSplitter(
    chunk_size=450,
    chunk_overlap=0,
    separator = ' '
)

r_splitter = RecursiveCharacterTextSplitter(
    chunk_size=450,
    chunk_overlap=0, 
    separators=["\n\n", "\n", " ", ""]
)

c_splitter.split_text(some_text)

r_splitter.split_text(some_text)

# Smaller chunks, and a sentence separator added as a regex.
# "\. " matches the period and the space. The separator is kept, and it is
# attached to the start of the next chunk, so the period leaves the sentence
# it ended. is_separator_regex=True is what makes that string a pattern.
r_splitter = RecursiveCharacterTextSplitter(
    chunk_size=150,
    chunk_overlap=0,
    separators=["\n\n", "\n", r"\. ", " ", ""],
    is_separator_regex=True,
)

r_splitter.split_text(some_text)

# Same budget. The sentence separator is now a lookbehind, "(?<=\. )".
# It matches the position after ". " and does not move the period, so the
# period stays on the sentence it ended.
r_splitter = RecursiveCharacterTextSplitter(
    chunk_size=150,
    chunk_overlap=0,
    separators=["\n\n", "\n", r"(?<=\. )", " ", ""],
    is_separator_regex=True,
)

r_splitter.split_text(some_text)

# Lecture 01 again, one Document per page, as in the loading lesson.
loader = PyMuPDF4LLMLoader("docs/cs229_lectures/MachineLearning-Lecture01.pdf")

pages = loader.load()

# A character splitter sized for real pages: cut on newlines, about 1000
# characters, 150 of overlap. length_function=len is that character count.
# split_documents returns Documents and copies each page's metadata onto its chunks.
text_splitter = CharacterTextSplitter(
    separator="\n",
    chunk_size=1000,
    chunk_overlap=150,
    length_function=len
)

docs = text_splitter.split_documents(pages)

len(docs)

len(pages)

# The Notion export: one Document per Markdown file, file path in metadata.
# The same splitter runs on those files. The two lens compare file count to chunk count.
notion_db = [
    Document(
        page_content=path.read_text(encoding="utf-8"),
        metadata={"source": str(path)},
    )
    for path in Path("docs/Notion_DB").glob("**/*.md")
]

docs = text_splitter.split_documents(notion_db)

len(notion_db)

len(docs)

# Token splitting
# TokenTextSplitter counts tokens, not characters. chunk_size=1 is one token
# per piece. split_text on this short string is the cut a notebook would show.
text_splitter = TokenTextSplitter(chunk_size=1, chunk_overlap=0)

text1 = "foo bar bazzyfoo"

text_splitter.split_text(text1)

# Rebuilt at 10 tokens per chunk, then applied to the PDF pages.
# docs[0] is the first chunk. pages[0].metadata is the page metadata that
# split_documents copied onto the chunks. A notebook would display both.
text_splitter = TokenTextSplitter(chunk_size=10, chunk_overlap=0)

docs = text_splitter.split_documents(pages)

docs[0]

pages[0].metadata

# Context aware splitting
# MarkdownHeaderTextSplitter cuts on headings instead of length.
# headers_to_split_on pairs a heading marker with the metadata key that stores
# that heading's text. The chunk body is the section under the heading.
markdown_document = """# Title\n\n \
## Chapter 1\n\n \
Hi this is Jim\n\n Hi this is Joe\n\n \
### Section \n\n \
Hi this is Lance \n\n 
## Chapter 2\n\n \
Hi this is Molly"""

headers_to_split_on = [
    ("#", "Header 1"),
    ("##", "Header 2"),
    ("###", "Header 3"),
]

markdown_splitter = MarkdownHeaderTextSplitter(
    headers_to_split_on=headers_to_split_on
)

md_header_splits = markdown_splitter.split_text(markdown_document)

# The title block, then chapter 1. Each item is a Document with the heading path in metadata.
md_header_splits[0]

md_header_splits[1]

# Same idea on the Notion export. The files are joined into one markdown string,
# then split on H1 and H2 only. Header 3 from the toy example is gone, so a
# ### heading stays inside its parent section. md_header_splits[0] is the first section.
docs = [
    Document(
        page_content=path.read_text(encoding="utf-8"),
        metadata={"source": str(path)},
    )
    for path in Path("docs/Notion_DB").glob("**/*.md")
]

txt = ' '.join([d.page_content for d in docs])

headers_to_split_on = [
    ("#", "Header 1"),
    ("##", "Header 2"),
]

markdown_splitter = MarkdownHeaderTextSplitter(
    headers_to_split_on=headers_to_split_on
)

md_header_splits = markdown_splitter.split_text(txt)

md_header_splits[0]
