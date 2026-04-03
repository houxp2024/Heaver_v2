#!/usr/bin/env python3
"""
填充 Word 模板中的占位符变量（使用 zipfile 直接读取）

用法:
    python fill_template_zip.py \
        --template <模板文件路径> \
        --data '{"变量名": "值", ...}' \
        --output <输出文件路径>

或从文件读取数据:
    python fill_template_zip.py \
        --template <模板文件路径> \
        --data-file <JSON 数据文件路径> \
        --output <输出文件路径>
"""

import argparse
import glob
import json
import os
import re
import shutil
import zipfile
import unicodedata
from typing import Dict, List, Tuple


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


def find_placeholder_ranges(content: str) -> List[Tuple[int, int, str]]:
    """查找所有占位符的范围，即使它们被 XML 标签拆分

    返回：[(start, end, variable_name), ...]
    """
    ranges = []

    # 移除所有 XML 标签，获取纯文本
    text_only = re.sub(r"<[^>]+>", "\x00", content)

    # 查找所有 ${变量名} 模式
    for match in re.finditer(r"\$\{([^}]+)\}", text_only):
        var_name = match.group(1).strip()
        start = match.start()
        end = match.end()

        # 映射回原始 content 中的位置
        # 计算在 start 之前有多少个\x00（即 XML 标签）
        nulls_before_start = text_only[:start].count("\x00")
        nulls_before_end = text_only[:end].count("\x00")

        # 在原始 content 中查找实际位置
        # 策略：找到包含$的最近位置和包含}的最近位置
        dollar_idx = content.find(
            "$",
            text_only[:start].replace("\x00", "").replace("$", "\x01").count("\x01")
            * 0,
        )

        # 更简单的方法：直接搜索
        text_before = text_only[:start].replace("\x00", "")
        # 在 content 中找到这个文本后的$位置
        search_pos = 0
        for _ in range(nulls_before_start + 1):
            idx = content.find("$", search_pos)
            if idx >= 0:
                check_text = re.sub(r"<[^>]+>", "", content[:idx])
                if check_text == text_before:
                    dollar_idx = idx
                    break
                search_pos = idx + 1

        # 找到对应的}
        brace_idx = content.find("}", dollar_idx)

        if dollar_idx >= 0 and brace_idx >= 0:
            ranges.append((dollar_idx, brace_idx + 1, var_name))

    return ranges


def replace_in_xml(xml_content: str, data: Dict[str, str]) -> str:
    """在 XML 内容中替换占位符"""
    result = xml_content

    # 准备两种格式的数据键：有空格和无空格
    cleaned_data = {}
    no_space_data = {}
    for k, v in data.items():
        cleaned_key = " ".join(k.split())  # 标准化为单空格
        no_space_key = k.replace(" ", "")  # 无空格
        cleaned_data[cleaned_key] = v
        no_space_data[no_space_key] = v

    # 匹配跨 XML 标签的 ${...} 模式
    pattern = r"\$\s*\{(?:[^}]|<[^>]*>)*?\}"

    def replacer(match):
        full = match.group(0)
        # 移除 XML 标签获取纯文本
        clean = re.sub(r"<[^>]+>", "", full)
        # 去掉${和}
        if clean.startswith("${"):
            clean = clean[2:]
        if clean.endswith("}"):
            clean = clean[:-1]

        # 尝试两种匹配方式
        clean_normalized = " ".join(clean.split())  # 标准化空格
        clean_no_space = clean.replace(" ", "")  # 无空格

        if clean_normalized in cleaned_data:
            return cleaned_data[clean_normalized]
        if clean_no_space in no_space_data:
            return no_space_data[clean_no_space]

        return full

    result = re.sub(pattern, replacer, result)

    return result


def fill_template(template_path: str, data: Dict[str, str], output_path: str) -> None:
    """填充 Word 模板并保存"""
    actual_path = find_file_by_glob(template_path)

    output_path = os.path.abspath(output_path)
    output_dir = os.path.dirname(output_path)
    output_name = os.path.basename(output_path)

    os.makedirs(output_dir, exist_ok=True)
    shutil.copy2(actual_path, output_path)

    original_dir = os.getcwd()
    os.chdir(output_dir)

    try:
        with zipfile.ZipFile(output_name, "r") as zin:
            namelist = zin.namelist()
            modified_files = {}

            for item in namelist:
                if item.endswith(".xml"):
                    try:
                        content = zin.read(item).decode("utf-8")
                        modified = replace_in_xml(content, data)
                        if modified != content:
                            modified_files[item] = modified.encode("utf-8")
                    except Exception:
                        pass

        with zipfile.ZipFile(output_name, "r") as zin:
            with zipfile.ZipFile(output_name + ".tmp", "w") as wout:
                for item in zin.namelist():
                    if item in modified_files:
                        wout.writestr(item, modified_files[item])
                    else:
                        content = zin.read(item)
                        wout.writestr(item, content)

        shutil.move(output_name + ".tmp", output_name)

    finally:
        os.chdir(original_dir)

    print(f"合同已生成：{output_path}")


def load_data(data_str: str = None, data_file: str = None) -> Dict[str, str]:
    """从字符串或文件加载数据"""
    if data_str:
        try:
            return json.loads(data_str)
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON 数据格式错误：{e}")

    if data_file:
        actual_file = find_file_by_glob(data_file)
        with open(actual_file, "r", encoding="utf-8") as f:
            return json.load(f)

    raise ValueError("必须提供 --data 或 --data-file 参数")


def main():
    parser = argparse.ArgumentParser(description="填充 Word 模板中的占位符变量")
    parser.add_argument("--template", required=True, help="Word 模板文件路径")
    parser.add_argument("--data", help="JSON 格式的数据字符串")
    parser.add_argument("--data-file", help="包含 JSON 数据的文件路径")
    parser.add_argument("--output", required=True, help="输出文件路径")

    args = parser.parse_args()

    actual_path = find_file_by_glob(args.template)
    if not os.path.exists(actual_path):
        print(f"错误：模板文件不存在：{args.template}")
        exit(1)

    try:
        data = load_data(args.data, args.data_file)
    except (ValueError, FileNotFoundError) as e:
        print(f"错误：{e}")
        exit(1)

    output_path = args.output
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    fill_template(actual_path, data, output_path)


if __name__ == "__main__":
    main()
