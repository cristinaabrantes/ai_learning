#!/usr/bin/env python3
"""
Fabric Workspace Access Management PoC Agent
============================================

OpenAI agent that manages Fabric workspace access using function calling
and business rule validation.

"""

import json
import os
import sys
from pathlib import Path
from typing import Optional

from azure.openai import AzureOpenAI
from azure.identity import DefaultAzureCredential
from pydantic import BaseModel, Field
from dotenv import load_dotenv

from fabric_api import (
    AzureTokenManager,
    ToolResponse,
    ValidationError,
    list_users_in_workspace,
    grant_workspace_access,
    revoke_workspace_access
)


# ============================================================================
# CONFIGURATION & CONSTANTS
# ============================================================================

# Load .env file
load_dotenv()

MODEL = "gpt-4o-mini"  # Deployment name in Azure OpenAI
CONFIG_FILE = "config.json"
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")


# ============================================================================
# DATA MODELS
# ============================================================================

class ApprovedWorkspace(BaseModel):
    """Represents an approved Fabric workspace"""
    id: str = Field(..., description="Workspace ID in Fabric")
    name: str = Field(..., description="Display name")
    owner_email: str = Field(..., description="Email of workspace owner")


class BusinessRulesConfig(BaseModel):
    """Business rules for access management"""
    approved_workspaces: list[ApprovedWorkspace]
    role_hierarchy: dict[str, int]  # Role -> priority level
    forbidden_roles: list[str]  # Roles that cannot be assigned
    allowed_roles: list[str]  # Roles that can be assigned


# ============================================================================
# BUSINESS RULES ENGINE
# ============================================================================

class BusinessRulesEngine:
    """Validates requests against business rules"""

    def __init__(self, config: BusinessRulesConfig):
        self.config = config
        self.workspace_map = {ws.id: ws for ws in config.approved_workspaces}

    def validate_workspace(self, workspace_id: str) -> ApprovedWorkspace:
        """Validate workspace is in approved list"""
        if workspace_id not in self.workspace_map:
            raise ValidationError(
                error_code="WORKSPACE_NOT_APPROVED",
                message=f"Workspace '{workspace_id}' is not in the approved list",
                details={
                    "provided_workspace": workspace_id,
                    "approved_workspaces": list(self.workspace_map.keys())
                }
            )
        return self.workspace_map[workspace_id]

    def validate_role(self, role: str):
        """Validate role is allowed"""
        if role in self.config.forbidden_roles:
            raise ValidationError(
                error_code="FORBIDDEN_ROLE",
                message=f"Role '{role}' is not allowed in this system",
                details={
                    "provided_role": role,
                    "allowed_roles": self.config.allowed_roles,
                    "forbidden_roles": self.config.forbidden_roles
                }
            )

        if role not in self.config.allowed_roles:
            raise ValidationError(
                error_code="INVALID_ROLE",
                message=f"Role '{role}' is not recognized",
                details={
                    "provided_role": role,
                    "allowed_roles": self.config.allowed_roles
                }
            )

    def validate_role_hierarchy(self, requester_role: str, requested_role: str):
        """Validate requester has permission to grant requested role"""
        requester_level = self.config.role_hierarchy.get(requester_role, 0)
        requested_level = self.config.role_hierarchy.get(requested_role, 0)

        if requester_level < requested_level:
            raise ValidationError(
                error_code="ROLE_HIERARCHY_VIOLATION",
                message=f"Your role '{requester_role}' cannot grant '{requested_role}' access",
                details={
                    "requester_role": requester_role,
                    "requested_role": requested_role,
                    "requester_level": requester_level,
                    "requested_level": requested_level,
                }
            )

    def validate_principal_email(self, email: str):
        """Basic email format validation"""
        if not email or "@" not in email:
            raise ValidationError(
                error_code="INVALID_EMAIL",
                message=f"Invalid email format: '{email}'",
                details={"provided_email": email}
            )


# ============================================================================
# CONFIGURATION LOADER
# ============================================================================

def load_config() -> BusinessRulesConfig:
    """Load business rules from config.json"""
    if not Path(CONFIG_FILE).exists():
        print(f"Config file '{CONFIG_FILE}' not found!")
        print("Creating example config...")
        create_example_config()
        sys.exit(1)

    with open(CONFIG_FILE, "r") as f:
        config_data = json.load(f)

    try:
        config = BusinessRulesConfig(**config_data)
        print(f"Loaded config with {len(config.approved_workspaces)} workspaces")
        return config
    except Exception as e:
        raise ValidationError(
            error_code="CONFIG_ERROR",
            message=f"Failed to parse config.json: {str(e)}"
        )


def create_example_config():
    """Create example config.json for reference"""
    example = {
        "approved_workspaces": [
            {
                "id": "workspace-finance-001",
                "name": "Finance",
                "owner_email": "finance-owner@company.com"
            },
            {
                "id": "workspace-hr-001",
                "name": "HR",
                "owner_email": "hr-owner@company.com"
            }
        ],
        "role_hierarchy": {
            "Viewer": 1,
            "Contributor": 2,
            "Member": 3,
            "Admin": 4
        },
        "forbidden_roles": ["Admin", "Member"],
        "allowed_roles": ["Viewer", "Contributor"]
    }

    with open(CONFIG_FILE, "w") as f:
        json.dump(example, f, indent=2)

    print(f"✓ Created example {CONFIG_FILE}")


# ============================================================================
# TOOL DEFINITIONS FOR OPENAI
# ============================================================================

def get_tools_schema() -> list[dict]:
    """Define tools in OpenAI function calling format"""
    return [
        {
            "type": "function",
            "function": {
                "name": "list_users_in_workspace",
                "description": "List all users and groups in a Fabric workspace with their roles",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "workspace_id": {
                            "type": "string",
                            "description": "The Fabric workspace ID (e.g., 'workspace-finance-001')"
                        }
                    },
                    "required": ["workspace_id"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "grant_workspace_access",
                "description": "Grant access to a user or group in a Fabric workspace. Only Viewer and Contributor roles are allowed.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "workspace_id": {
                            "type": "string",
                            "description": "The Fabric workspace ID"
                        },
                        "principal_email": {
                            "type": "string",
                            "description": "Email of user or group to grant access (e.g., 'user@company.com' or 'group@company.com')"
                        },
                        "role": {
                            "type": "string",
                            "enum": ["Viewer", "Contributor"],
                            "description": "Role to assign (only Viewer or Contributor allowed, no Admin or Member)"
                        }
                    },
                    "required": ["workspace_id", "principal_email", "role"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "revoke_workspace_access",
                "description": "Remove access for a user or group from a Fabric workspace",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "workspace_id": {
                            "type": "string",
                            "description": "The Fabric workspace ID"
                        },
                        "principal_email": {
                            "type": "string",
                            "description": "Email of user or group to revoke access"
                        }
                    },
                    "required": ["workspace_id", "principal_email"]
                }
            }
        }
    ]


# ============================================================================
# AGENT (ROUTER LOGIC)
# ============================================================================

class FabricWorkspaceAgent:
    """Azure OpenAI agent for Fabric workspace access management"""

    def __init__(self, config: BusinessRulesConfig, token_manager: AzureTokenManager):
        if not AZURE_OPENAI_ENDPOINT:
            raise ValueError(
                "AZURE_OPENAI_ENDPOINT not set. Please configure in .env file.\n"
                "Example: AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com"
            )

        # Use Azure AD authentication (from 'az login')
        credential = DefaultAzureCredential()
        self.client = AzureOpenAI(
            api_version=AZURE_OPENAI_API_VERSION,
            azure_endpoint=AZURE_OPENAI_ENDPOINT,
            azure_ad_token_provider=credential.get_token
        )
        self.config = config
        self.engine = BusinessRulesEngine(config)
        self.token_manager = token_manager
        self.tools = get_tools_schema()

        self.system_prompt = f"""You are a helpful assistant that manages Fabric workspace access.

APPROVED WORKSPACES:
{json.dumps([{"id": ws.id, "name": ws.name} for ws in config.approved_workspaces], indent=2)}

RULES:
1. You can only manage access in approved workspaces
2. Only Viewer and Contributor roles are allowed (no Admin or Member)
3. You can grant/revoke access for users and groups (email addresses only)
4. Always validate your inputs before calling tools

VALID OPERATIONS:
- List all users in a workspace
- Grant Viewer or Contributor access to a user/group
- Revoke access for a user/group

When the user makes a request, identify the operation they want and call the appropriate tool.
Always explain what action you're taking."""

    def handle_tool_calls(self, tool_calls, messages: list) -> list:
        """Execute tool calls and append results to messages"""
        for tool_call in tool_calls:
            function_name = tool_call.function.name
            function_args = json.loads(tool_call.function.arguments)

            print(f"\n→ Executing tool: {function_name}")
            print(f"  Args: {json.dumps(function_args, indent=2)}")

            # Route to appropriate tool
            if function_name == "list_users_in_workspace":
                result = list_users_in_workspace(
                    workspace_id=function_args.get("workspace_id"),
                    engine=self.engine,
                    token_manager=self.token_manager
                )
            elif function_name == "grant_workspace_access":
                result = grant_workspace_access(
                    workspace_id=function_args.get("workspace_id"),
                    principal_email=function_args.get("principal_email"),
                    role=function_args.get("role"),
                    engine=self.engine,
                    token_manager=self.token_manager
                )
            elif function_name == "revoke_workspace_access":
                result = revoke_workspace_access(
                    workspace_id=function_args.get("workspace_id"),
                    principal_email=function_args.get("principal_email"),
                    engine=self.engine,
                    token_manager=self.token_manager
                )
            else:
                result = ToolResponse(
                    success=False,
                    operation="unknown",
                    message=f"Unknown tool: {function_name}",
                    error_code="UNKNOWN_TOOL"
                )

            # Append tool result to messages
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": result.model_dump_json()
            })

            print(f"  Result: {result.message}")

        return messages

    def run(self, user_input: str) -> str:
        """Run the agent with user input and return final response"""
        print(f"\n{'='*70}")
        print(f"USER: {user_input}")
        print(f"{'='*70}")

        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user_input}
        ]

        # Agent loop
        iteration = 0
        max_iterations = 10

        while iteration < max_iterations:
            iteration += 1
            print(f"\n[Iteration {iteration}] Calling OpenAI...")

            response = self.client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=self.tools,
                tool_choice="auto"
            )

            # Append assistant response
            messages.append(response.choices[0].message)

            # Check if we're done
            if response.choices[0].finish_reason == "end_turn" or not response.choices[0].message.tool_calls:
                # No more tool calls, return final response
                final_response = response.choices[0].message.content
                print(f"\n{'='*70}")
                print(f"AGENT RESPONSE:")
                print(f"{'='*70}")
                print(final_response)
                return final_response

            # Handle tool calls
            if response.choices[0].message.tool_calls:
                messages = self.handle_tool_calls(response.choices[0].message.tool_calls, messages)

        raise RuntimeError(f"Agent exceeded max iterations ({max_iterations})")


# ============================================================================
# MAIN
# ============================================================================

def main():
    """Main entry point - Interactive mode"""
    print(f"\n{'='*70}")
    print(f"Fabric Workspace Access Management - Interactive Mode")
    print(f"{'='*70}\n")

    # Load config
    config = load_config()

    # Initialize Azure token manager
    token_manager = AzureTokenManager()

    # Initialize agent
    agent = FabricWorkspaceAgent(config, token_manager)

    # Display available workspaces
    print("📋 Approved Workspaces:")
    for ws in config.approved_workspaces:
        print(f"  - {ws.name} (ID: {ws.id})")

    print("\n📝 Available Roles: Viewer, Contributor")
    print("⛔ Forbidden Roles: Admin, Member")

    print("\n" + "="*70)
    print("💬 Enter your requests (or type 'exit' to quit)")
    print("="*70 + "\n")

    # Interactive loop
    while True:
        try:
            user_input = input("You: ").strip()

            # Exit conditions
            if user_input.lower() in ["exit", "quit", "bye", "sair"]:
                print("\n✓ Goodbye!")
                break

            # Skip empty input
            if not user_input:
                continue

            # Run agent
            agent.run(user_input)

        except ValidationError as e:
            print(f"\n✗ Validation Error: {e.message}")
            if e.details:
                print(f"  Details: {json.dumps(e.details, indent=2)}")
            print()
        except KeyboardInterrupt:
            print("\n\n✓ Interrupted. Goodbye!")
            break
        except Exception as e:
            print(f"\n✗ Error: {str(e)}")
            print()


if __name__ == "__main__":
    main()
