#!/usr/bin/env python3
"""
将 Word 文档转换为 PDF

用法:
    python convert_to_pdf.py \
        --input <输入 docx 文件路径> \
        --output <输出 PDF 文件路径>

依赖:
    - macOS: LibreOffice (brew install libreoffice)
    - 或使用系统自带的文档转换功能
"""

import argparse
import subprocess
import shutil
from pathlib import Path


def convert_with_libreoffice(input_path: str, output_path: str) -> bool:
    """使用 LibreOffice 转换"""
    try:
        libreoffice = shutil.which("soffice")
        if not libreoffice:
            return False

        output_dir = Path(output_path).parent
        subprocess.run(
            [
                libreoffice,
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(output_dir),
                input_path,
            ],
            check=True,
            capture_output=True,
        )

        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def convert_with_automator(input_path: str, output_path: str) -> bool:
    """使用 macOS Automator 转换"""
    try:
        applescript = f'''
        tell application "Microsoft Word"
            open POSIX file "{input_path}"
            save as active document format format PDF file name POSIX file "{output_path}"
            close active document saving no
        end tell
        '''
        subprocess.run(
            ["osascript", "-e", applescript], check=True, capture_output=True
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def convert_to_pdf(input_path: str, output_path: str) -> None:
    """将 Word 转换为 PDF"""
    input_file = Path(input_path)
    output_file = Path(output_path)

    if not input_file.exists():
        raise FileNotFoundError(f"输入文件不存在：{input_path}")

    output_file.parent.mkdir(parents=True, exist_ok=True)

    if convert_with_libreoffice(input_path, output_path):
        print(f"已使用 LibreOffice 转换为 PDF: {output_path}")
        return

    if convert_with_automator(input_path, output_path):
        print(f"已使用 macOS 转换为 PDF: {output_path}")
        return

    print("警告：PDF 转换失败")
    print("请安装 LibreOffice:")
    print("  macOS: brew install libreoffice")
    print("或直接使用 Word 格式输出")


def main():
    parser = argparse.ArgumentParser(description="将 Word 文档转换为 PDF")
    parser.add_argument("--input", required=True, help="输入的 Word 文件路径")
    parser.add_argument("--output", required=True, help="输出的 PDF 文件路径")

    args = parser.parse_args()

    try:
        convert_to_pdf(args.input, args.output)
    except FileNotFoundError as e:
        print(f"错误：{e}")
        exit(1)
    except Exception as e:
        print(f"错误：转换失败 - {e}")
        exit(1)


if __name__ == "__main__":
    main()
