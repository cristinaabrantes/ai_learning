#!/usr/bin/env python3
"""
Fabric REST API Client & Azure Token Management
==============================================

Handles all Fabric API calls and Azure authentication.
"""

import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import requests

from pydantic import BaseModel, Field


# ============================================================================
# CONSTANTS
# ============================================================================

AZURE_TOKEN_CACHE = ".azure_token_cache"
TOKEN_EXPIRY_FILE = ".token_expiry"


# ============================================================================
# DATA MODELS
# ============================================================================

class ToolResponse(BaseModel):
    """Standardized response format for all tools"""
    success: bool
    operation: str  # list_users | grant_access | revoke_access
    workspace_id: Optional[str] = None
    principal_email: Optional[str] = None
    role: Optional[str] = None
    message: str
    error_code: Optional[str] = None
    details: Optional[dict] = None
    data: Optional[dict] = None  # For list_users, contains member list


class ValidationError(Exception):
    """Custom exception for validation errors"""
    def __init__(self, error_code: str, message: str, details: dict = None):
        self.error_code = error_code
        self.message = message
        self.details = details or {}
        super().__init__(message)


# ============================================================================
# AZURE TOKEN MANAGER
# ============================================================================

class AzureTokenManager:
    """Manages Azure authentication token lifecycle"""

    def __init__(self):
        self.token = None
        self.expiry = None
        self.load_cached_token()

    def load_cached_token(self):
        """Load token from cache if it exists and is still valid"""
        if Path(AZURE_TOKEN_CACHE).exists() and Path(TOKEN_EXPIRY_FILE).exists():
            with open(AZURE_TOKEN_CACHE, "r") as f:
                self.token = f.read().strip()
            with open(TOKEN_EXPIRY_FILE, "r") as f:
                expiry_str = f.read().strip()
                self.expiry = datetime.fromisoformat(expiry_str)

            if self.is_token_valid():
                print(f"✓ Loaded cached Azure token (expires: {self.expiry})")
                return

        self.token = None
        self.expiry = None

    def is_token_valid(self) -> bool:
        """Check if current token is valid (not expired)"""
        if not self.token or not self.expiry:
            return False
        # Refresh if expiry is within 5 minutes
        return datetime.now() < (self.expiry - timedelta(minutes=5))

    def acquire_token(self) -> str:
        """Acquire new token via Azure CLI"""
        if self.is_token_valid():
            print(f"✓ Using valid cached token")
            return self.token

        print("→ Acquiring new Azure token via CLI...")
        try:
            # Use Azure CLI to get token
            result = subprocess.run(
                ["az", "account", "get-access-token", "--query", "accessToken", "-o", "tsv"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.token = result.stdout.strip()

            # Calculate expiry (Azure tokens are valid for 1 hour)
            self.expiry = datetime.now() + timedelta(hours=1)

            # Cache the token
            with open(AZURE_TOKEN_CACHE, "w") as f:
                f.write(self.token)
            with open(TOKEN_EXPIRY_FILE, "w") as f:
                f.write(self.expiry.isoformat())

            print(f"✓ Token acquired successfully (expires: {self.expiry})")
            return self.token

        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            raise ValidationError(
                error_code="AZURE_AUTH_ERROR",
                message="Failed to acquire Azure token. Make sure Azure CLI is installed and you're logged in (run 'az login')",
                details={"error": str(e)}
            )


# ============================================================================
# FABRIC API TOOLS
# ============================================================================

def list_users_in_workspace(
    workspace_id: str,
    engine,  # BusinessRulesEngine
    token_manager: AzureTokenManager
) -> ToolResponse:
    """
    List all users and groups in a Fabric workspace.

    Calls the Fabric API:
    GET /workspaces/{workspace_id}/members

    Requires: Azure authentication via 'az login'
    """
    try:
        # Validate workspace
        workspace = engine.validate_workspace(workspace_id)

        # Acquire Azure token
        token = token_manager.acquire_token()

        # Call Fabric API
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.get(
            f"https://api.fabric.microsoft.com/v1/workspaces/{workspace_id}/members",
            headers=headers,
            timeout=10
        )
        response.raise_for_status()
        api_members = response.json().get("value", [])

        # Transform to expected format
        members = []
        for member in api_members:
            members.append({
                "email": member.get("emailAddress", ""),
                "role": member.get("groupUserAccessRight", ""),
                "type": member.get("principalType", "")
            })

        return ToolResponse(
            success=True,
            operation="list_users",
            workspace_id=workspace_id,
            message=f"Found {len(members)} members in workspace '{workspace.name}'",
            data={"members": members, "workspace_name": workspace.name, "count": len(members)}
        )

    except ValidationError as e:
        return ToolResponse(
            success=False,
            operation="list_users",
            workspace_id=workspace_id,
            message=e.message,
            error_code=e.error_code,
            details=e.details
        )
    except requests.RequestException as e:
        return ToolResponse(
            success=False,
            operation="list_users",
            workspace_id=workspace_id,
            message=f"API request failed: {str(e)}",
            error_code="API_ERROR",
            details={"exception": type(e).__name__}
        )
    except Exception as e:
        return ToolResponse(
            success=False,
            operation="list_users",
            workspace_id=workspace_id,
            message=f"Unexpected error: {str(e)}",
            error_code="INTERNAL_ERROR",
            details={"exception": type(e).__name__}
        )


def grant_workspace_access(
    workspace_id: str,
    principal_email: str,
    role: str,
    engine,  # BusinessRulesEngine
    token_manager: AzureTokenManager,
    requester_role: str = "Contributor"  # In production, from actual user context
) -> ToolResponse:
    """
    Grant access to a user or group in a Fabric workspace.

    Calls the Fabric API:
    POST /workspaces/{workspace_id}/members
    Body: {"emailAddress": principal_email, "groupUserAccessRight": role}

    Validates:
    - Workspace is approved
    - Role is allowed (not Admin/Member)
    - Requester has permission for role hierarchy
    - Principal email is valid format

    Requires: Azure authentication via 'az login'
    """
    try:
        # Validate workspace
        workspace = engine.validate_workspace(workspace_id)

        # Validate role
        engine.validate_role(role)

        # Validate role hierarchy (requester can grant this role)
        engine.validate_role_hierarchy(requester_role, role)

        # Validate email format
        engine.validate_principal_email(principal_email)

        # Acquire Azure token
        token = token_manager.acquire_token()

        # Call Fabric API
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.post(
            f"https://api.fabric.microsoft.com/v1/workspaces/{workspace_id}/members",
            headers=headers,
            json={"emailAddress": principal_email, "groupUserAccessRight": role},
            timeout=10
        )
        response.raise_for_status()

        return ToolResponse(
            success=True,
            operation="grant_access",
            workspace_id=workspace_id,
            principal_email=principal_email,
            role=role,
            message=f"Successfully granted {role} access to {principal_email} in '{workspace.name}'"
        )

    except ValidationError as e:
        return ToolResponse(
            success=False,
            operation="grant_access",
            workspace_id=workspace_id,
            principal_email=principal_email,
            role=role,
            message=e.message,
            error_code=e.error_code,
            details=e.details
        )
    except requests.RequestException as e:
        return ToolResponse(
            success=False,
            operation="grant_access",
            workspace_id=workspace_id,
            principal_email=principal_email,
            role=role,
            message=f"API request failed: {str(e)}",
            error_code="API_ERROR",
            details={"exception": type(e).__name__}
        )
    except Exception as e:
        return ToolResponse(
            success=False,
            operation="grant_access",
            workspace_id=workspace_id,
            principal_email=principal_email,
            role=role,
            message=f"Unexpected error: {str(e)}",
            error_code="INTERNAL_ERROR",
            details={"exception": type(e).__name__}
        )


def revoke_workspace_access(
    workspace_id: str,
    principal_email: str,
    engine,  # BusinessRulesEngine
    token_manager: AzureTokenManager
) -> ToolResponse:
    """
    Remove access for a user or group from a Fabric workspace.

    Calls the Fabric API:
    DELETE /workspaces/{workspace_id}/members/{principal_email}

    Validates:
    - Workspace is approved
    - Principal email is valid format
    - Principal is not workspace owner

    Requires: Azure authentication via 'az login'
    """
    try:
        # Validate workspace
        workspace = engine.validate_workspace(workspace_id)

        # Validate email format
        engine.validate_principal_email(principal_email)

        # Check if trying to revoke owner access
        if principal_email == workspace.owner_email:
            raise ValidationError(
                error_code="CANNOT_REVOKE_OWNER",
                message=f"Cannot revoke access from workspace owner",
                details={"workspace_owner": workspace.owner_email}
            )

        # Acquire Azure token
        token = token_manager.acquire_token()

        # Call Fabric API
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.delete(
            f"https://api.fabric.microsoft.com/v1/workspaces/{workspace_id}/members/{principal_email}",
            headers=headers,
            timeout=10
        )
        response.raise_for_status()

        return ToolResponse(
            success=True,
            operation="revoke_access",
            workspace_id=workspace_id,
            principal_email=principal_email,
            message=f"Successfully revoked access for {principal_email} from '{workspace.name}'"
        )

    except ValidationError as e:
        return ToolResponse(
            success=False,
            operation="revoke_access",
            workspace_id=workspace_id,
            principal_email=principal_email,
            message=e.message,
            error_code=e.error_code,
            details=e.details
        )
    except requests.RequestException as e:
        return ToolResponse(
            success=False,
            operation="revoke_access",
            workspace_id=workspace_id,
            principal_email=principal_email,
            message=f"API request failed: {str(e)}",
            error_code="API_ERROR",
            details={"exception": type(e).__name__}
        )
    except Exception as e:
        return ToolResponse(
            success=False,
            operation="revoke_access",
            workspace_id=workspace_id,
            principal_email=principal_email,
            message=f"Unexpected error: {str(e)}",
            error_code="INTERNAL_ERROR",
            details={"exception": type(e).__name__}
        )
