# Silence library warnings, then put the parent of the working directory
# first on the import path. Running this file from its own folder already
# puts that folder on the path, which is what `import src` uses.
# Warning control
import os
import sys
import warnings

warnings.filterwarnings('ignore')

sys.path.insert(0, os.path.abspath('..'))

# pandas and plotly.graph_objects come along from the notebook.
# This file never calls them. The metrics table and both charts live in src.utils.
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from dotenv import find_dotenv, load_dotenv

# The review helpers build the OpenAI client at import time, so the key
# has to be in the environment before those imports. find_dotenv walks up
# from this folder to the repo .env, same as the LangChain lessons.
load_dotenv(find_dotenv())

from src.context_engine import ContextRetriever, chunk_repository, embed_chunks
from src.data.sample_prs import load_all_prs, load_pr
from src.data.toy_repository import get_toy_repository
from src.review_agents.reviewer import review
from src.utils.display import display_metrics_table
from src.utils.evaluation import calculate_metrics_from_results
from src.utils.plotting import plot_context_efficiency, plot_metrics_comparison
from rich import print

# png and the editor default (vscode) are notebook mime renderers, so
# show() raises unless nbformat is installed. This file runs as a script.
pio.renderers.default = 'browser'

# The embedding client inside embed_chunks reads the key when that function
# runs, not at import. This print only checks that the key is present.
if not os.getenv('OPENAI_API_KEY'):
    print('WARNING: OPENAI_API_KEY not set.')
else:
    print('✓ OpenAI API key loaded successfully')

# Section 1: The Repository
# get_toy_repository returns path -> source text. Nothing in that dict is
# imported or executed. The loop only counts lines so the corpus size is
# visible before chunking. Lesson 01 never saw this repo; it used the
# hand-written context string stored on each PR.

repo = get_toy_repository()

print(f'Repository contains {len(repo)} files:')
for file_path in sorted(repo.keys()):
    lines = len(repo[file_path].splitlines())
    print(f'  • {file_path:30s} ({lines:3d} lines)')

total_lines = sum(len(code.splitlines()) for code in repo.values())
print(f'\nTotal: {total_lines} lines of code')

# Section 2: Chunking the Repository
# chunk_repository parses each .py string with ast and returns Chunk
# objects: function, class, method, or test. content is the original
# source slice. The type counts and the first three previews are what
# the next step will embed. A file that fails to parse contributes nothing.

chunks = chunk_repository(repo)
print(f'✓ Created {len(chunks)} chunks\n')

chunk_types = {}
for chunk in chunks:
    chunk_types[chunk.type] = chunk_types.get(chunk.type, 0) + 1

print('Chunk Distribution:')
for chunk_type, count in sorted(chunk_types.items()):
    print(f'  {chunk_type:12s}: {count:2d} chunks')

print('\nSample Chunks:')
for i, chunk in enumerate(chunks[:3]):
    print(f'\n{i + 1}. {chunk.type}: {chunk.name} ({chunk.file_path})')
    preview = chunk.content[:150].replace('\n', ' ')
    print(f'   {preview}...')

# Section 3: Create Embeddings
# embed_chunks sends "type: name" plus the source to the embeddings API.
# Each returned dict keeps the Chunk, the vector, that same text, and
# metadata. The length print is the vector size. create_index consumes
# this list next; it does not re-embed.

print('Creating embeddings...')
embedded_chunks = embed_chunks(chunks)

print(f'✓ Created {len(embedded_chunks)} embeddings')
print(f'\nEmbedding dimension: {len(embedded_chunks[0]["embedding"])}')
print(
    'Sample embedding (first 5 values): '
    f'{embedded_chunks[0]["embedding"][:5]}'
)

# Section 4: Build Vector Index
# ContextRetriever is an in-memory Chroma collection. It is empty until
# create_index. That call stores the vectors already computed above under
# ids chunk_0, chunk_1, and so on. retrieve queries this collection.

retriever = ContextRetriever()
retriever.create_index(embedded_chunks)

print(f'✓ Vector index created with {len(embedded_chunks)} chunks')

# Section 5: Test Retrieval
# One PR, the SQL-injection example, before the full score. The query is
# the title plus the diff. retrieve_for_pr builds that same string later.
# retrieve embeds the query and returns the nearest chunks. distance is
# Chroma's distance, so 1 - distance is the similarity printed here.
# metadata type and name come from the chunk, not from the PR.

pr = load_pr('pr_002_sql_injection')
query = f"{pr['title']}\n\n{pr['diff']}"

print(f"Query: {pr['title']}\n")
results = retriever.retrieve(query, n_results=10)

print('Top Retrieved Chunks:')
for i, result in enumerate(results[:10], 1):
    meta = result['metadata']
    similarity = 1 - result['distance']
    print(
        f"{i:2d}. {meta['type']:8s} {meta['name']:30s} "
        f'(similarity: {similarity:+.3f})'
    )

# Section 6: Context Size Comparison
# full_context is every chunk joined into one string. selective_context
# is retrieve_for_pr with the top 15, the string a reviewer can take
# instead of the whole repo. The prints are the size cut. Both strings
# are reused below: full_context for every PR, selective_context as the
# x position of "Selective" on the efficiency chart.

full_context_chunks = []
for item in embedded_chunks:
    chunk = item['chunk']
    full_context_chunks.append(
        f'# {chunk.type}: {chunk.name} ({chunk.file_path})\n{chunk.content}'
    )

full_context = '\n\n'.join(full_context_chunks)
selective_context = retriever.retrieve_for_pr(pr, n_results=15)

print('Context Sizes:')
print(
    f'  Full Context:      {len(full_context):,} characters '
    f'({len(full_context_chunks)} chunks)'
)
print(
    f'  Selective Context: {len(selective_context):,} characters (15 chunks)'
)
print(
    '  Reduction:         '
    f'{(1 - len(selective_context) / len(full_context)) * 100:.1f}%'
)

# Section 7: Full Evaluation
# Three reviews of every PR, same review() as lesson 01.
# No context passes None for both context and task text.
# Full context passes the same full_context string every time, plus that
# PR's task text. Selective retrieves a fresh top-15 string per PR, so it
# is not the pr_002 string from the previous section.
# Each appended dict is pr_id, the review dict, and expected_issues.
# calculate_metrics_from_results scores those with the shared matcher.
# display_metrics_table prints the three rows. plot_metrics_comparison
# opens the grouped bar chart.

all_prs = load_all_prs()
print(f'Evaluating {len(all_prs)} PRs across three approaches...\n')

results_no_context = []
results_full_context = []
results_selective = []

for i, pr_item in enumerate(all_prs, 1):
    print(f"  {i}/{len(all_prs)}: {pr_item['id']}")
    results_no_context.append({
        'pr_id': pr_item['id'],
        'review': review(pr_item, context=None, task_context=None),
        'expected': pr_item['expected_issues'],
    })
    results_full_context.append({
        'pr_id': pr_item['id'],
        'review': review(
            pr_item,
            context=full_context,
            task_context=pr_item.get('task_context', ''),
        ),
        'expected': pr_item['expected_issues'],
    })
    selective_ctx = retriever.retrieve_for_pr(pr_item, n_results=15)
    results_selective.append({
        'pr_id': pr_item['id'],
        'review': review(
            pr_item,
            context=selective_ctx,
            task_context=pr_item.get('task_context', ''),
        ),
        'expected': pr_item['expected_issues'],
    })

print('\n✓ Evaluation complete')

metrics_no_context = calculate_metrics_from_results(results_no_context)
metrics_full_context = calculate_metrics_from_results(results_full_context)
metrics_selective = calculate_metrics_from_results(results_selective)

display_metrics_table(
    metrics_no_context, metrics_selective, metrics_full_context
)

# Create visual comparison of the three approaches
plot_metrics_comparison(
    metrics_no_context, metrics_selective, metrics_full_context
)

# Section 8: Context Size vs Quality
# The three labels have to match in context_sizes, f1_scores, and labels.
# F1 is the aggregate from the loop above. The Selective and Full sizes
# are the single pr_002 strings from section 6, not the per-PR totals.
# plot_context_efficiency scatters F1 against size in KB and prints
# F1 per KB after the chart.

context_sizes = {
    'No Context': 0,
    'Selective': len(selective_context),
    'Full': len(full_context),
}
f1_scores = {
    'No Context': metrics_no_context['f1'],
    'Selective': metrics_selective['f1'],
    'Full': metrics_full_context['f1'],
}
labels = ['No Context', 'Selective', 'Full']

plot_context_efficiency(context_sizes, f1_scores, labels)
