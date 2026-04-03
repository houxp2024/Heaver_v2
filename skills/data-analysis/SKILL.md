---
name: data-analysis
description: Analyze CSV/JSON data files with statistical summaries, visualizations, and insights
allowed-tools: file_read, shell
---

# Data Analysis Skill

## When to Use

Use this skill when you need to:
- Analyze CSV or JSON data files
- Generate statistical summaries
- Identify patterns, trends, or anomalies

## Instructions

1. **Understand the request**: Clarify what analysis the user needs.
2. **Read the data**: Use `file_read` to examine the data file.
3. **Run analysis script** (optional): Execute `scripts/csv_summary.py` via `shell` for quick stats.
4. **Interpret results**: Explain the findings in plain language.
5. **Provide recommendations**: Suggest next steps or deeper analyses.

## Available Scripts

### csv_summary.py

Generates basic statistics for a CSV file:

```bash
python scripts/csv_summary.py <path-to-csv>
```

Output includes: row count, column types, basic stats (mean, median, std), and missing values.

# Output Format
## Data Analysis: [filename]

### Overview
- Rows: N, Columns: M
- Time range: ...

### Key Statistics
[Summary table or description]

### Insights
1. [Insight with supporting data]
2. [Insight with supporting data]

### Recommendations
- [Suggested next steps]
