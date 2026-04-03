#!/usr/bin/env python3
"""
提取 Word 模板中的所有占位符变量

用法:
    python extract_template_vars.py --template <模板文件路径>

输出:
    打印所有找到的变量名（每行一个）
"""

import argparse
import re
from pathlib import Path

try:
    from docx import Document
except ImportError:
    print("错误：需要安装 python-docx 库")
    print("运行：pip install python-docx")
    exit(1)


def extract_variables_from_text(text: str) -> list[str]:
    """从文本中提取 ${变量名} 格式的占位符"""
    pattern = r"\$\{([^}]+)\}"
    return re.findall(pattern, text)


def extract_template_vars(template_path: str) -> list[str]:
    """从 Word 模板文件中提取所有变量"""
    doc = Document(template_path)

    all_vars = set()

    for paragraph in doc.paragraphs:
        if paragraph.text:
            vars_found = extract_variables_from_text(paragraph.text)
            all_vars.update(vars_found)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text:
                    vars_found = extract_variables_from_text(cell.text)
                    all_vars.update(vars_found)

    return sorted(list(all_vars))


def main():
    parser = argparse.ArgumentParser(description="从 Word 模板中提取所有占位符变量")
    parser.add_argument("--template", required=True, help="Word 模板文件路径")
    parser.add_argument("--output", help="输出文件路径（可选，默认打印到控制台）")

    args = parser.parse_args()

    template_path = Path(args.template)
    if not template_path.exists():
        print(f"错误：模板文件不存在：{template_path}")
        exit(1)

    variables = extract_template_vars(str(template_path))

    if args.output:
        output_path = Path(args.output)
        with open(output_path, "w", encoding="utf-8") as f:
            for var in variables:
                f.write(f"{var}\n")
        print(f"已提取 {len(variables)} 个变量到：{output_path}")
    else:
        print(f"找到 {len(variables)} 个变量:")
        for var in variables:
            print(f"  ${{{var}}}")


if __name__ == "__main__":
    main()
