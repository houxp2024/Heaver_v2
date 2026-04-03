"""CSV 快速统计脚本"""

import sys
import csv
from pathlib import Path
from collections import Counter


def analyze_csv(filepath: str):
    path = Path(filepath)
    if not path.exists():
        print(f"Error: File not found: {filepath}")
        sys.exit(1)

    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        print("Empty CSV file")
        return

    columns = list(rows[0].keys())

    print(f"=== CSV Summary: {path.name} ===")
    print(f"Rows: {len(rows)}")
    print(f"Columns ({len(columns)}): {', '.join(columns)}")
    print()

    for col in columns:
        values = [r[col] for r in rows if r[col]]
        print(f"--- {col} ---")
        print(f"  Non-null: {len(values)} / {len(rows)}")

        # 尝试数值分析
        try:
            nums = [float(v) for v in values]
            avg = sum(nums) / len(nums)
            sorted_nums = sorted(nums)
            median = sorted_nums[len(sorted_nums) // 2]
            print(f"  Type: numeric")
            print(f"  Min: {min(nums)}, Max: {max(nums)}")
            print(f"  Mean: {avg:.2f}, Median: {median}")
        except (ValueError, TypeError):
            # 字符串分析
            counter = Counter(values)
            unique = len(counter)
            print(f"  Type: text")
            print(f"  Unique values: {unique}")
            if unique <= 10:
                for val, count in counter.most_common(10):
                    print(f"    '{val}': {count}")
        print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python csv_summary.py <path-to-csv>")
        sys.exit(1)
    analyze_csv(sys.argv[1])
