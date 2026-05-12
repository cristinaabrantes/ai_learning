# Step-by-Step: Setup and Test Locally

Complete guide to run your Fabric Workspace MCP locally and verify it works.

**Estimated Time**: 30 minutes  
**Difficulty**: Beginner-friendly

---

## STEP 1: Verify Prerequisites (5 minutes)

### Check Python
```bash
python --version
```
**Expected**: Python 3.10 or higher  
**If missing**: Download from [python.org](https://python.org)

### Check Azure CLI
```bash
az --version
```
**Expected**: Version info displayed  
**If missing**: Download from [aka.ms/cli](https://aka.ms/cli)

### Check VS Code
```bash
code --version
```
**Expected**: Version number  
**If missing**: Download from [code.visualstudio.com](https://code.visualstudio.com)

### Verify Claude Extension in VS Code
1. Open VS Code
2. Go to Extensions (Ctrl+Shift+X)
3. Search "Claude"
4. Should see "Claude" extension installed
5. If not installed: Click "Install"

---

## STEP 2: Navigate to Project (2 minutes)

Open terminal/command prompt and go to your project:

**Windows (Command Prompt)**:
```cmd
cd C:\Users\crist\OneDrive\Documento\Documentos\AI\cursos\claude 101 - deeplearningai\ai_learning\workspace_access
```

**Mac/Linux (Terminal)**:
```bash
cd ~/OneDrive/Documento/Documentos/AI/cursos/claude\ 101\ -\ deeplearningai/ai_learning/workspace_access
```

**Verify you're in the right folder**:
```bash
ls -la
# Should see: mcp_server.py, fabric_api.py, config.json, requirements.txt
```

---

## STEP 3: Create Environment File (2 minutes)

Create `.env` from template:

```bash
cp .env.example .env
```

**Verify file created**:
```bash
cat .env
```

**Expected output**:
```
# Azure Authentication for Fabric API Access
# This uses Azure CLI authentication (az login), so credentials are NOT stored here
...
```

---

## STEP 4: Install Python Dependencies (5 minutes)

```bash
pip install -r requirements.txt
```

**Expected output**:
```
Collecting fastmcp>=0.1.0
Collecting requests>=2.31.0
...
Successfully installed fastmcp requests pydantic azure-identity python-dotenv
```

**Verify installation**:
```bash
pip list | grep -E "fastmcp|requests|pydantic|azure-identity"
```

Should show all 4+ packages.

---

## STEP 5: Azure Authentication (3 minutes)

Login to Azure:

```bash
az login
```

**What happens**:
1. Browser opens
2. You authenticate with your Azure account
3. Terminal shows: "You have logged in successfully."

**Verify authentication**:
```bash
az account show
```

**Expected output** (shows your account):
```json
{
  "cloudName": "AzureCloud",
  "id": "...",
  "isDefault": true,
  "name": "Your Subscription Name",
  "state": "Enabled",
  "tenantId": "...",
  "user": {
    "name": "your-email@company.com",
    "type": "user"
  }
}
```

✅ **If you see this, Azure is properly configured!**

---

## STEP 6: Verify Config File (2 minutes)

Check that `config.json` has your workspaces:

```bash
cat config.json
```

**Expected output**:
```json
{
  "approved_workspaces": [
    {
      "id": "fd2a6af8-cdac-4eda-94ce-e4226517b2xx",
      "name": "Development",
      "owner_email": "..."
    }
  ],
  "allowed_roles": ["Viewer", "Contributor"]
}
```

**⚠️ IMPORTANT**: These workspace IDs must match your actual Fabric workspace IDs.

If you don't know your workspace ID:
1. Go to Microsoft Fabric (app.powerbi.com)
2. Click on a workspace
3. Look at the URL: `https://app.powerbi.com/groups/{WORKSPACE-ID}/`
4. Copy the WORKSPACE-ID and update `config.json`

---

## STEP 7: Start MCP Server (2 minutes)

**Keep this terminal open** for the duration of testing.

```bash
python mcp_server.py
```

**Expected output**:
```
======================================================================
Fabric Workspace MCP Server Starting
======================================================================
✓ Loaded 2 approved workspaces
✓ Allowed roles: Viewer, Contributor
✓ Azure token manager initialized

📡 Starting MCP server...
   Tools available:
   - list_users: List workspace members
   - grant_access: Grant Viewer/Contributor access
   - revoke_access: Remove access
   - get_config_info: Get workspace and role info

🔗 Configure VS Code Claude extension:
   Add to settings: "mcpServers": {"fabric-workspace": {...}}
   See README_MCP.md for detailed setup instructions

======================================================================
```

✅ **Server is running!**

---

## STEP 8: Configure VS Code (5 minutes)

### 8a. Open VS Code Settings
1. Press `Ctrl+,` (Windows/Linux) or `Cmd+,` (Mac)
2. Settings window opens

### 8b. Search for Claude Settings
1. In search box, type: `claude`
2. Look for section: **Claude › MCP Servers**

### 8c. Add MCP Server Configuration

Find the JSON configuration area and add:

```json
"mcpServers": {
  "fabric-workspace": {
    "type": "stdio",
    "command": "python",
    "args": [
      "C:\\Users\\crist\\OneDrive\\Documento\\Documentos\\AI\\cursos\\claude 101 - deeplearningai\\ai_learning\\workspace_access\\mcp_server.py"
    ]
  }
}
```

**⚠️ IMPORTANT**: Replace the path with your actual full path to `mcp_server.py`

**On Mac**, path looks like:
```json
"/Users/username/OneDrive/Documento/.../workspace_access/mcp_server.py"
```

### 8d. Reload VS Code
1. Press `Ctrl+Shift+P` (Windows/Linux) or `Cmd+Shift+P` (Mac)
2. Type: `Reload Window`
3. Press Enter
4. VS Code reloads

---

## STEP 9: Verify MCP in VS Code (2 minutes)

### 9a. Open Claude Chat
1. In VS Code, open Command Palette (`Ctrl+Shift+P`)
2. Type: `Claude: Start Chat`
3. New Claude chat opens

### 9b. Check MCP is Connected
At the top of the Claude chat window, you should see:
- "fabric-workspace" listed as an available MCP server
- Status shows "Connected" or similar indicator

**If you don't see it**:
- Check that mcp_server.py is still running in your terminal
- Check the path in VS Code settings is correct
- Reload VS Code again

---

## STEP 10: Run Your First Test (3 minutes)

### Test 1: Get Configuration

In Claude chat, type:
```
Get the current configuration
```

**Expected response** from Claude:
```
{
  "workspaces": [
    {"id": "fd2a6af8...", "name": "Development", "owner_email": "..."}
  ],
  "allowed_roles": ["Viewer", "Contributor"],
  "forbidden_roles": ["Admin", "Member"]
}
```

✅ **MCP is working!**

### Test 2: List Users

In Claude chat, type:
```
List all users in the Development workspace
```

**Expected response**:
```
Successfully fetched [N] members in workspace 'Development':
- user1@company.com (Contributor)
- user2@company.com (Viewer)
...
```

✅ **API connection is working!**

### Test 3: Grant Access

In Claude chat, type:
```
Grant test.user@company.com Viewer access to the Development workspace
```

**Expected response**:
```
Successfully granted Viewer access to test.user@company.com in 'Development'
```

✅ **Grant operation works!**

### Test 4: Verify the Grant

In Claude chat, type:
```
List all users in the Development workspace again
```

**Expected**:
- `test.user@company.com` now appears with `Viewer` role

✅ **Verification works!**

### Test 5: Revoke Access

In Claude chat, type:
```
Remove test.user@company.com from the Development workspace
```

**Expected response**:
```
Successfully revoked access for test.user@company.com from 'Development'
```

✅ **Revoke works!**

### Test 6: Error Handling

In Claude chat, type:
```
Grant someone@company.com Admin access to Development
```

**Expected error**:
```
Error: FORBIDDEN_ROLE
Role 'Admin' is not allowed in this system
Allowed roles: Viewer, Contributor
```

✅ **Business rules are enforced!**

---

## STEP 11: Check Terminal Logs (ongoing)

Look at the terminal where `mcp_server.py` is running. You should see logs like:

```
→ Executing tool: list_users
  Args: {"workspace_id": "fd2a6af8..."}
  Result: Found 5 members in workspace 'Development'

→ Executing tool: grant_access
  Args: {"workspace_id": "fd2a6af8...", "principal_email": "test@company.com", "role": "Viewer"}
  Result: Successfully granted Viewer access...
```

This confirms the MCP is receiving and processing requests.

---

## SUCCESS CHECKLIST ✅

You've successfully set up the MCP if:

- [x] Python, Azure CLI, VS Code all installed
- [x] Dependencies installed with `pip install -r requirements.txt`
- [x] `az account show` displays your Azure account
- [x] `python mcp_server.py` starts without errors
- [x] VS Code Claude shows "fabric-workspace" MCP connected
- [x] Test 1 (Get Config) works
- [x] Test 2 (List Users) works
- [x] Test 3 (Grant Access) works
- [x] Test 4 (Verify Grant) works
- [x] Test 5 (Revoke Access) works
- [x] Test 6 (Error Handling) shows expected error

---

## TROUBLESHOOTING

### ❌ "Failed to acquire Azure token"
```bash
az login
az account show
```
Then restart `mcp_server.py`

### ❌ MCP not found in VS Code
1. Check full path in VS Code settings (not relative path)
2. Verify mcp_server.py is still running
3. Reload VS Code window
4. Check VS Code output panel for errors

### ❌ "WORKSPACE_NOT_APPROVED"
1. Get your actual Fabric workspace ID from app.powerbi.com
2. Update config.json with correct ID
3. Restart mcp_server.py

### ❌ "AZURE_AUTH_ERROR"
```bash
az login
# Then stop and restart mcp_server.py
```

### ❌ "python: command not found"
Add Python to PATH or use `python3` instead:
```bash
python3 mcp_server.py
```

---

## NEXT STEPS

Once everything works:

1. **Customize** - Update config.json with your actual workspaces
2. **Test more** - Try grant/revoke with real users
3. **Monitor** - Watch the MCP terminal for API calls
4. **Extend** - Add more Fabric API operations if needed
5. **Deploy** - Move from local to Azure when ready

---

**You now have a working Fabric Workspace MCP! 🎉**

Questions? Check README_MCP.md or look at MCP server logs in the terminal.
