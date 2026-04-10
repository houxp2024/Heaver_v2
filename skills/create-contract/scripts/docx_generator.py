#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
docx_generator.py
从 SQLite 数据库读取占位符填充值，替换 .docx 模板中的 ${...} 占位符，
生成正式合同文件。

依赖安装:
    pip install python-docx

用法:
    python docx_generator.py \
        --db        placeholder.db \
        --instance  1 \
        --source    2 \
        --template  "联营协议-大陆-MCILC260311.docx" \
        --output    "正式联营协议-XX品牌南山店.docx"

参数说明:
    --db          SQLite 数据库文件路径
    --instance    合同实例 ID（contract_instance.id）
    --source      模板来源 ID（template_source.id），决定替换哪些占位符
    --template    模板 .docx 文件路径
    --output      输出文件路径
    --strict      严格模式（默认关闭），开启后遇到未填充的必填项会中止
    --dry-run     试运行，仅打印替换映射不生成文件
"""

import argparse
import copy
import os
import re
import sqlite3
import sys
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from docx import Document
from docx.table import Table
from docx.oxml.ns import qn


# ============================================================
# 1. 数据库操作
# ============================================================

def get_placeholder_map(
    db_path: str,
    instance_id: int,
    source_id: int
) -> Tuple[Dict[str, str], List[str]]:
    """
    从数据库读取指定合同实例、指定模板来源下的所有占位符及其填充值。

    Returns:
        mapping:  { placeholder_key: filled_value }
        missing:  未填写的必填项 placeholder_key 列表
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("""
        SELECT
            p.placeholder_key,
            p.type,
            p.is_required,
            pv.filled_value
        FROM placeholder p
        JOIN placeholder_group pg ON p.group_id = pg.id
        LEFT JOIN placeholder_value pv
            ON pv.placeholder_id = p.id
            AND pv.instance_id = ?
        WHERE pg.source_id = ?
        ORDER BY pg.sort_order, p.sort_order
    """, (instance_id, source_id))

    rows = cur.fetchall()
    conn.close()

    mapping = {}
    missing = []

    for row in rows:
        key = row['placeholder_key']
        value = row['filled_value']
        is_required = row['is_required']
        p_type = row['type']

        if value is not None and value != '':
            mapping[key] = value
        else:
            if is_required:
                missing.append(key)
            # 对于 block 类型，未填值意味着该区块不启用，用空字符串替换
            if p_type == 'block':
                mapping[key] = ''

    return mapping, missing


def log_generation(
    db_path: str,
    instance_id: int,
    source_id: int,
    template_file: str,
    output_file: str,
    status: str = 'success',
    error_message: str = None
):
    """写入生成记录到 generation_log 表。"""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO generation_log
            (instance_id, source_id, template_file, output_file, status, error_message)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (instance_id, source_id, template_file, output_file, status, error_message))
    conn.commit()
    conn.close()


# ============================================================
# 2. docx 占位符替换核心逻辑
# ============================================================

def merge_runs_text(paragraph) -> str:
    """获取段落完整文本（合并所有 run）。"""
    return ''.join(run.text for run in paragraph.runs)


def find_placeholders_in_text(text: str) -> List[str]:
    """从文本中提取所有 ${...} 占位符 key。"""
    return re.findall(r'\$\{([^}]+)\}', text)


def replace_in_paragraph(paragraph, mapping: Dict[str, str]) -> int:
    """
    在段落中替换 ${key} 为对应值。
    处理 Word 将 ${key} 拆分到多个 run 的情况。

    Returns:
        替换次数
    """
    full_text = merge_runs_text(paragraph)

    # 快速检查：如果段落中不含 ${ 则跳过
    if '${' not in full_text:
        return 0

    # 查找所有需要替换的占位符
    keys_found = find_placeholders_in_text(full_text)
    if not keys_found:
        return 0

    replace_count = 0

    # 构建替换后的完整文本
    new_text = full_text
    for key in keys_found:
        placeholder = '${' + key + '}'
        if key in mapping:
            new_text = new_text.replace(placeholder, mapping[key])
            replace_count += 1

    # 如果没有任何替换发生，跳过
    if replace_count == 0:
        return 0

    # 策略：保留第一个 run 的格式，将合并后的新文本写入第一个 run，
    # 清空其余 run 的文本
    if paragraph.runs:
        paragraph.runs[0].text = new_text
        for run in paragraph.runs[1:]:
            run.text = ''

    return replace_count


def replace_in_table(table: Table, mapping: Dict[str, str]) -> int:
    """替换表格中所有单元格内的占位符。"""
    count = 0
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                count += replace_in_paragraph(paragraph, mapping)
            # 处理嵌套表格
            for nested_table in cell.tables:
                count += replace_in_table(nested_table, mapping)
    return count


def replace_in_document(doc: Document, mapping: Dict[str, str]) -> int:
    """
    替换整个文档中的占位符，包括：
    - 正文段落
    - 表格
    - 页眉页脚
    """
    total_count = 0

    # 正文段落
    for paragraph in doc.paragraphs:
        total_count += replace_in_paragraph(paragraph, mapping)

    # 正文表格
    for table in doc.tables:
        total_count += replace_in_table(table, mapping)

    # 页眉页脚
    for section in doc.sections:
        # 页眉
        if section.header:
            for paragraph in section.header.paragraphs:
                total_count += replace_in_paragraph(paragraph, mapping)
            for table in section.header.tables:
                total_count += replace_in_table(table, mapping)
        # 页脚
        if section.footer:
            for paragraph in section.footer.paragraphs:
                total_count += replace_in_paragraph(paragraph, mapping)
            for table in section.footer.tables:
                total_count += replace_in_table(table, mapping)

    return total_count


# ============================================================
# 3. 补充处理：block 类型占位符（条件区块）
# ============================================================

def handle_block_placeholders(doc: Document, mapping: Dict[str, str]):
    """
    处理 block 类型的占位符。
    block 占位符的形式为 ${（一期出资适用）}，它标记一个条件区块的开始。

    逻辑：
    - 如果 mapping 中该 key 的值为空字符串，说明该区块不启用，
      需要删除从该占位符到下一个 block 占位符（或段落结尾）之间的内容。
    - 如果 mapping 中该 key 有值（通常是非空标记），保留区块内容，
      仅删除占位符标记本身。

    注意：此为简化实现，复杂嵌套场景可能需要更精细的处理。
    当前实现仅将 block 占位符本身替换为空字符串或其值。
    """
    # 当前简化实现中，block 占位符与 value/choice 类型使用相同的替换逻辑，
    # 即在 replace_in_document 中已经处理。
    # 如果需要删除整个区块（多段落），需要更复杂的 XML 操作，
    # 此处预留接口供后续扩展。
    pass


# ============================================================
# 4. 未替换占位符检查
# ============================================================

def find_unreplaced_placeholders(doc: Document) -> List[str]:
    """扫描文档，找出所有仍存在的 ${...} 占位符。"""
    unreplaced = set()

    def scan_paragraphs(paragraphs):
        for p in paragraphs:
            text = merge_runs_text(p)
            keys = find_placeholders_in_text(text)
            unreplaced.update(keys)

    def scan_tables(tables):
        for table in tables:
            for row in table.rows:
                for cell in row.cells:
                    scan_paragraphs(cell.paragraphs)
                    scan_tables(cell.tables)

    scan_paragraphs(doc.paragraphs)
    scan_tables(doc.tables)

    for section in doc.sections:
        if section.header:
            scan_paragraphs(section.header.paragraphs)
            scan_tables(section.header.tables)
        if section.footer:
            scan_paragraphs(section.footer.paragraphs)
            scan_tables(section.footer.tables)

    return sorted(unreplaced)


# ============================================================
# 5. 主流程
# ============================================================

def generate_document(
    db_path: str,
    instance_id: int,
    source_id: int,
    template_path: str,
    output_path: str,
    strict: bool = False,
    dry_run: bool = False
):
    """主生成流程。"""

    print(f"{'='*60}")
    print(f"  合同文件生成器")
    print(f"{'='*60}")
    print(f"  数据库:     {db_path}")
    print(f"  合同实例ID: {instance_id}")
    print(f"  模板来源ID: {source_id}")
    print(f"  模板文件:   {template_path}")
    print(f"  输出文件:   {output_path}")
    print(f"  严格模式:   {'是' if strict else '否'}")
    print(f"  试运行:     {'是' if dry_run else '否'}")
    print(f"{'='*60}")

    # 1) 读取填充映射
    print("\n[1/5] 读取占位符填充值...")
    mapping, missing = get_placeholder_map(db_path, instance_id, source_id)
    print(f"  已读取 {len(mapping)} 个占位符映射")

    if missing:
        print(f"\n  ⚠️  以下 {len(missing)} 个必填项未填写:")
        for key in missing:
            print(f"    - {key}")

        if strict:
            print("\n  ❌ 严格模式下，必填项未全部填写，中止生成。")
            log_generation(
                db_path, instance_id, source_id,
                template_path, output_path,
                'error', f'必填项未填写: {", ".join(missing)}'
            )
            return False
        else:
            print("  非严格模式，继续生成（未填写项将保留 ${...} 原样）。")

    # 2) 打印映射（试运行或调试）
    if dry_run:
        print("\n[试运行] 替换映射如下:")
        print(f"  {'占位符key':<40} | {'填充值'}")
        print(f"  {'-'*40}-+-{'-'*40}")
        for key, value in mapping.items():
            display_value = value if len(value) <= 40 else value[:37] + '...'
            print(f"  {key:<40} | {display_value}")
        print("\n  试运行完成，未生成文件。")
        return True

    # 3) 检查模板文件
    print("\n[2/5] 检查模板文件...")
    if not os.path.exists(template_path):
        print(f"  ❌ 模板文件不存在: {template_path}")
        log_generation(
            db_path, instance_id, source_id,
            template_path, output_path,
            'error', f'模板文件不存在: {template_path}'
        )
        return False
    print(f"  ✅ 模板文件存在")

    # 4) 打开模板并替换
    print("\n[3/5] 打开模板并执行替换...")
    try:
        doc = Document(template_path)
    except Exception as e:
        print(f"  ❌ 无法打开模板文件: {e}")
        log_generation(
            db_path, instance_id, source_id,
            template_path, output_path,
            'error', f'无法打开模板: {str(e)}'
        )
        return False

    # 处理 block 占位符
    handle_block_placeholders(doc, mapping)

    # 执行替换
    replace_count = replace_in_document(doc, mapping)
    print(f"  ✅ 完成替换，共替换 {replace_count} 处")

    # 5) 检查未替换的占位符
    print("\n[4/5] 检查未替换的占位符...")
    unreplaced = find_unreplaced_placeholders(doc)
    if unreplaced:
        print(f"  ⚠️  以下 {len(unreplaced)} 个占位符未被替换（可能是可选项或数据库中无对应值）:")
        for key in unreplaced:
            print(f"    - ${{{key}}}")
    else:
        print(f"  ✅ 所有占位符均已替换")

    # 6) 保存输出文件
    print(f"\n[5/5] 保存输出文件...")
    try:
        # 确保输出目录存在
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

        doc.save(output_path)
        print(f"  ✅ 文件已保存: {output_path}")

        # 记录生成日志
        log_generation(
            db_path, instance_id, source_id,
            template_path, output_path,
            'success'
        )

    except Exception as e:
        print(f"  ❌ 保存失败: {e}")
        log_generation(
            db_path, instance_id, source_id,
            template_path, output_path,
            'error', str(e)
        )
        return False

    # 汇总
    print(f"\n{'='*60}")
    print(f"  生成完成!")
    print(f"  总替换数: {replace_count}")
    print(f"  未替换数: {len(unreplaced)}")
    print(f"  输出文件: {output_path}")
    print(f"{'='*60}")

    return True


# ============================================================
# 6. 批量生成（同一合同实例的 TS + JV 同时生成）
# ============================================================

def batch_generate(
    db_path: str,
    instance_id: int,
    template_dir: str,
    output_dir: str,
    strict: bool = False
):
    """
    批量生成：根据合同实例的法域，自动查找该法域下所有模板来源，
    逐个生成。
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # 获取合同实例信息
    cur.execute("""
        SELECT ci.*, j.code AS j_code, j.name AS j_name
        FROM contract_instance ci
        JOIN jurisdiction j ON ci.jurisdiction_id = j.id
        WHERE ci.id = ?
    """, (instance_id,))
    instance = cur.fetchone()

    if not instance:
        print(f"❌ 合同实例 ID={instance_id} 不存在")
        conn.close()
        return

    print(f"合同实例: {instance['instance_name']} ({instance['j_name']})")

    # 获取该法域下所有模板来源
    cur.execute("""
        SELECT * FROM template_source
        WHERE jurisdiction_id = ?
        ORDER BY id
    """, (instance['jurisdiction_id'],))
    sources = cur.fetchall()
    conn.close()

    # 逐个生成
    results = []
    for source in sources:
        template_path = os.path.join(template_dir, source['file_name'])
        # 构建输出文件名
        safe_name = instance['instance_name'].replace('/', '_').replace('\\', '_')
        output_name = f"{safe_name}_{source['name']}.docx"
        output_path = os.path.join(output_dir, output_name)

        print(f"\n{'*'*60}")
        print(f"  生成: {source['name']}")
        print(f"{'*'*60}")

        success = generate_document(
            db_path=db_path,
            instance_id=instance_id,
            source_id=source['id'],
            template_path=template_path,
            output_path=output_path,
            strict=strict
        )
        results.append((source['name'], success))

    # 汇总
    print(f"\n\n{'='*60}")
    print(f"  批量生成汇总")
    print(f"{'='*60}")
    for name, success in results:
        status = '✅ 成功' if success else '❌ 失败'
        print(f"  {name}: {status}")
    print(f"{'='*60}")


# ============================================================
# 7. 命令行入口
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description='从 SQLite 读取占位符值，替换 .docx 模板生成正式合同文件'
    )

    subparsers = parser.add_subparsers(dest='command', help='子命令')

    # 子命令: single — 单文件生成
    sp_single = subparsers.add_parser('single', help='生成单个文件')
    sp_single.add_argument('--db',        required=True, help='SQLite 数据库路径')
    sp_single.add_argument('--instance',  required=True, type=int, help='合同实例 ID')
    sp_single.add_argument('--source',    required=True, type=int, help='模板来源 ID')
    sp_single.add_argument('--template',  required=True, help='模板 .docx 文件路径')
    sp_single.add_argument('--output',    required=True, help='输出文件路径')
    sp_single.add_argument('--strict',    action='store_true', help='严格模式')
    sp_single.add_argument('--dry-run',   action='store_true', help='试运行')

    # 子命令: batch — 批量生成（同一实例的所有模板）
    sp_batch = subparsers.add_parser('batch', help='批量生成（TS+JV）')
    sp_batch.add_argument('--db',            required=True, help='SQLite 数据库路径')
    sp_batch.add_argument('--instance',      required=True, type=int, help='合同实例 ID')
    sp_batch.add_argument('--template-dir',  required=True, help='模板文件目录')
    sp_batch.add_argument('--output-dir',    required=True, help='输出文件目录')
    sp_batch.add_argument('--strict',        action='store_true', help='严格模式')

    # 子命令: check — 检查填写完整性
    sp_check = subparsers.add_parser('check', help='检查占位符填写完整性')
    sp_check.add_argument('--db',        required=True, help='SQLite 数据库路径')
    sp_check.add_argument('--instance',  required=True, type=int, help='合同实例 ID')

    args = parser.parse_args()

    if args.command == 'single':
        generate_document(
            db_path=args.db,
            instance_id=args.instance,
            source_id=args.source,
            template_path=args.template,
            output_path=args.output,
            strict=args.strict,
            dry_run=args.dry_run
        )

    elif args.command == 'batch':
        batch_generate(
            db_path=args.db,
            instance_id=args.instance,
            template_dir=args.template_dir,
            output_dir=args.output_dir,
            strict=args.strict
        )

    elif args.command == 'check':
        check_fill_completeness(args.db, args.instance)

    else:
        parser.print_help()


def check_fill_completeness(db_path: str, instance_id: int):
    """检查指定合同实例的占位符填写完整性。"""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # 获取实例信息
    cur.execute("""
        SELECT ci.instance_name, j.name AS j_name
        FROM contract_instance ci
        JOIN jurisdiction j ON ci.jurisdiction_id = j.id
        WHERE ci.id = ?
    """, (instance_id,))
    instance = cur.fetchone()

    if not instance:
        print(f"❌ 合同实例 ID={instance_id} 不存在")
        conn.close()
        return

    print(f"\n合同实例: {instance['instance_name']} ({instance['j_name']})")
    print(f"{'='*70}")

    # 查询缺失的必填项
    cur.execute("""
        SELECT
            ts.name AS source_name,
            pg.name AS group_name,
            p.placeholder_key,
            p.note
        FROM contract_instance ci
        JOIN jurisdiction j        ON ci.jurisdiction_id = j.id
        CROSS JOIN placeholder p
        JOIN placeholder_group pg  ON p.group_id = pg.id
        JOIN template_source ts    ON pg.source_id = ts.id AND ts.jurisdiction_id = ci.jurisdiction_id
        LEFT JOIN placeholder_value pv ON pv.instance_id = ci.id AND pv.placeholder_id = p.id
        WHERE ci.id = ?
          AND p.is_required = 1
          AND (pv.filled_value IS NULL OR pv.filled_value = '')
        ORDER BY ts.id, pg.sort_order, p.sort_order
    """, (instance_id,))

    missing = cur.fetchall()

    # 查询总数和已填数
    cur.execute("""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN pv.filled_value IS NOT NULL AND pv.filled_value != '' THEN 1 ELSE 0 END) AS filled,
            SUM(CASE WHEN p.is_required = 1 THEN 1 ELSE 0 END) AS total_required,
            SUM(CASE WHEN p.is_required = 1 AND pv.filled_value IS NOT NULL AND pv.filled_value != '' THEN 1 ELSE 0 END) AS filled_required
        FROM contract_instance ci
        JOIN jurisdiction j        ON ci.jurisdiction_id = j.id
        CROSS JOIN placeholder p
        JOIN placeholder_group pg  ON p.group_id = pg.id
        JOIN template_source ts    ON pg.source_id = ts.id AND ts.jurisdiction_id = ci.jurisdiction_id
        LEFT JOIN placeholder_value pv ON pv.instance_id = ci.id AND pv.placeholder_id = p.id
        WHERE ci.id = ?
    """, (instance_id,))
    stats = cur.fetchone()
    conn.close()

    total = stats['total'] or 0
    filled = stats['filled'] or 0
    total_req = stats['total_required'] or 0
    filled_req = stats['filled_required'] or 0

    print(f"\n  📊 填写统计:")
    print(f"     全部占位符: {filled}/{total} 已填写")
    print(f"     必填占位符: {filled_req}/{total_req} 已填写")

    if missing:
        print(f"\n  ⚠️  未填写的必填项 ({len(missing)} 个):")
        print(f"  {'模板来源':<20} | {'分组':<20} | {'占位符key'}")
        print(f"  {'-'*20}-+-{'-'*20}-+-{'-'*30}")
        for row in missing:
            print(f"  {row['source_name']:<20} | {row['group_name']:<20} | {row['placeholder_key']}")
    else:
        print(f"\n  ✅ 所有必填项已填写完成，可以生成文件。")

    print(f"\n{'='*70}")


# ============================================================
# 8. 示例：如何插入测试数据并生成
# ============================================================

def insert_demo_data(db_path: str):
    """
    插入一条演示用的合同实例及部分填充值，
    仅供测试流程使用。
    """
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # 创建一个大陆法的合同实例
    cur.execute("""
        INSERT INTO contract_instance (jurisdiction_id, instance_name, note)
        VALUES (1, '示例-XX品牌深圳南山店联营协议', '演示数据')
    """)
    instance_id = cur.lastrowid

    # 获取大陆法 JV 下的部分占位符 ID 并填入示例值
    demo_values = {
        '联营协议编号':               'MC-2026-SZ-00001',
        '滴灌通签约主体名称':         '深圳滴灌通科技有限公司',
        '滴灌通签约主体统一社会信用代码': '91440300XXXXXXXXXX',
        '滴灌通签约主体注册地址':     '深圳市福田区嘉里建设广场T2座2203',
        '滴灌通签约主体负责人':       '张三',
        'MGU名称':                    '深圳市XX餐饮管理有限公司',
        'MGU统一社会信用代码':        '91440300YYYYYYYYYY',
        'MGU注册地址':                '深圳市南山区XX路XX号',
        'MGU负责人类型':              '法定代表人',
        'MGU负责人':                  '李四',
        'MGU实际控制人姓名':          '李四',
        'MGU实际控制人身份证号码':    '440300XXXXXXXXXXXX',
        '门店经营地址':               '深圳市南山区科技园XX商场1层101号',
        '门店简称':                   'XX品牌南山旗舰店',
        '联营资金金额':               '500000',
        '填写具体资金用途':           '门店装修、设备采购及初始运营资金',
        '固定分成比例':               '5',
        '年收益率比例':               '12',
        '具体天数':                   '7',
    }

    for key, value in demo_values.items():
        cur.execute("""
            SELECT p.id FROM placeholder p
            JOIN placeholder_group pg ON p.group_id = pg.id
            JOIN template_source ts ON pg.source_id = ts.id
            WHERE ts.jurisdiction_id = 1
              AND p.placeholder_key = ?
            LIMIT 1
        """, (key,))
        row = cur.fetchone()
        if row:
            try:
                cur.execute("""
                    INSERT INTO placeholder_value (instance_id, placeholder_id, filled_value, filled_by)
                    VALUES (?, ?, ?, '系统演示')
                """, (instance_id, row[0], value))
            except sqlite3.IntegrityError:
                pass  # 重复则跳过

    conn.commit()
    conn.close()

    print(f"✅ 已插入演示数据，合同实例 ID = {instance_id}")
    return instance_id


if __name__ == '__main__':
    # 如果直接运行且无参数，提示用法
    if len(sys.argv) == 1:
        print("用法示例:")
        print()
        print("  # 检查填写完整性")
        print("  python docx_generator.py check --db placeholder.db --instance 1")
        print()
        print("  # 单文件生成（试运行）")
        print("  python docx_generator.py single --db placeholder.db --instance 1 --source 2 \\")
        print('      --template "联营协议-大陆-MCILC260311.docx" \\')
        print('      --output "output/正式协议.docx" --dry-run')
        print()
        print("  # 单文件生成（正式）")
        print("  python docx_generator.py single --db placeholder.db --instance 1 --source 2 \\")
        print('      --template "联营协议-大陆-MCILC260311.docx" \\')
        print('      --output "output/正式协议.docx"')
        print()
        print("  # 批量生成（TS + JV）")
        print("  python docx_generator.py batch --db placeholder.db --instance 1 \\")
        print('      --template-dir "./templates" --output-dir "./output"')
        print()
        print("  # 插入演示数据（开发测试用）")
        print("  python -c \"from docx_generator import insert_demo_data; insert_demo_data('placeholder.db')\"")
    else:
        main()
