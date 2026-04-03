#!/usr/bin/env python3
"""
从 Word 模板中提取所有占位符变量（使用 zipfile 直接读取）

用法:
    python extract_template_vars_zip.py --template <模板文件路径>

输出:
    打印所有找到的变量名（每行一个）
"""

import argparse
import glob
import os
import re
import zipfile
import unicodedata


def normalize_path(path: str) -> str:
    """规范化路径中的 Unicode 字符和空格"""
    path = unicodedata.normalize("NFC", path)
    path = path.replace("\u3000", " ")
    return path


def find_file_by_glob(template_path: str) -> str:
    """使用 glob 查找文件以解决 Unicode 路径问题"""
    template_path = normalize_path(template_path)

    matches = glob.glob(template_path)
    if matches:
        return matches[0]

    dir_path = os.path.dirname(template_path)
    file_name = normalize_path(os.path.basename(template_path))

    if dir_path and file_name:
        pattern = os.path.join(dir_path, "*.docx")
        all_files = glob.glob(pattern)
        for f in all_files:
            basename = normalize_path(os.path.basename(f))
            if basename.replace(" ", "") == file_name.replace(" ", ""):
                return f

    return template_path


def extract_template_vars(template_path: str) -> list:
    """从 Word 模板文件中提取所有变量"""
    all_vars = set()

    actual_path = find_file_by_glob(template_path)

    original_dir = os.getcwd()
    dir_path = os.path.dirname(actual_path)
    file_name = os.path.basename(actual_path)

    if dir_path:
        os.chdir(dir_path)

    try:
        with zipfile.ZipFile(file_name, "r") as z:
            for name in z.namelist():
                if name.endswith(".xml"):
                    try:
                        content = z.read(name).decode("utf-8")
                        # 移除所有 XML 标签，只保留文本内容
                        text_content = re.sub(r"<[^>]+>", " ", content)
                        # 提取 ${变量名} 模式的占位符
                        matches = re.findall(r"\$\{([^}]+)\}", text_content)
                        for var in matches:
                            # 清理变量名：去除首尾空格，压缩中间多余空格
                            cleaned = " ".join(var.split())
                            if cleaned:
                                all_vars.add(cleaned)
                    except Exception as e:
                        continue
    finally:
        os.chdir(original_dir)

    return sorted(list(all_vars))


def main():
    parser = argparse.ArgumentParser(description="从 Word 模板中提取所有占位符变量")
    parser.add_argument("--template", required=True, help="Word 模板文件路径")
    parser.add_argument("--output", help="输出文件路径（可选，默认打印到控制台）")

    args = parser.parse_args()

    actual_path = find_file_by_glob(args.template)
    if not os.path.exists(actual_path):
        print(f"错误：模板文件不存在：{args.template}")
        exit(1)

    variables = extract_template_vars(actual_path)

    if args.output:
        output_path = args.output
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
