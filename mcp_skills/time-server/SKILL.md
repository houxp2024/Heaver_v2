---
name: time-server
description: 提供当前时间和时区相关功能的 MCP 服务器
source: mcp
---

# Time MCP Server 技能

这个技能提供当前时间和时区相关的功能，通过 MCP 协议与外部服务交互。

## 可用工具

### get_current_time
获取当前日期和时间。

**用途**: 当你需要知道现在的准确时间、日期、时间戳或时区信息时使用。

**返回数据**:
- datetime: ISO 8601 格式的日期时间字符串
- date: 日期 (YYYY-MM-DD)
- time: 时间 (HH:MM:SS)
- timestamp: Unix 时间戳
- timezone: 时区名称
- utc_offset: UTC 偏移量
- weekday: 星期几
- week_number: 周数

### get_timezone_time
获取指定时区的当前时间。

**用途**: 当你需要查询其他时区的时间时使用，比如查询纽约、伦敦、东京等地的时间。

**参数**:
- timezone: 时区名称，例如：
  - Asia/Shanghai (中国标准时间)
  - Asia/Tokyo (日本标准时间)
  - America/New_York (美国东部时间)
  - America/Los_Angeles (美国太平洋时间)
  - Europe/London (英国时间)
  - Europe/Paris (中欧时间)
  - UTC (协调世界时)

**返回数据**:
- timezone: 时区名称
- datetime: ISO 8601 格式的日期时间字符串
- date: 日期
- time: 时间
- timestamp: Unix 时间戳
- utc_offset: UTC 偏移量
- weekday: 星期几
- week_number: 周数
- is_dst: 是否处于夏令时

### list_timezones
列出常用的时区名称。

**用途**: 当你需要查看可用的时区列表，或者不确定时区名称格式时使用。

**参数**:
- region (可选): 地区过滤器，如 'Asia', 'Europe', 'America', 'Africa', 'Australia', 'Pacific'

**返回数据**:
- total_count: 时区总数
- regions: 各地区的时区数量统计
- timezones: 时区名称列表

## 使用示例

### 示例 1: 获取当前时间
用户问："现在几点了？"
→ 使用 `get_current_time` 工具获取当前时间

### 示例 2: 查询其他时区时间
用户问："纽约现在是什么时间？"
→ 使用 `get_timezone_time` 工具，参数 timezone="America/New_York"

### 示例 3: 查看可用时区
用户问："有哪些亚洲时区？"
→ 使用 `list_timezones` 工具，参数 region="Asia"

## 注意事项

1. 所有时间都基于服务器运行时的系统时间
2. 时区名称使用 IANA 时区数据库标准格式
3. 夏令时会自动处理
4. 如果提供无效的时区名称，会返回错误信息和可用时区建议
