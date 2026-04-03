#!/usr/bin/env python3
"""
填充 Word 模板中的占位符变量

用法:
    python fill_template.py \
        --template <模板文件路径> \
        --data '{"变量名": "值", ...}' \
        --output <输出文件路径>

或从文件读取数据:
    python fill_template.py \
        --template <模板文件路径> \
        --data-file <JSON 数据文件路径> \
        --output <输出文件路径>
"""

import argparse
import json
import re
from pathlib import Path

try:
    from docx import Document
except ImportError:
    print("错误：需要安装 python-docx 库")
    print("运行：pip install python-docx")
    exit(1)


def replace_in_text(text: str, data: dict) -> str:
    """在文本中替换所有占位符"""

    def replacer(match):
        var_name = match.group(1)
        return data.get(var_name, match.group(0))

    pattern = r"\$\{([^}]+)\}"
    return re.sub(pattern, replacer, text)


def fill_template(template_path: str, data: dict, output_path: str) -> None:
    """填充 Word 模板并保存"""
    doc = Document(template_path)

    for paragraph in doc.paragraphs:
        if paragraph.text:
            original_text = paragraph.text
            new_text = replace_in_text(original_text, data)
            if original_text != new_text:
                paragraph.clear()
                paragraph.add_run(new_text)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text:
                    original_text = cell.text
                    new_text = replace_in_text(original_text, data)
                    if original_text != new_text:
                        cell.text = new_text

    doc.save(output_path)


def load_data(data_str: str = None, data_file: str = None) -> dict:
    """从字符串或文件加载数据"""
    if data_str:
        try:
            return json.loads(data_str)
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON 数据格式错误：{e}")

    if data_file:
        with open(data_file, "r", encoding="utf-8") as f:
            return json.load(f)

    raise ValueError("必须提供 --data 或 --data-file 参数")


def main():
    parser = argparse.ArgumentParser(description="填充 Word 模板中的占位符变量")
    parser.add_argument("--template", required=True, help="Word 模板文件路径")
    parser.add_argument("--data", help="JSON 格式的数据字符串")
    parser.add_argument("--data-file", help="包含 JSON 数据的文件路径")
    parser.add_argument("--output", required=True, help="输出文件路径")

    args = parser.parse_args()

    template_path = Path(args.template)
    if not template_path.exists():
        print(f"错误：模板文件不存在：{template_path}")
        exit(1)

    try:
        data = load_data(args.data, args.data_file)
    except (ValueError, FileNotFoundError) as e:
        print(f"错误：{e}")
        exit(1)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fill_template(str(template_path), data, str(output_path))
    print(f"合同已生成：{output_path}")


if __name__ == "__main__":
    main()
