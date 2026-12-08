"""
AST-based code chunker that extracts functions and classes from Python code.
"""

import ast
from dataclasses import dataclass
from typing import List, Optional


# One piece of code the embedder will turn into a vector.
# content is the original source slice. type is function, class, method,
# or test. file_path and the line numbers travel with it as metadata.
# Lessons never construct a Chunk themselves; chunk_code does.
@dataclass
class Chunk:
    """Represents a chunk of code."""
    content: str
    type: str  # 'function', 'class', 'method', 'test'
    name: str
    file_path: str
    line_start: int
    line_end: int

    def __repr__(self):
        return f"<Chunk {self.type}:{self.name} ({self.file_path}:{self.line_start}-{self.line_end})>"


# Walks one file's syntax tree and appends Chunks. visit does not run the code.
# source_lines is the split original text, so a chunk can be sliced back out
# instead of being regenerated from the tree.
class CodeChunker(ast.NodeVisitor):
    """AST visitor that extracts code chunks."""

    def __init__(self, source_code: str, file_path: str):
        self.source_code = source_code
        self.file_path = file_path
        self.source_lines = source_code.splitlines()
        self.chunks: List[Chunk] = []

    # lineno is 1-based. The slice is 0-based and end_lineno is inclusive,
    # so this is the original text of that node.
    def _get_source_segment(self, node: ast.AST) -> str:
        """Extract source code for a given AST node."""
        if not hasattr(node, 'lineno') or not hasattr(node, 'end_lineno'):
            return ""

        start_line = node.lineno - 1  # Convert to 0-indexed
        end_line = node.end_lineno

        lines = self.source_lines[start_line:end_line]
        return '\n'.join(lines)

    # A name that starts with test_ is type "test". Everything else is
    # "function". Nested defs stay inside this chunk: generic_visit is
    # left commented out below, so they are not recorded on their own.
    def visit_FunctionDef(self, node: ast.FunctionDef):
        """Visit function definitions."""
        chunk_type = 'test' if node.name.startswith('test_') else 'function'

        chunk = Chunk(
            content=self._get_source_segment(node),
            type=chunk_type,
            name=node.name,
            file_path=self.file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno
        )
        self.chunks.append(chunk)

        # Don't visit nested functions for now - could be added later
        # self.generic_visit(node)

    # Same slice as a normal function. Always type "function". There is
    # no test_ check on this path.
    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        """Visit async function definitions."""
        chunk = Chunk(
            content=self._get_source_segment(node),
            type='function',
            name=node.name,
            file_path=self.file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno
        )
        self.chunks.append(chunk)

    # One chunk for the whole class, then generic_visit so each method is
    # also its own chunk. The index therefore holds the class and the methods.
    def visit_ClassDef(self, node: ast.ClassDef):
        """Visit class definitions."""
        chunk = Chunk(
            content=self._get_source_segment(node),
            type='class',
            name=node.name,
            file_path=self.file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno
        )
        self.chunks.append(chunk)

        # Visit methods within the class
        self.generic_visit(node)


# ast.parse builds the tree. CodeChunker.visit walks it. A syntax error
# returns an empty list so one bad file does not stop the repository.
def chunk_code(source_code: str, file_path: str = "unknown.py") -> List[Chunk]:
    """
    Chunk a single Python source file into functions and classes.

    Args:
        source_code: Python source code as string
        file_path: Path to the file (for metadata)

    Returns:
        List of Chunk objects
    """
    try:
        tree = ast.parse(source_code)
        chunker = CodeChunker(source_code, file_path)
        chunker.visit(tree)
        return chunker.chunks
    except SyntaxError:
        # If code can't be parsed, return empty list
        return []


# What the lessons call. repo_files is path -> source, the dict
# get_toy_repository returns. Only keys that end in .py are parsed.
# The flat list of Chunks is what embed_chunks consumes next.
def chunk_repository(repo_files: dict) -> List[Chunk]:
    """
    Chunk an entire repository.

    Args:
        repo_files: Dict mapping file paths to source code strings

    Returns:
        List of all chunks from all files
    """
    all_chunks = []

    for file_path, source_code in repo_files.items():
        if file_path.endswith('.py'):
            chunks = chunk_code(source_code, file_path)
            all_chunks.extend(chunks)

    return all_chunks
