---
name: create-contract
description: 当用户需要生成、填充、检查或管理滴灌通（Micro Connect）联营协议合同文件时使用此技能。触发场景包括：提及"联营协议"、"条款清单"、"term sheet"、"TS"、"JV"、"滴灌通"、"Micro Connect"、占位符填充、模板替换、合同生成、大陆法或香港法联营模板等。也适用于创建合同实例、填写占位符值、检查填写完整性、从SQLite数据库批量生成.docx正式文件等操作。不适用于与滴灌通联营协议无关的通用Word文档创建。
---

# 滴灌通联营协议合同生成器

## 概述

本技能管理滴灌通联合经营协议文件的完整生命周期：初始化数据库 → 创建合同实例 → 填写占位符 → 检查完整性 → 生成正式.docx文件。

## 核心概念

### 法域与文件类型

| 法域 | jurisdiction_id | 包含文件 |
|------|----------------|----------|
| 大陆法 | 1 | TS（条款清单）+ JV（联合经营协议） |
| 香港法 | 2 | TS（条款清单）+ JV（联合经营协议） |

### 模板来源速查

| source_id | 法域 | 类型 | 模板文件名 |
|-----------|------|------|------------|
| 1 | 大陆法 | TS | 条款清单（TS)示例-大陆-MCILC260311.docx |
| 2 | 大陆法 | JV | 联营协议-大陆-MCILC260311.docx |
| 3 | 香港法 | TS | 条款清单（TS）示例 - 香港法 - Legal260312.docx |
| 4 | 香港法 | JV | 联营协议（境外-香港法） - legal260312.docx |

### 占位符类型

| 类型 | 说明 |
|------|------|
| `value` | 填入具体文本（公司名称、金额等） |
| `choice` | 从预设选项中选一个（`美元/港币`等） |
| `block` | 条件区块标记，留空则该区块不启用 |
| `text` | 可选自由文本条款 |

## 操作流程

### 第一步：初始化数据库(仅首次使用时执行)

```bash
python scripts/sqlite_db.py scripts/script.sql
```
执行后生成contract.db，包含全部表结构、占位符定义、辅助视图

### 第二步：创建合同实例
Copy-- jurisdiction_id: 1=大陆法, 2=香港法
INSERT INTO contract_instance (jurisdiction_id, instance_name)
VALUES (1, 'XX品牌深圳南山店联营协议');
### 第三步：填写占位符值
INSERT INTO placeholder_value (instance_id, placeholder_id, filled_value, filled_by)
VALUES (
    1,
    (SELECT id FROM placeholder WHERE placeholder_key = '联营协议编号' LIMIT 1),
    'MC-2026-SZ-00001',
    '张三'
);
查看填写进度：

SELECT * FROM v_instance_fill_progress WHERE instance_id = 1;
SELECT * FROM v_instance_missing_required WHERE instance_id = 1;
### 第四步：检查完整性
python scripts/docx_generator.py check --db contract.db --instance 1
第五步：生成文件
# 单文件生成
python scripts/docx_generator.py single \
    --db contract.db \
    --instance 1 \
    --source 2 \
    --template "templates/联营协议-大陆-MCILC260311.docx" \
    --output "output/正式联营协议.docx"

# 批量生成（TS + JV）
python scripts/docx_generator.py batch \
    --db .db \
    --instance 1 \
    --template-dir "./templates" \
    --output-dir "./output"

# 试运行（仅打印替换映射）
# 追加 --dry-run

# 严格模式（必填项缺失则中止）
# 追加 --strict
跨法域占位符差异
差异项	大陆法	香港法
分账方式中的角色	"其他方"	"实际控制人"
手动传数区块标记	（手动传数、手动分账适用）	（手动传数、手动分账）
数据来源系统	第二个破折号后无空格	第二个破折号前后均有空格
收款账户	含"开户支行"	含"SWIFT"
违约金	单字段违约金	分为违约金币种+违约金数额
MGU实控人姓名	有带空格和不带空格两个不同key	无此区分

占位符完整定义参见：

大陆法占位符清单 references/PLACEHOLDERS-MAINLAND_v2.md
香港法占位符清单 references/PLACEHOLDERS-HK_v2.md