# Keycloak MCP Server 
[![Python Version](https://img.shields.io/badge/python-3.13%2B-blue)](https://www.python.org/downloads/)
[![MIT licensed](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE.txt)
[![LightNow capabilities](https://lightnow.ai/badge/io.github.idoyudha/mcp-keycloak)](https://lightnow.ai/servers/io.github.idoyudha/mcp-keycloak)
[![Trust Score](https://archestra.ai/mcp-catalog/api/badge/quality/idoyudha/mcp-keycloak)](https://archestra.ai/mcp-catalog/idoyudha__mcp-keycloak)
[![Listed on Spark](https://spark.entire.vc/badges/listed.svg)](https://spark.entire.vc/assets/vb-keycloak?utm_source=github&utm_medium=readme)
[![Install via Spark](https://spark.entire.vc/badges/vb-keycloak/install.svg)](https://spark.entire.vc/assets/vb-keycloak?utm_source=github&utm_medium=readme)

A Model Context Protocol (MCP) server that provides a natural language interface for managing Keycloak identity and access management through its REST API. This server enables AI agents to perform user management, client configuration, realm administration, and role-based access control operations seamlessly.

## Overview

The Keycloak MCP Server bridges the gap between AI applications and Keycloak's powerful identity management capabilities. Whether you're building an AI assistant that needs to manage users, configure clients, or handle complex authorization scenarios, this server provides the tools you need through simple, natural language commands.

## Features

### 🔐 Comprehensive User Management
Manage users lifecycle from creation to deletion, including password resets, session management, and user attribute updates.

### 🏢 Client Configuration
Create and configure OAuth2/OIDC clients, manage client secrets, and handle service accounts programmatically.

### 👥 Role-Based Access Control
Define and assign realm and client-specific roles, manage user permissions, and implement fine-grained access control.

### 🏛️ Realm Administration
Configure realm settings, manage default groups, handle event configurations, and control realm-wide policies.

### 🔐 Authentication Management
Comprehensive authentication flow management including creating, updating, and deleting flows, managing executions, and configuring authenticators.

### 🔄 Group Management
Organize users into groups, manage group hierarchies, and handle group-based permissions efficiently.

## Installation

### Installing via Smithery

To install mcp-keycloak for Claude Desktop automatically via [Smithery](https://smithery.ai/server/mcp-keycloak):

```bash
npx -y @smithery/cli install mcp-keycloak --client claude
```

### Quick Start

Install using pip:
```bash
pip install mcp-keycloak
```

### Development Installation

Clone the repository and install dependencies:
```bash
git clone https://github.com/idoyudha/mcp-keycloak.git
cd mcp-keycloak
pip install -e .
```

## Configuration

The server can be configured using environment variables or a `.env` file:

```bash
# Required configuration
SERVER_URL=https://your-keycloak-server.com
REALM_NAME=your-realm

# Keycloak login, option 1 (recommended): a client with a service account
CLIENT_ID=your-client-id
CLIENT_SECRET=your-client-secret

# Keycloak login, option 2: an admin user (used when CLIENT_SECRET is not set)
USERNAME=admin-username
PASSWORD=admin-password
```

> **Behavior change:** `CLIENT_ID` and `CLIENT_SECRET` used to be ignored. When both
> are set, the server now logs in with the `client_credentials` grant, so that client
> needs *Service accounts roles* enabled and the admin roles you want the server to have.

## Tools

The Keycloak MCP Server provides a comprehensive set of tools organized by functionality:

### User Management
Complete user lifecycle management including:
- `list_users` - List users with pagination and filtering
- `create_user` / `update_user` / `delete_user` - Full CRUD operations
- `reset_user_password` - Password management
- `get_user_sessions` / `logout_user` - Session control
- `count_users` - User statistics

### Client Management
OAuth2/OIDC client configuration:
- `list_clients` / `get_client` / `create_client` - Client operations
- `get_client_secret` / `regenerate_client_secret` - Secret management
- `get_client_service_account` - Service account access
- `update_client` / `delete_client` - Client modifications

### Role Management
Fine-grained permission control:
- `list_realm_roles` / `create_realm_role` - Realm role operations
- `list_client_roles` / `create_client_role` - Client-specific roles
- `assign_realm_role_to_user` / `remove_realm_role_from_user` - Role assignments
- `get_user_realm_roles` / `assign_client_role_to_user` - User role queries

### Group Management
Hierarchical user organization:
- `list_groups` / `create_group` / `update_group` - Group operations
- `get_group_members` / `add_user_to_group` - Membership management
- `get_user_groups` / `remove_user_from_group` - User group associations

### Realm Administration
System-wide configuration:
- `get_accessible_realms` - List of accessible realms
- `get_realm_info` / `update_realm_settings` - Realm configuration
- `get_realm_events_config` / `update_realm_events_config` - Event management
- `add_realm_default_group` / `remove_realm_default_group` - Default settings

### Authentication Management
Complete authentication flow control:
- `list_authentication_flows` / `get_authentication_flow` - Flow management
- `create_authentication_flow` / `update_authentication_flow` - Flow CRUD operations
- `delete_authentication_flow` / `copy_authentication_flow` - Flow modifications
- `get_flow_executions` / `update_flow_executions` - Execution management
- `create_execution` / `delete_execution` - Execution lifecycle
- `get_authenticator_config` / `create_authenticator_config` - Configuration management
- `get_required_actions` / `update_required_action` - Required actions control

## Usage

### Running the Server

The server supports both stdio (default) and HTTP transports. The smithery.yaml configuration file enables deployment on the Smithery platform and automatic installation via Smithery CLI:

```bash
# Run in stdio mode (default, for local CLI tools)
python -m src.main

# Run in HTTP mode with streamable HTTP transport
TRANSPORT=http python -m src.main

# Run HTTP mode on a custom port
TRANSPORT=http PORT=8080 python -m src.main

# Or use the convenience script:
./scripts/run_server.sh         # stdio mode (default)
./scripts/run_server.sh http    # HTTP mode
PORT=8080 ./scripts/run_server.sh http  # HTTP mode on custom port
```

When using HTTP transport, the server will be accessible at `http://127.0.0.1:8000/mcp/` (or your custom PORT).

### HTTP Transport

The Keycloak MCP Server supports HTTP transport mode, which offers several advantages:

- **Network Accessibility**: Access the server from any machine on your network
- **Multiple Clients**: Support concurrent connections from multiple AI clients
- **Integration Flexibility**: Easy integration with web applications and APIs
- **Load Balancing**: Deploy behind a reverse proxy for scalability

#### HTTP Protocol Details

The HTTP transport follows the MCP specification for Streamable HTTP. The MCP Python SDK (`MCPServer`) automatically handles all protocol requirements:

- **Endpoint**: All communication happens through `/mcp/` endpoint
- **Request Method**: POST requests with JSON-RPC 2.0 messages
- **Content Types**: 
  - Server returns `Content-Type: application/json` for single responses
  - Server returns `Content-Type: text/event-stream` for streaming responses
- **Accept Headers**: Clients must include `Accept: application/json, text/event-stream`
- **Message Format**: All messages use JSON-RPC 2.0 format, UTF-8 encoded

`MCPServer` automatically determines whether to return a single JSON response or an SSE stream based on the request type and whether the response needs streaming capabilities.

#### Connecting to HTTP Server

When running in HTTP mode, clients can connect to:
```
http://127.0.0.1:8000/mcp/
```

Example client request:
```bash
curl -X POST http://localhost:8000/mcp/ \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc": "2.0", "method": "list_tools", "id": 1}'
```

#### Security Implementation

The HTTP transport implements all MCP specification security requirements:

**✅ Origin Header Validation (REQUIRED)**
- Automatically validates Origin headers to prevent DNS rebinding attacks
- Only allows connections from `localhost` and `127.0.0.1` origins, plus the origin of `MCP_PUBLIC_URL` when set
- Blocks unauthorized cross-origin requests

**✅ Localhost Binding (RECOMMENDED)**
- Binds to `127.0.0.1` by default to prevent network-based attacks (`HOST` changes it)
- Follows MCP specification security recommendations

**✅ No Authentication on Localhost**
- By default the server listens on `127.0.0.1` without authentication, for local development
- It refuses to start on any other address unless authentication is configured (see below)

### Shared HTTP mode

To run one server for a team, turn on authentication. Every caller then signs in with
their own Keycloak account, and roles decide which tools they can see and call.

```bash
TRANSPORT=http
HOST=0.0.0.0                                  # listen address (default 127.0.0.1)
MCP_PUBLIC_URL=https://mcp.example.com/mcp    # turns authentication on
CLIENT_ID=mcp-keycloak                        # required with MCP_PUBLIC_URL
CLIENT_SECRET=...
# Only when users reach Keycloak at a different URL than SERVER_URL:
KEYCLOAK_PUBLIC_URL=https://sso.example.com
```

#### Keycloak setup

In the realm named by `REALM_NAME`:

1. Create a confidential client (the `CLIENT_ID` above) with **Service accounts roles**
   enabled. Give its service account the `realm-management` roles the server should
   have. This is the ceiling for everything done through the server, so grant only what
   you need and avoid running it against the `master` realm.
2. On that client, create the roles you want to hand out:

   | Domain | Read role | Write role |
   |---|---|---|
   | Users | `users:read` | `users:write` |
   | Groups | `groups:read` | `groups:write` |
   | Roles | `roles:read` | `roles:write` |
   | Clients | `clients:read` | `clients:write` |
   | Realm | `realm:read` | `realm:write` |
   | Authentication flows | `auth-flows:read` | `auth-flows:write` |

3. Assign those client roles to groups, and add users to the groups.
4. Let your MCP clients obtain tokens from the realm (a public client with the
   authorization code flow, or dynamic client registration). The server publishes
   OAuth protected resource metadata pointing clients at the realm.

#### How permissions work

- Read tools are the ones named `list_*`, `get_*` and `count_*`; everything else is a
  write tool. `get_client_secret` is a write tool because it returns a credential.
- A write role does not include the read role. Grant both when both are needed.
- Tools a caller may not use are hidden from their tool list and refused when called.
- A token must list the server's client in its audience. Keycloak adds it automatically
  for users who hold at least one of the client's roles, so a user with no role gets `401`.
- Tokens are verified offline, so removing a user from a group takes effect when their
  current access token expires.
- Every call is logged with the user, tool, required role and decision. Arguments are
  never logged.
- All Keycloak changes are made by the server's service account. Keycloak's own audit
  log shows that account, not the person who asked.

#### What the server refuses to change

With authentication on, nobody can use the server to alter its own permission setup,
whatever roles they hold. These calls are refused; do them in the Keycloak admin console:

- updating or deleting the server's client, or reading or regenerating its secret
- creating roles on that client, or assigning them to users directly
- changing, deleting, or changing the membership of a group that grants those roles
  (including child groups), or adding or removing it as a realm default group
- assigning, removing, updating or deleting a realm role that includes those roles
- any change to the server's own service account

Client secrets are also left out of `list_clients`, `get_client` and
`get_client_by_clientid` results. This protection covers only the realm in `REALM_NAME`.

> **High-trust roles:** `users:write`, `groups:write` and `roles:write` can still be
> used to take over other accounts in the realm (for example by resetting an
> administrator's password). Treat them as administrator access.

For production deployments, additional considerations:
- Use HTTPS with proper certificates (terminate TLS at a reverse proxy)
- Set appropriate firewall rules

### Integration Examples

#### Prerequisites

Before integrating the Keycloak MCP Server, ensure you have one of the following installed:

- **uvx** (recommended): Install via `pip install uvx` or `pipx install uvx`
- **uv**: Follow [installation instructions](https://docs.astral.sh/uv/getting-started/installation/)
- **npm/npx**: For Smithery installation (comes with [Node.js](https://nodejs.org/))

#### Option 1: Using Smithery CLI (Recommended)

The easiest way - automatically configures everything for Claude Desktop:

```bash
npx @smithery/cli install @idoyudha/mcp-keycloak --client claude
```

This command will prompt you for the required configuration values and set up the server automatically.

#### Option 2: Using uvx (Manual Setup)

No cloning required! Add to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "keycloak": {
      "command": "uvx",
      "args": ["mcp-keycloak"],
      "env": {
        "SERVER_URL": "https://your-keycloak.com",
        "USERNAME": "admin",
        "PASSWORD": "admin-password",
        "REALM_NAME": "your-realm"
      }
    }
  }
}
```

#### Option 3: Local Development Setup

For development or customization:

1. Clone the repository:
```bash
git clone https://github.com/idoyudha/mcp-keycloak.git
cd mcp-keycloak
```

2. Add to your `claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "keycloak": {
      "command": "uv",
      "args": [
        "--directory",
        "/path/to/mcp-keycloak",
        "run",
        "python",
        "-m",
        "src"
      ],
      "env": {
        "SERVER_URL": "https://your-keycloak.com",
        "USERNAME": "admin",
        "PASSWORD": "admin-password",
        "REALM_NAME": "your-realm"
      }
    }
  }
}
```

💡 **Quick Tips:**
- Replace `/path/to/mcp-keycloak` with the actual path where you cloned the repository
- Ensure your Keycloak server URL includes the protocol (`https://` or `http://`)
- The `REALM_NAME` should match an existing realm in your Keycloak instance

## Example Use Cases

### 🤖 AI-Powered Identity Management
Build AI assistants that can handle user onboarding, permission management, and access control through natural language commands.

### 🔄 Automated User Provisioning
Create workflows that automatically provision users, assign roles, and configure client applications based on business rules.

### 📊 Identity Analytics
Query and analyze user data, session information, and access patterns to gain insights into your identity infrastructure.

### 🚀 DevOps Integration
Integrate Keycloak management into your CI/CD pipelines, allowing automated configuration of identity services.

## Requirements

- Python 3.8 or higher
- Keycloak server (tested with Keycloak 18+)
- Admin access to Keycloak realm

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Support

For issues, questions, or contributions, please visit the [GitHub repository](https://github.com/idoyudha/mcp-keycloak).
