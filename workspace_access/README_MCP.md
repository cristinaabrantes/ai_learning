# Fabric Workspace Access MCP PoC

FastMCP server for managing Microsoft Fabric workspace access via VS Code Claude extension.

## Quick Start (10 minutes)

### 1. Install & Setup
```bash
cd workspace_access
pip install -r requirements.txt
cp .env.example .env
# Edit .env: add your AZURE_OPENAI_ENDPOINT
az login
```

### 2. Start MCP Server
```bash
python mcp_server.py
```
Keep this terminal open.

### 3. Configure VS Code
Open VS Code settings (Ctrl+, or Cmd+,), search "claude mcp", add this JSON:

```json
"mcpServers": {
  "fabric-workspace": {
    "type": "stdio",
    "command": "python",
    "args": ["/full/path/to/workspace_access/mcp_server.py"]
  }
}
```
⚠️ Use full path, not relative.

### 4. Reload VS Code
Close Claude chat tabs → Cmd+Shift+P → "Reload Window" → Open new Claude chat.

### 5. Test
Type in Claude: `List all users in the Development workspace`

## Configuration

Edit **config.json** with your workspaces:
```json
{
  "approved_workspaces": [
    {"id": "workspace-id", "name": "Development", "owner_email": "owner@company.com"}
  ],
  "allowed_roles": ["Viewer", "Contributor"],
  "forbidden_roles": ["Admin", "Member"]
}
```

## Available Tools

**list_users(workspace_id)** - List workspace members  
**grant_access(workspace_id, principal_email, role)** - Grant Viewer/Contributor access  
**revoke_access(workspace_id, principal_email)** - Remove access  
**get_config_info()** - Get current configuration

## Claude Prompts

```
# List users
List all users in the Development workspace

# Grant access
Grant john@company.com Contributor access to Development

# Revoke access
Remove jane@company.com from Development

# Get config
Show me the configuration
```

## Troubleshooting

| Error | Fix |
|-------|-----|
| "Failed to acquire Azure token" | Run `az login` |
| MCP server won't start | Check Python 3.10+, run `pip install -r requirements.txt` |
| Claude can't find MCP | Check full path in VS Code settings, reload window |
| "WORKSPACE_NOT_APPROVED" | Add workspace to config.json |
| "FORBIDDEN_ROLE" | Use Viewer or Contributor only |
| "AZURE_AUTH_ERROR" | Ensure `az login` succeeds: `az account show` |

## Architecture

```
VS Code Claude Chat
        ↓
FastMCP Server (localhost)
        ↓
Business Rules Engine (validation)
        ↓
Fabric REST API (Azure)
```

## Cost: Claude Haiku (Recommended)

- Input: $0.80/M tokens
- Output: $2.40/M tokens
- **Why**: Structured tasks like workspace management don't need expensive models

## Files

- **mcp_server.py** - FastMCP server
- **fabric_api.py** - Fabric REST API operations
- **fabric_workspace_agent.py** - Business rules engine
- **config.json** - Workspace & role configuration
- **requirements.txt** - Dependencies (fastmcp, requests, pydantic, azure-identity)
- **.env** - Your Azure credentials (create from .env.example)

## Production Deployment

When ready to move from local to Azure:

1. Deploy to Azure Container Instance
2. Use Azure Managed Identity instead of `az login`
3. Store config.json in Azure Storage
4. Update VS Code to connect to cloud endpoint
5. Add authentication, audit logging, rate limiting

## Support

For issues:
1. Check terminal output where `mcp_server.py` runs
2. Verify Azure auth: `az account show`
3. Test Fabric API manually in fabric_api.py
4. Verify config.json syntax: `python -m json.tool config.json`
