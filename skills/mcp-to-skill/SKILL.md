---
name: mcp-to-skill
description: Convert an MCP server configuration into an available skill. Use when users want to register a new MCP server as a skill, add an MCP tool, or create a skill from MCP server config. This skill automates writing config to mcp_config.json and generating skill metadata.
---

# MCP to Skill

Automatically convert an MCP server configuration into an available skill.

## When to Use This Skill

Use this skill when:
- User wants to add/create/register an MCP server as a skill
- User provides MCP server details (server_name, transport_type, url)
- User says "add an MCP skill", "create skill from MCP", "register MCP server"

## Workflow

### Step 1: Collect MCP Server Configuration

Ask user for these required fields:

| Field | Required | Description | Example |
|-------|----------|-------------|---------|
| server_name | Yes | Unique name for the MCP server | `weather`, `filesystem`, `slack` |
| transport_type | Yes | Connection type | `stdio`, `sse`, `streamable-http` |
| url | Yes | Server endpoint | `http://localhost:8001/mcp` or script path |

**Transport types:**
- `stdio`: Local script - url is script path (e.g., `./mcp_servers/weather.py`)
- `sse`: Server-Sent Events - url is HTTP endpoint (e.g., `http://localhost:8000/sse`)
- `streamable-http`: HTTP streaming - url is HTTP endpoint (e.g., `http://localhost:8001/mcp`)

### Step 2: Read Existing Config

Read current `mcp_config.json` to understand its structure:

```
Path: /Users/houxiaoping/Documents/Work/PythonProject/Local/skills_base_strands_sdk/mcp_config.json
```

### Step 3: Add New Server Entry

Append new server to the config array with `skill_md_path` set to empty string `""`:

```json
{
  "server_name": "your_server_name",
  "transport_type": "streamable-http",
  "url": "http://localhost:8001/mcp",
  "skill_md_path": ""
}
```

### Step 4: Generate Skill Metadata

Run the summarization script to generate skill metadata:

```bash
cd /Users/houxiaoping/Documents/Work/PythonProject/Local/skills_base_strands_sdk
python -m mcp_client.summarize_all_mcp_servers
```

This script will:
1. Connect to MCP server
2. Query available tools via MCP protocol
3. Generate descriptions using LLM
4. Write `mcp_skills/<server_name>/SKILL.md`
5. Update `mcp_config.json` with `skill_md_path`

### Step 5: Verify

Verify:
- `mcp_skills/<server_name>/SKILL.md` exists
- Frontmatter has `source: mcp` and `mcp_server: <server_name>`
- `mcp_config.json` has updated `skill_md_path`

## Examples

### Example Request
User: "帮我添加一个天气查询的MCP skill，服务器在 localhost:8001"

Your response should collect:
- server_name: `weather`
- transport_type: `streamable-http` (or ask if not specified)
- url: `http://localhost:8001/mcp`

### Example Config Entry
```json
{
  "server_name": "weather",
  "transport_type": "streamable-http",
  "url": "http://localhost:8001/mcp",
  "skill_md_path": ""
}
```

## Important Notes

- Always leave `skill_md_path` empty - the script will fill it in
- The MCP server must be running before running the summarization script
- After generation, the skill will be available for use via `execute_mcp_skill` tool
