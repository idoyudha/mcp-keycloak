from typing import Any

from ..common.server import mcp
from .keycloak_client import KeycloakClient, seg

client = KeycloakClient()


# Flow Management Tools


@mcp.tool()
async def list_authentication_flows(
    realm: str | None = None,
) -> list[dict[str, Any]]:
    """
    Get authentication flows in the realm.

    Args:
        realm: Target realm (uses default if not specified)

    Returns:
        List of authentication flow objects
    """
    return await client._make_request("GET", "/authentication/flows", realm=realm)


@mcp.tool()
async def get_authentication_flow(
    flow_id: str,
    realm: str | None = None,
) -> dict[str, Any]:
    """
    Get a specific authentication flow by ID.

    Args:
        flow_id: The flow's ID
        realm: Target realm (uses default if not specified)

    Returns:
        Authentication flow object
    """
    return await client._make_request(
        "GET", f"/authentication/flows/{seg(flow_id)}", realm=realm
    )


@mcp.tool()
async def create_authentication_flow(
    alias: str,
    description: str,
    id: str | None = None,
    provider_id: str = "basic-flow",
    top_level: bool = True,
    built_in: bool = False,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Create a new authentication flow.

    Args:
        alias: The flow's alias
        description: Flow description
        id: Flow ID
        provider_id: Provider ID (default: "basic-flow")
        top_level: Whether it's a top-level flow (default: True)
        built_in: Whether it's built-in (default: False)
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    flow_data = {
        "alias": alias,
        "description": description,
        "providerId": provider_id,
        "topLevel": top_level,
        "builtIn": built_in,
    }

    if id is not None:
        flow_data["id"] = id

    await client._make_request(
        "POST", "/authentication/flows", data=flow_data, realm=realm
    )
    return {"status": f"Authentication flow '{alias}' created successfully"}


@mcp.tool()
async def delete_authentication_flow(
    flow_id: str,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Delete an authentication flow.

    Args:
        flow_id: The flow's ID
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    await client._make_request(
        "DELETE", f"/authentication/flows/{seg(flow_id)}", realm=realm
    )
    return {"status": "Authentication flow deleted successfully"}


@mcp.tool()
async def update_authentication_flow(
    flow_id: str,
    alias: str,
    id: str | None = None,
    description: str | None = None,
    provider_id: str | None = None,
    top_level: bool | None = None,
    built_in: bool | None = None,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Update an authentication flow.

    Args:
        flow_id: The flow's ID (used in URL path)
        alias: The flow's alias
        id: Flow ID (for request body)
        description: Flow description
        provider_id: Provider ID
        top_level: Whether it's a top-level flow
        built_in: Whether it's built-in
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    flow_data = {"alias": alias}

    if id is not None:
        flow_data["id"] = id
    if description is not None:
        flow_data["description"] = description
    if provider_id is not None:
        flow_data["providerId"] = provider_id
    if top_level is not None:
        flow_data["topLevel"] = top_level
    if built_in is not None:
        flow_data["builtIn"] = built_in

    await client._make_request(
        "PUT", f"/authentication/flows/{seg(flow_id)}", data=flow_data, realm=realm
    )
    return {"status": f"Authentication flow '{alias}' updated successfully"}


@mcp.tool()
async def copy_authentication_flow(
    flow_alias: str,
    new_name: str,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Copy an existing authentication flow under a new name.

    Args:
        flow_alias: The source flow's alias
        new_name: The new flow's name
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    copy_data = {"newName": new_name}

    await client._make_request(
        "POST",
        f"/authentication/flows/{seg(flow_alias)}/copy",
        data=copy_data,
        realm=realm,
    )
    return {
        "status": f"Authentication flow '{flow_alias}' copied to '{new_name}' successfully"
    }


# Flow Executions Tools


@mcp.tool()
async def get_flow_executions(
    flow_alias: str,
    realm: str | None = None,
) -> list[dict[str, Any]]:
    """
    Get authentication executions for a flow.

    Args:
        flow_alias: The flow's alias
        realm: Target realm (uses default if not specified)

    Returns:
        List of execution objects
    """
    return await client._make_request(
        "GET", f"/authentication/flows/{seg(flow_alias)}/executions", realm=realm
    )


@mcp.tool()
async def update_flow_executions(
    flow_alias: str,
    executions: list[dict[str, Any]],
    realm: str | None = None,
) -> dict[str, str]:
    """
    Update authentication executions of a flow.

    Args:
        flow_alias: The flow's alias
        executions: List of execution objects with updated properties
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    await client._make_request(
        "PUT",
        f"/authentication/flows/{seg(flow_alias)}/executions",
        data=executions,
        realm=realm,
    )
    return {"status": "Flow executions updated successfully"}


@mcp.tool()
async def add_execution_to_flow(
    flow_alias: str,
    provider: str,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Add a new authentication execution to a flow.

    Args:
        flow_alias: The flow's alias
        provider: The authenticator provider
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    execution_data = {"provider": provider}

    await client._make_request(
        "POST",
        f"/authentication/flows/{seg(flow_alias)}/executions/execution",
        data=execution_data,
        realm=realm,
    )
    return {"status": f"Execution '{provider}' added to flow successfully"}


@mcp.tool()
async def add_subflow_to_flow(
    flow_alias: str,
    alias: str,
    type: str = "basic-flow",
    id: str | None = None,
    description: str | None = None,
    provider: str | None = None,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Add a new flow with new execution to existing flow.

    Args:
        flow_alias: The parent flow's alias
        alias: The new subflow's alias
        type: Flow type (basic-flow, form-flow, etc.)
        id: Subflow ID
        description: Subflow description
        provider: Provider ID
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    subflow_data = {"alias": alias, "type": type}

    if id is not None:
        subflow_data["id"] = id
    if description:
        subflow_data["description"] = description
    if provider:
        subflow_data["provider"] = provider

    await client._make_request(
        "POST",
        f"/authentication/flows/{seg(flow_alias)}/executions/flow",
        data=subflow_data,
        realm=realm,
    )
    return {"status": f"Subflow '{alias}' added to flow successfully"}


# Execution Management Tools


@mcp.tool()
async def get_execution(
    execution_id: str,
    realm: str | None = None,
) -> dict[str, Any]:
    """
    Get a single authentication execution.

    Args:
        execution_id: The execution's ID
        realm: Target realm (uses default if not specified)

    Returns:
        Execution object
    """
    return await client._make_request(
        "GET", f"/authentication/executions/{seg(execution_id)}", realm=realm
    )


@mcp.tool()
async def delete_execution(
    execution_id: str,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Delete an authentication execution.

    Args:
        execution_id: The execution's ID
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    await client._make_request(
        "DELETE", f"/authentication/executions/{seg(execution_id)}", realm=realm
    )
    return {"status": "Execution deleted successfully"}


@mcp.tool()
async def raise_execution_priority(
    execution_id: str,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Raise an execution's priority.

    Args:
        execution_id: The execution's ID
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    await client._make_request(
        "POST",
        f"/authentication/executions/{seg(execution_id)}/raise-priority",
        realm=realm,
    )
    return {"status": "Execution priority raised successfully"}


@mcp.tool()
async def lower_execution_priority(
    execution_id: str,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Lower an execution's priority.

    Args:
        execution_id: The execution's ID
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    await client._make_request(
        "POST",
        f"/authentication/executions/{seg(execution_id)}/lower-priority",
        realm=realm,
    )
    return {"status": "Execution priority lowered successfully"}


@mcp.tool()
async def create_execution(
    id: str | None = None,
    authenticator: str | None = None,
    authenticator_flow: bool | None = None,
    authenticator_config: str | None = None,
    flow_id: str | None = None,
    parent_flow: str | None = None,
    priority: int | None = None,
    requirement: str | None = None,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Add a new authentication execution.

    Args:
        id: Execution ID
        authenticator: Authenticator name
        authenticator_flow: Is this an authenticator flow
        authenticator_config: Authenticator configuration
        flow_id: Flow ID
        parent_flow: Parent flow ID
        priority: Priority level
        requirement: Requirement level (DISABLED, ALTERNATIVE, REQUIRED, CONDITIONAL)
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    execution_data = {}

    if id is not None:
        execution_data["id"] = id
    if authenticator is not None:
        execution_data["authenticator"] = authenticator
    if authenticator_flow is not None:
        execution_data["authenticatorFlow"] = authenticator_flow
    if authenticator_config is not None:
        execution_data["authenticatorConfig"] = authenticator_config
    if flow_id is not None:
        execution_data["flowId"] = flow_id
    if parent_flow is not None:
        execution_data["parentFlow"] = parent_flow
    if priority is not None:
        execution_data["priority"] = priority
    if requirement is not None:
        execution_data["requirement"] = requirement

    await client._make_request(
        "POST", "/authentication/executions", data=execution_data, realm=realm
    )
    return {"status": "Execution created successfully"}


# Authenticator Configuration Tools


@mcp.tool()
async def get_authenticator_config(
    config_id: str,
    realm: str | None = None,
) -> dict[str, Any]:
    """
    Get authenticator configuration.

    Args:
        config_id: The configuration's ID
        realm: Target realm (uses default if not specified)

    Returns:
        Configuration object
    """
    return await client._make_request(
        "GET", f"/authentication/config/{seg(config_id)}", realm=realm
    )


@mcp.tool()
async def create_authenticator_config(
    alias: str,
    config: dict[str, Any],
    id: str | None = None,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Create new authenticator configuration.

    Args:
        alias: Configuration alias
        config: Configuration values
        id: Configuration ID
        realm: Target realm (uses default if not specified)

    Returns:
        Status message with configuration ID
    """
    config_data = {"alias": alias, "config": config}

    if id is not None:
        config_data["id"] = id

    response = await client._make_request(
        "POST", "/authentication/config", data=config_data, realm=realm
    )
    return {
        "status": "Configuration created successfully",
        "id": response.get("id", ""),
    }


@mcp.tool()
async def update_authenticator_config(
    config_id: str,
    alias: str,
    config: dict[str, Any],
    id: str | None = None,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Update authenticator configuration.

    Args:
        config_id: The configuration's ID (used in URL path)
        alias: Configuration alias
        config: Configuration values
        id: Configuration ID (for request body)
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    config_data = {"alias": alias, "config": config}

    if id is not None:
        config_data["id"] = id

    await client._make_request(
        "PUT", f"/authentication/config/{seg(config_id)}", data=config_data, realm=realm
    )
    return {"status": "Configuration updated successfully"}


@mcp.tool()
async def delete_authenticator_config(
    config_id: str,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Delete authenticator configuration.

    Args:
        config_id: The configuration's ID
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    await client._make_request(
        "DELETE", f"/authentication/config/{seg(config_id)}", realm=realm
    )
    return {"status": "Configuration deleted successfully"}


@mcp.tool()
async def get_execution_config(
    execution_id: str,
    config_id: str,
    realm: str | None = None,
) -> dict[str, Any]:
    """
    Get execution's configuration.

    Args:
        execution_id: The execution's ID
        config_id: The configuration's ID
        realm: Target realm (uses default if not specified)

    Returns:
        Configuration object
    """
    return await client._make_request(
        "GET",
        f"/authentication/executions/{seg(execution_id)}/config/{seg(config_id)}",
        realm=realm,
    )


@mcp.tool()
async def update_execution_config(
    execution_id: str,
    authenticator_config: dict[str, Any],
    id: str | None = None,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Update execution with new configuration.

    Args:
        execution_id: The execution's ID
        authenticator_config: New configuration data
        id: Configuration ID
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    config_data = authenticator_config.copy()

    if id is not None:
        config_data["id"] = id

    await client._make_request(
        "POST",
        f"/authentication/executions/{seg(execution_id)}/config",
        data=config_data,
        realm=realm,
    )
    return {"status": "Execution configuration updated successfully"}


# Provider Tools


@mcp.tool()
async def get_authenticator_providers(
    realm: str | None = None,
) -> list[dict[str, Any]]:
    """
    Get authenticator providers.

    Args:
        realm: Target realm (uses default if not specified)

    Returns:
        List of authenticator provider objects
    """
    return await client._make_request(
        "GET", "/authentication/authenticator-providers", realm=realm
    )


@mcp.tool()
async def get_client_authenticator_providers(
    realm: str | None = None,
) -> list[dict[str, Any]]:
    """
    Get client authenticator providers.

    Args:
        realm: Target realm (uses default if not specified)

    Returns:
        List of client authenticator provider objects
    """
    return await client._make_request(
        "GET", "/authentication/client-authenticator-providers", realm=realm
    )


@mcp.tool()
async def get_provider_config_description(
    provider_id: str,
    realm: str | None = None,
) -> dict[str, Any]:
    """
    Get authenticator provider's configuration description.

    Args:
        provider_id: The provider's ID
        realm: Target realm (uses default if not specified)

    Returns:
        Provider configuration description object
    """
    return await client._make_request(
        "GET", f"/authentication/config-description/{seg(provider_id)}", realm=realm
    )


# Required Actions Tools


@mcp.tool()
async def get_required_actions(
    realm: str | None = None,
) -> list[dict[str, Any]]:
    """
    Get all required actions in the realm.

    Args:
        realm: Target realm (uses default if not specified)

    Returns:
        List of required action objects
    """
    return await client._make_request(
        "GET", "/authentication/required-actions", realm=realm
    )


@mcp.tool()
async def get_required_action(
    alias: str,
    realm: str | None = None,
) -> dict[str, Any]:
    """
    Get a specific required action by alias.

    Args:
        alias: The required action's alias
        realm: Target realm (uses default if not specified)

    Returns:
        Required action object
    """
    return await client._make_request(
        "GET", f"/authentication/required-actions/{seg(alias)}", realm=realm
    )


@mcp.tool()
async def update_required_action(
    alias: str,
    name: str,
    enabled: bool = True,
    default_action: bool = False,
    priority: int | None = None,
    config: dict[str, Any] | None = None,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Update a required action.

    Args:
        alias: The required action's alias
        name: Display name
        enabled: Whether the action is enabled
        default_action: Whether this is a default action
        priority: Action priority
        config: Additional configuration
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    action_data = {
        "alias": alias,
        "name": name,
        "enabled": enabled,
        "defaultAction": default_action,
    }

    if priority is not None:
        action_data["priority"] = priority
    if config:
        action_data["config"] = config

    await client._make_request(
        "PUT",
        f"/authentication/required-actions/{seg(alias)}",
        data=action_data,
        realm=realm,
    )
    return {"status": f"Required action '{alias}' updated successfully"}


@mcp.tool()
async def register_required_action(
    provider_id: str,
    name: str,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Register a new required action.

    Args:
        provider_id: The provider ID
        name: Action name
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    action_data = {"providerId": provider_id, "name": name}

    await client._make_request(
        "POST",
        "/authentication/register-required-action",
        data=action_data,
        realm=realm,
    )
    return {"status": f"Required action '{name}' registered successfully"}


@mcp.tool()
async def get_unregistered_required_actions(
    realm: str | None = None,
) -> list[dict[str, Any]]:
    """
    Get unregistered required actions.

    Args:
        realm: Target realm (uses default if not specified)

    Returns:
        List of unregistered required action objects
    """
    return await client._make_request(
        "GET", "/authentication/unregistered-required-actions", realm=realm
    )


@mcp.tool()
async def raise_required_action_priority(
    alias: str,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Raise the priority of a required action.

    Args:
        alias: The required action's alias
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    await client._make_request(
        "POST",
        f"/authentication/required-actions/{seg(alias)}/raise-priority",
        realm=realm,
    )
    return {"status": f"Required action '{alias}' priority raised successfully"}


@mcp.tool()
async def lower_required_action_priority(
    alias: str,
    realm: str | None = None,
) -> dict[str, str]:
    """
    Lower the priority of a required action.

    Args:
        alias: The required action's alias
        realm: Target realm (uses default if not specified)

    Returns:
        Status message
    """
    await client._make_request(
        "POST",
        f"/authentication/required-actions/{seg(alias)}/lower-priority",
        realm=realm,
    )
    return {"status": f"Required action '{alias}' priority lowered successfully"}
