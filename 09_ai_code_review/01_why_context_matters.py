# Warning control
import os
import sys
import warnings

warnings.filterwarnings('ignore')

sys.path.insert(0, os.path.abspath('..'))

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from dotenv import find_dotenv, load_dotenv

# The review helpers build the OpenAI client at import time, so the key
# has to be in the environment before those imports. find_dotenv walks up
# from this folder to the repo .env, same as the LangChain lessons.
load_dotenv(find_dotenv())

from src.data.sample_prs import load_all_prs, load_pr
from src.review_agents.reviewer import DEFAULT_REVIEW_PROMPT, review
from src.utils.analysis import analyze_findings, display_findings_summary
from src.utils.display import (
    build_metrics_dataframe,
    create_comparison_table,
    create_detailed_matching_table,
    print_metrics_summary,
    print_table,
)
from src.utils.evaluation import evaluate_reviewers
from src.utils.plotting import create_metrics_chart
from rich import print

# png and the editor default (vscode) are notebook mime renderers, so
# show() raises unless nbformat is installed. This file runs as a script.
pio.renderers.default = 'browser'

if not os.getenv('OPENAI_API_KEY'):
    print('WARNING: OPENAI_API_KEY not set.')
else:
    print('✓ OpenAI API key loaded successfully')

# Section 1: The Problem

pr = load_pr('pr_001_auth_bypass')

expected_issues_text = "\n".join(
    f"  • {issue}" for issue in pr['expected_issues']
)

'''
print(
    f"PR Title: {pr['title']}\n\nDiff:\n{pr['diff']}"
    f"\n\nExpected Issues:\n{expected_issues_text}"
)
'''

# Section 2: The Review System

separator = "=" * 80

'''
print(
    f"{separator}\nREVIEW PROMPT (for BOTH diff-only & context-aware)\n"
    f"{separator}\n{DEFAULT_REVIEW_PROMPT}\n{separator}"
)
'''

# Single Example: Diff-Only Review

diff_only_review = review(pr, context=None, task_context=None)

findings_text = "\n\n".join(
    f"{i}. {finding['issue']}\n   Severity: {finding['severity']}"
    for i, finding in enumerate(diff_only_review['findings'], 1)
)

'''
print(
    f"Diff-Only Review Findings:\n\n{findings_text}\n\n"
    f"Total: {len(diff_only_review['findings'])} issue(s) found"
)
'''

diff_only_matching = create_detailed_matching_table(
    diff_only_review, pr['expected_issues']
)

# print_table(diff_only_matching)

# Single Example: Context-Aware Review

context_aware_review = review(
    pr,
    context=pr.get('context', ''),
    task_context=pr.get('task_context', ''),
)

findings_text = "\n\n".join(
    f"{i}. {finding['issue']}\n   Severity: {finding['severity']}"
    for i, finding in enumerate(context_aware_review['findings'], 1)
)

'''
print(
    f"Context-Aware Review Findings:\n\n{findings_text}\n\n"
    f"Total: {len(context_aware_review['findings'])} issue(s) found\n\n"
    "💡 The ONLY difference: we passed context + task_context"
)
'''

context_aware_matching = create_detailed_matching_table(
    context_aware_review, pr['expected_issues']
)

# print_table(context_aware_matching)

comparison = create_comparison_table(
    diff_only_review, context_aware_review, pr['expected_issues']
)

# print_table(comparison)

# Section 3: Full Evaluation

all_prs = load_all_prs()

print(f'Loaded {len(all_prs)} PRs for evaluation')

print(
    "Evaluating both approaches across all PRs...\n"
    "This may take a few minutes...\n"
)

results = evaluate_reviewers(all_prs)

print(f"\n{'=' * 80}\nEVALUATION COMPLETE\n{'=' * 80}")

# Benchmark Metrics Comparison

metrics_df = build_metrics_dataframe(results)

print_table(metrics_df)

print_metrics_summary(results)

fig = create_metrics_chart(results)

fig.show()

# Section 4: Detailed Analysis

findings_summary = analyze_findings(results)

display_findings_summary(findings_summary)
