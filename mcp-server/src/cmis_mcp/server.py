from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from .cmis_service import CMISService
from .config import CMISConfig

mcp = FastMCP("cmis-mcp-server")

_service: CMISService | None = None


def get_service() -> CMISService:
    global _service
    if _service is None:
        config = CMISConfig.from_env()
        _service = CMISService(config)
    return _service


@mcp.tool()
def ping() -> dict:
    """Health check tool for MCP client connectivity."""
    return {"status": "ok", "service": "cmis-mcp-server"}


@mcp.tool()
def list_repositories() -> list[dict]:
    """List CMIS repositories available on the configured endpoint."""
    return get_service().list_repositories()


@mcp.tool()
def check_connection() -> dict:
    """Validate CMIS connectivity and return repository selection details."""
    service = get_service()
    try:
        repositories = service.list_repositories()
        active_repo = service.repo
        return {
            "connected": True,
            "configuredRepositoryId": service.config.repository_id,
            "activeRepositoryId": getattr(active_repo, "id", ""),
            "activeRepositoryName": getattr(active_repo, "name", ""),
            "repositoryCount": len(repositories),
            "repositories": repositories,
        }
    except Exception as exc:
        return {
            "connected": False,
            "configuredRepositoryId": service.config.repository_id,
            "error": f"{type(exc).__name__}: {exc}",
        }


@mcp.tool()
def discover_document_classes(prefix: str = "", limit: int = 100) -> list[dict]:
    """List CMIS document classes/types, optionally filtered by prefix."""
    return get_service().list_document_types(prefix=prefix, limit=limit)


@mcp.tool()
def inspect_type_properties(type_id: str) -> list[dict]:
    """List all metadata properties for a CMIS type (document/folder/custom)."""
    return get_service().list_type_properties(type_id=type_id)


@mcp.tool()
def inspect_property_choices(type_id: str, property_id: str) -> dict:
    """Get choice list definition for a type property, including allowed values and openChoice info."""
    return get_service().get_property_choices(type_id=type_id, property_id=property_id)


@mcp.tool()
def validate_property_choice_value(
    type_id: str,
    property_id: str,
    value: str | int | float | bool | list[str | int | float | bool],
) -> dict:
    """Validate one or more values against a property's CMIS choice list (if defined)."""
    return get_service().validate_property_choice_value(type_id=type_id, property_id=property_id, value=value)


@mcp.tool()
def generate_property_choice_enum(type_id: str, property_id: str, enum_name: str = "") -> dict:
    """Generate Python/TypeScript enum snippets from a property's CMIS choice list."""
    resolved_enum_name = enum_name.strip() if enum_name else None
    return get_service().generate_property_choice_enum(
        type_id=type_id,
        property_id=property_id,
        enum_name=resolved_enum_name,
    )


@mcp.tool()
def browse_folder(folder_path: str = "/", limit: int = 100) -> list[dict]:
    """Browse CMIS folder contents by path."""
    return get_service().browse_folder(folder_path=folder_path, limit=limit)


@mcp.tool()
def check_folder_exists(folder_path: str = "/") -> dict:
    """Check whether a folder path exists (FileNet-compatible not-found handling)."""
    return get_service().check_folder_exists(folder_path=folder_path)


@mcp.tool()
def ensure_folder(folder_path: str = "/") -> dict:
    """Ensure a root-level folder exists, creating it if missing."""
    return get_service().ensure_folder(folder_path=folder_path)


@mcp.tool()
def query_documents(cmis_query: str, limit: int = 100) -> list[dict]:
    """Run a CMIS-QL query and return simplified document metadata."""
    return get_service().search(cmis_query=cmis_query, limit=limit)


@mcp.tool()
def create_document(
    folder_path: str,
    name: str,
    object_type_id: str = "cmis:document",
    properties: dict | None = None,
    content: str = "",
    mime_type: str = "text/plain",
) -> dict:
    """Create a CMIS document in the target folder with metadata."""
    return get_service().create_document(
        folder_path=folder_path,
        name=name,
        object_type_id=object_type_id,
        properties=properties,
        content=content,
        mime_type=mime_type,
    )


@mcp.tool()
def create_folder(
    parent_folder_path: str,
    name: str,
    object_type_id: str = "cmis:folder",
    properties: dict | None = None,
) -> dict:
    """Create a CMIS folder in the target parent folder with metadata."""
    return get_service().create_folder(
        parent_folder_path=parent_folder_path,
        name=name,
        object_type_id=object_type_id,
        properties=properties,
    )


@mcp.tool()
def update_document_metadata(object_id: str, properties: dict) -> dict:
    """Update metadata fields on a CMIS object/document."""
    return get_service().update_properties(object_id=object_id, properties=properties)


@mcp.tool()
def download_document(object_id: str, target_path: str) -> dict:
    """Download document content by object id to local path."""
    return get_service().download_document(object_id=object_id, target_path=target_path)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
