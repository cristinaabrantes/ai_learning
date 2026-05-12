import sys
import asyncio

from fastmcp import Server

from fabric_api import (
    AzureTokenManager,
    list_users_in_workspace,
    grant_workspace_access,
    revoke_workspace_access,
    ValidationError,
)


# ============================================================================
# CONFIGURATION & SETUP
# ============================================================================

CONFIG_FILE = "config.json"


def load_config_and_engine():
    """Load business rules config and create engine"""
    try:
        from fabric_workspace_agent import (
            BusinessRulesConfig,
            BusinessRulesEngine,
            load_config,
        )
    except ImportError as e:
        print(f"✗ Error importing fabric_workspace_agent: {e}")
        print("  Make sure fabric_workspace_agent.py is in the same directory")
        sys.exit(1)

    try:
        config = load_config()
        engine = BusinessRulesEngine(config)
        return config, engine
    except Exception as e:
        print(f"✗ Failed to load configuration: {e}")
        sys.exit(1)


# ============================================================================
# MCP SERVER INITIALIZATION
# ============================================================================

# Load config once at startup
config, business_rules_engine = load_config_and_engine()
token_manager = AzureTokenManager()

# Initialize fastmcp server
server = Server("fabric-workspace-mcp")


# ============================================================================
# TOOL DEFINITIONS
# ============================================================================

@server.tool()
def list_users(workspace_id: str) -> dict:
    """
    List all users and groups in a Fabric workspace.

    Args:
        workspace_id: The Fabric workspace ID (e.g., 'workspace-finance-001')

    Returns:
        Dictionary with success status, members list, and workspace info
    """
    result = list_users_in_workspace(
        workspace_id=workspace_id,
        engine=business_rules_engine,
        token_manager=token_manager
    )

    return {
        "success": result.success,
        "operation": result.operation,
        "workspace_id": result.workspace_id,
        "message": result.message,
        "error_code": result.error_code,
        "data": result.data,
        "details": result.details,
    }


@server.tool()
def grant_access(
    workspace_id: str,
    principal_email: str,
    role: str,
    requester_role: str = "Contributor"
) -> dict:
    """
    Grant access to a user or group in a Fabric workspace.

    Only Viewer and Contributor roles are allowed by business rules.

    Args:
        workspace_id: The Fabric workspace ID
        principal_email: Email of user or group (e.g., 'user@company.com')
        role: Role to assign (must be 'Viewer' or 'Contributor')
        requester_role: Role of the requester (defaults to 'Contributor')

    Returns:
        Dictionary with success status and operation details
    """
    result = grant_workspace_access(
        workspace_id=workspace_id,
        principal_email=principal_email,
        role=role,
        engine=business_rules_engine,
        token_manager=token_manager,
        requester_role=requester_role
    )

    return {
        "success": result.success,
        "operation": result.operation,
        "workspace_id": result.workspace_id,
        "principal_email": result.principal_email,
        "role": result.role,
        "message": result.message,
        "error_code": result.error_code,
        "details": result.details,
    }


@server.tool()
def revoke_access(workspace_id: str, principal_email: str) -> dict:
    """
    Revoke access for a user or group from a Fabric workspace.

    Cannot revoke access for the workspace owner.

    Args:
        workspace_id: The Fabric workspace ID
        principal_email: Email of user or group to revoke access

    Returns:
        Dictionary with success status and operation details
    """
    result = revoke_workspace_access(
        workspace_id=workspace_id,
        principal_email=principal_email,
        engine=business_rules_engine,
        token_manager=token_manager
    )

    return {
        "success": result.success,
        "operation": result.operation,
        "workspace_id": result.workspace_id,
        "principal_email": result.principal_email,
        "message": result.message,
        "error_code": result.error_code,
        "details": result.details,
    }


@server.tool()
def get_config_info() -> dict:
    """
    Get current configuration info (approved workspaces and allowed roles).

    Useful for understanding what workspaces and roles are available.

    Returns:
        Dictionary with workspaces list and role configuration
    """
    workspaces = [
        {
            "id": ws.id,
            "name": ws.name,
            "owner_email": ws.owner_email
        }
        for ws in config.approved_workspaces
    ]

    return {
        "workspaces": workspaces,
        "allowed_roles": config.allowed_roles,
        "forbidden_roles": config.forbidden_roles,
        "role_hierarchy": config.role_hierarchy,
    }


# ============================================================================
# SERVER STARTUP
# ============================================================================

def main():
    """Start the MCP server"""
    print("\n" + "="*70)
    print("Fabric Workspace MCP Server Starting")
    print("="*70)

    print(f"✓ Loaded {len(config.approved_workspaces)} approved workspaces")
    print(f"✓ Allowed roles: {', '.join(config.allowed_roles)}")
    print(f"✓ Azure token manager initialized")

    print("\n📡 Starting MCP server...")
    print("   Tools available:")
    print("   - list_users: List workspace members")
    print("   - grant_access: Grant Viewer/Contributor access")
    print("   - revoke_access: Remove access")
    print("   - get_config_info: Get workspace and role info")

    print("\n🔗 Configure VS Code Claude extension:")
    print('   Add to settings: "mcpServers": {"fabric-workspace": {...}}')
    print("   See README_MCP.md for detailed setup instructions")
    print("\n" + "="*70 + "\n")

    # Run server with stdio protocol (communicates via stdin/stdout)
    asyncio.run(server.run(sys.stdin.buffer, sys.stdout.buffer))


if __name__ == "__main__":
    main()
