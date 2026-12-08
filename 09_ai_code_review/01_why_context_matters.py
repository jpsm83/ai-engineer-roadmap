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
# This file never calls them. Tables and the chart are built in src.utils.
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

# The OpenAI client was already built at import. This only reports whether
# the key is present before the first review() call.
if not os.getenv('OPENAI_API_KEY'):
    print('WARNING: OPENAI_API_KEY not set.')
else:
    print('✓ OpenAI API key loaded successfully')

# Section 1: The Problem
# One PR, before any score. load_pr copies pr_001_auth_bypass and sets id.
# The diff adds a profile update with no auth check. expected_issues is
# the answer key the tables score against. The print is off; it would
# show the title, the diff, and that answer key.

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
# DEFAULT_REVIEW_PROMPT is the one template both reviews fill in.
# The commented print would show it with the placeholders still empty:
# title, task section, diff, context section, and instructions.

separator = "=" * 80

'''
print(
    f"{separator}\nREVIEW PROMPT (for BOTH diff-only & context-aware)\n"
    f"{separator}\n{DEFAULT_REVIEW_PROMPT}\n{separator}"
)
'''

# Single Example: Diff-Only Review
# Same review() the next block calls. context=None and task_context=None
# leave those sections blank, so the model sees the title and the diff.
# The return has approach ("diff-only") and findings: each finding is
# issue text plus a severity. The joined text and the matching table are
# the inspection of this one PR. Both prints stay commented out.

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
# Same function and the same PR. context is the hand-written pattern
# stored on the record (the auth examples). task_context is the task text.
# That is the only change. The comparison table then marks each expected
# issue found or missed by each pass.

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
# load_all_prs returns all 15 records, each already given an id.
# evaluate_reviewers calls review() twice per PR: once with no context,
# once with that PR's stored context and task text. results holds
# precision, recall, and F1 for each arm, plus per-PR match counts
# under detailed_results. The two prints are progress only.

all_prs = load_all_prs()

print(f'Loaded {len(all_prs)} PRs for evaluation')

print(
    "Evaluating both approaches across all PRs...\n"
    "This may take a few minutes...\n"
)

results = evaluate_reviewers(all_prs)

print(f"\n{'=' * 80}\nEVALUATION COMPLETE\n{'=' * 80}")

# Benchmark Metrics Comparison
# build_metrics_dataframe turns the two metric dicts into a two-row table.
# create_metrics_chart is a grouped bar chart of precision, recall, and F1.
# fig.show() opens it in the browser because the renderer was set above.

metrics_df = build_metrics_dataframe(results)

print_table(metrics_df)

print_metrics_summary(results)

fig = create_metrics_chart(results)

fig.show()

# Section 4: Detailed Analysis
# analyze_findings walks the per-PR true-positive counts. It lists issues
# only the context-aware pass caught, issues both missed, and one row per
# PR. Those lists are slices of expected_issues by count, not a lookup of
# which sentence matched. display_findings_summary prints them.

findings_summary = analyze_findings(results)

display_findings_summary(findings_summary)
