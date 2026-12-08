# Silence library warnings, then put the parent of the working directory
# first on the import path. Running this file from its own folder already
# puts that folder on the path, which is what `import src` uses.
# Warning control
import os
import sys
import warnings

warnings.filterwarnings('ignore')

sys.path.insert(0, os.path.abspath('..'))

import pandas as pd
import plotly.io as pio
from dotenv import find_dotenv, load_dotenv

# The review helpers build the OpenAI client at import time, so the key
# has to be in the environment before those imports. find_dotenv walks up
# from this folder to the repo .env, same as the LangChain lessons.
load_dotenv(find_dotenv())

from src.context_engine import ContextRetriever, chunk_repository, embed_chunks
from src.data.sample_prs import load_all_prs
from src.data.toy_repository import get_toy_repository
from src.helpers.evaluation_helpers import (
    build_per_pr_table,
    calculate_metrics,
    evaluate_general_and_ensemble,
    print_per_pr_summary,
)
from src.helpers.plotting_helpers import plot_general_vs_ensemble
from src.review_agents.reviewer import DEFAULT_REVIEW_PROMPT
from src.review_agents.specialized import (
    PATTERN_AGENT_PROMPT,
    SECURITY_AGENT_PROMPT,
)
from src.utils.display import print_table
from rich import print

# png and the editor default (vscode) are notebook mime renderers, so
# show() raises unless nbformat is installed. This file runs as a script.
pio.renderers.default = 'browser'

# reviewer and specialized construct their OpenAI clients at import, which
# is why the key was loaded above. This print only checks that it is set.
if not os.getenv('OPENAI_API_KEY'):
    print('WARNING: OPENAI_API_KEY not set.')
else:
    print('✓ OpenAI API key loaded successfully')

# Section 1: Setup Context Engine
# Same three steps as lesson 02: chunk the toy repo, embed the chunks,
# store the vectors in an in-memory Chroma index. The retriever is reused
# for every PR below so both agents see context from the same index.

print('Building context engine...')
repo = get_toy_repository()
chunks = chunk_repository(repo)
embedded_chunks = embed_chunks(chunks)

retriever = ContextRetriever()
retriever.create_index(embedded_chunks)

print(f'\n✓ Context engine ready with {len(embedded_chunks)} chunks indexed')

# Section 2: The Ensemble Architecture
# Three prompt strings, not three calls. DEFAULT_REVIEW_PROMPT is the
# general reviewer from lesson 01. SECURITY_AGENT_PROMPT and
# PATTERN_AGENT_PROMPT are the specialists. The prints are character
# counts only. Each template is filled later with title, diff, task, and
# context, and the model is asked to answer in ISSUE / SEVERITY lines.

print('Agent Prompts:')
print(f'  General Agent:  {len(DEFAULT_REVIEW_PROMPT):,} characters')
print(
    f'  Security Agent: {len(SECURITY_AGENT_PROMPT):,} characters '
    '(detailed OWASP guidance)'
)
print(
    f'  Pattern Agent:  {len(PATTERN_AGENT_PROMPT):,} characters '
    '(pattern enforcement rules)'
)
print('\nSpecialized agents have 4x longer prompts with domain-specific expertise')

# Section 3: Full Evaluation Across All PRs
# evaluate_general_and_ensemble retrieves the top 15 chunks once per PR,
# then calls review() and review_ensemble() with that same string and the
# PR's task text. Two lists come back. Each item is pr_id, the review
# dict, and expected_issues. The comparison below is about the agent,
# not about different context.

all_prs = load_all_prs()
print(f'Loaded {len(all_prs)} PRs for evaluation\n')
print(
    'Evaluating General vs Ensemble across all PRs '
    '(this takes a few minutes)...\n'
)

results_general, results_ensemble = evaluate_general_and_ensemble(
    all_prs, retriever
)

print('\n' + '=' * 80)
print('EVALUATION COMPLETE')
print('=' * 80)

# Section 4: Metrics Comparison
# calculate_metrics here is the helpers version. It scores each review's
# findings against expected_issues and returns precision, recall, and F1.
# The DataFrame formats those as percents. The three deltas are ensemble
# minus general. The chart lists are in the same order as metrics_names.

# Calculate metrics
metrics_general = calculate_metrics(results_general)
metrics_ensemble = calculate_metrics(results_ensemble)

# Create comparison table
metrics_df = pd.DataFrame([
    {
        'Approach': 'General (Lab 2)',
        'Precision': f"{metrics_general['precision']:.2%}",
        'Recall': f"{metrics_general['recall']:.2%}",
        'F1 Score': f"{metrics_general['f1']:.2%}",
    },
    {
        'Approach': 'Ensemble (Specialized)',
        'Precision': f"{metrics_ensemble['precision']:.2%}",
        'Recall': f"{metrics_ensemble['recall']:.2%}",
        'F1 Score': f"{metrics_ensemble['f1']:.2%}",
    },
])

print_table(metrics_df)

# Calculate improvements
f1_improvement = metrics_ensemble['f1'] - metrics_general['f1']
precision_improvement = (
    metrics_ensemble['precision'] - metrics_general['precision']
)
recall_improvement = metrics_ensemble['recall'] - metrics_general['recall']

print('\n🎯 Ensemble Improvements over General Agent:')
print(f'  Precision: {precision_improvement:+.1%}')
print(f'  Recall:    {recall_improvement:+.1%}')
print(f'  F1 Score:  {f1_improvement:+.1%}')

if f1_improvement > 0.05:
    print('\n✓ Specialized agents working together OUTPERFORM general agent!')
else:
    print('\n≈ Performance is similar')

# x labels, then the two y series plot_general_vs_ensemble draws.
# That helper builds the grouped bars and opens the browser itself.
metrics_names = ['Precision', 'Recall', 'F1 Score']
general_values = [
    metrics_general['precision'],
    metrics_general['recall'],
    metrics_general['f1'],
]
ensemble_values = [
    metrics_ensemble['precision'],
    metrics_ensemble['recall'],
    metrics_ensemble['f1'],
]

plot_general_vs_ensemble(metrics_names, general_values, ensemble_values)

print('\nKey Insight:')
print(
    f"  Ensemble achieves {metrics_ensemble['f1']:.1%} F1 vs "
    f"{metrics_general['f1']:.1%} for general agent"
)
print('  Improvement comes from combining security + pattern expertise')

# Section 8: Per-PR Performance
# The notebook numbering jumps from section 4 to section 8.
# build_per_pr_table scores each PR with F1, not raw hit count, so a
# pass that reports extra unmatched findings does not win on recall alone.
# The frame is one row per PR. per_pr_summary is the win, tie, and
# perfect-recall counts print_per_pr_summary prints.

per_pr_df, per_pr_summary = build_per_pr_table(
    all_prs, results_general, results_ensemble
)

print('Per-PR Performance (Issues Found / Expected):\n')
print_table(per_pr_df)

print_per_pr_summary(per_pr_summary)
