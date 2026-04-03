# Contract Generator Skill

自动生成联营协议和条款清单的 Skill，支持中国大陆和香港两种法律体系。

## 快速开始

### 1. 安装依赖

```bash
source .venv/bin/activate
uv pip install python-docx
```

### 2. 复制模板文件

```bash
cp /Users/houxiaoping/Documents/Work/PythonProject/GitProject/mcexp/legal-afu/upload/*.docx \
   skills/contract-generator/templates/
```

### 3. 使用方式

#### 方式一：自然语言请求

```
帮我生成一个与上海餐饮公司的联营协议，投资 500 万，分成 20%
```

#### 方式二：结构化输入

```json
{
  "jurisdiction": "mainland",
  "document_type": "joint_operating_agreement",
  "data": {
    "滴灌通签约主体名称": "深圳滴灌通微联科技有限公司",
    "滴灌通签约主体统一社会信用代码": "91440300MA5XXXXX",
    ...
  }
}
```

#### 方式三：问答式

Skill 会主动询问缺失的信息，引导你完成合同生成。

## 脚本说明

### 提取模板变量

```bash
python scripts/extract_template_vars.py \
  --template templates/联营协议 - 大陆-MCILC260311.docx
```

### 填充模板

```bash
python scripts/fill_template.py \
  --template templates/联营协议 - 大陆-MCILC260311.docx \
  --data '{"滴灌通签约主体名称": "XX 公司", ...}' \
  --output output/联营协议.docx
```

或从文件读取数据：

```bash
python scripts/fill_template.py \
  --template templates/联营协议 - 大陆-MCILC260311.docx \
  --data-file data.json \
  --output output/联营协议.docx
```

### 转换为 PDF

```bash
python scripts/convert_to_pdf.py \
  --input output/联营协议.docx \
  --output output/联营协议.pdf
```

**注意：** PDF 转换需要安装 LibreOffice：
```bash
brew install libreoffice  # macOS
```

## 输出示例

生成的文件将保存在指定路径，文件名格式：
- `联营协议_MGU 名称_日期.docx`
- `条款清单_MGU 名称_日期.docx`

## 法律免责声明

本技能生成的文档仅供参考，不构成法律意见或建议。在使用任何生成的文档之前，应当由合格的专业人士（如律师）进行审查。
