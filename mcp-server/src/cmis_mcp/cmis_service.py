from __future__ import annotations

import re
from io import BytesIO
from pathlib import Path
from typing import Any

from cmislib.atompub.binding import APP_NS, CMIS_NS, AtomPubRepository, RepositoryService
from cmislib.exceptions import ObjectNotFoundException
from cmislib.model import CmisClient

from .config import CMISConfig


def _patch_cmislib_get_repository() -> None:
    if getattr(RepositoryService.getRepository, "_cmis_mcp_patched", False):
        return

    def _patched_get_repository(self, client, repository_id):
        doc = client.binding.get(client.repositoryUrl, client.session, **client.extArgs)
        workspace_elements = doc.getElementsByTagNameNS(APP_NS, "workspace")

        for workspace_element in workspace_elements:
            id_element = workspace_element.getElementsByTagNameNS(CMIS_NS, "repositoryId")
            if id_element and id_element[0].childNodes and id_element[0].childNodes[0].data == repository_id:
                return AtomPubRepository(client, workspace_element)

        raise ObjectNotFoundException(url=client.repositoryUrl)

    _patched_get_repository._cmis_mcp_patched = True
    RepositoryService.getRepository = _patched_get_repository


_patch_cmislib_get_repository()


class CMISService:
    def __init__(self, config: CMISConfig) -> None:
        self.config = config
        self._repo = None

    @property
    def repo(self):
        if self._repo is None:
            client = CmisClient(self.config.url, self.config.username, self.config.password)
            if self.config.repository_id:
                self._repo = client.getRepository(self.config.repository_id)
            else:
                self._repo = client.defaultRepository
        return self._repo

    def list_repositories(self) -> list[dict[str, Any]]:
        client = CmisClient(self.config.url, self.config.username, self.config.password)
        repositories = client.getRepositories()
        repo_values = list(repositories.values()) if isinstance(repositories, dict) else list(repositories)

        result: list[dict[str, Any]] = []
        for repo in repo_values:
            if isinstance(repo, dict):
                result.append(
                    {
                        "id": repo.get("repositoryId", ""),
                        "name": repo.get("repositoryName", ""),
                        "productName": repo.get("productName", ""),
                        "vendorName": repo.get("vendorName", ""),
                    }
                )
                continue

            result.append(
                {
                    "id": getattr(repo, "id", ""),
                    "name": getattr(repo, "name", ""),
                    "productName": getattr(repo, "productName", ""),
                    "vendorName": getattr(repo, "vendorName", ""),
                }
            )
        return result

    def list_document_types(self, prefix: str | None = None, limit: int | None = None) -> list[dict[str, Any]]:
        try:
            type_children = self.repo.getTypeChildren("cmis:document", includePropertyDefinitions=False)
        except TypeError:
            type_children = self.repo.getTypeChildren("cmis:document")
        prefix_norm = (prefix or "").lower()
        max_items = limit or self.config.default_limit

        result: list[dict[str, Any]] = []
        for item in type_children:
            type_id = getattr(item, "id", "")
            display_name = getattr(item, "displayName", "")
            query_name = getattr(item, "queryName", "")

            haystack = f"{type_id} {display_name} {query_name}".lower()
            if prefix_norm and not haystack.startswith(prefix_norm) and prefix_norm not in haystack:
                continue

            result.append(
                {
                    "id": type_id,
                    "displayName": display_name,
                    "queryName": query_name,
                    "baseTypeId": getattr(item, "baseId", "cmis:document"),
                }
            )
            if len(result) >= max_items:
                break

        return result

    def list_type_properties(self, type_id: str) -> list[dict[str, Any]]:
        cmis_type = self.repo.getTypeDefinition(type_id)
        properties = getattr(cmis_type, "properties", {})

        result: list[dict[str, Any]] = []
        for prop_id, prop in properties.items():
            choices = self._extract_property_choices(prop)
            result.append(
                {
                    "id": prop_id,
                    "displayName": getattr(prop, "displayName", prop_id),
                    "propertyType": str(getattr(prop, "propertyType", "unknown")),
                    "required": bool(getattr(prop, "required", False)),
                    "cardinality": str(getattr(prop, "cardinality", "single")),
                    "updatability": str(getattr(prop, "updatability", "readwrite")),
                    "openChoice": bool(getattr(prop, "openChoice", False)),
                    "hasChoices": len(choices) > 0,
                    "choiceCount": len(self._flatten_choice_values(choices)),
                }
            )
        return sorted(result, key=lambda x: x["id"])

    def get_property_choices(self, type_id: str, property_id: str) -> dict[str, Any]:
        prop = self._get_type_property(type_id, property_id)
        choices = self._extract_property_choices(prop)
        allowed_values = self._flatten_choice_values(choices)

        return {
            "typeId": type_id,
            "propertyId": property_id,
            "displayName": getattr(prop, "displayName", property_id),
            "propertyType": str(getattr(prop, "propertyType", "unknown")),
            "cardinality": str(getattr(prop, "cardinality", "single")),
            "required": bool(getattr(prop, "required", False)),
            "openChoice": bool(getattr(prop, "openChoice", False)),
            "hasChoices": len(choices) > 0,
            "choiceCount": len(allowed_values),
            "allowedValues": allowed_values,
            "choices": choices,
        }

    def validate_property_choice_value(
        self,
        type_id: str,
        property_id: str,
        value: str | int | float | bool | list[str | int | float | bool],
    ) -> dict[str, Any]:
        details = self.get_property_choices(type_id=type_id, property_id=property_id)
        input_values = value if isinstance(value, list) else [value]
        input_values_str = [str(v) for v in input_values]

        has_choices = bool(details["hasChoices"])
        open_choice = bool(details["openChoice"])

        if not has_choices:
            return {
                **details,
                "inputValues": input_values_str,
                "valid": True,
                "invalidValues": [],
                "reason": "No choice list is defined for this property.",
            }

        allowed_values = [str(v) for v in details["allowedValues"]]
        allowed_set = set(allowed_values)
        invalid_values = [v for v in input_values_str if v not in allowed_set]

        cardinality = str(details.get("cardinality", "single"))
        if cardinality == "single" and len(input_values_str) > 1:
            return {
                **details,
                "inputValues": input_values_str,
                "valid": False,
                "invalidValues": input_values_str,
                "reason": "Property cardinality is single, but multiple values were provided.",
            }

        if open_choice:
            return {
                **details,
                "inputValues": input_values_str,
                "valid": True,
                "invalidValues": [],
                "reason": "Property supports openChoice, custom values are allowed.",
            }

        suggestions: dict[str, list[str]] = {}
        lowered_lookup: dict[str, list[str]] = {}
        for allowed in allowed_values:
            lowered_lookup.setdefault(allowed.casefold(), []).append(allowed)
        for invalid in invalid_values:
            matched = lowered_lookup.get(invalid.casefold(), [])
            if matched:
                suggestions[invalid] = matched

        return {
            **details,
            "inputValues": input_values_str,
            "valid": len(invalid_values) == 0,
            "invalidValues": invalid_values,
            "suggestions": suggestions,
            "reason": "All values are in the choice list." if len(invalid_values) == 0 else "One or more values are not in the choice list.",
        }

    def generate_property_choice_enum(
        self,
        type_id: str,
        property_id: str,
        enum_name: str | None = None,
    ) -> dict[str, Any]:
        details = self.get_property_choices(type_id=type_id, property_id=property_id)
        if not details["hasChoices"]:
            return {
                **details,
                "enumName": enum_name,
                "pythonEnum": "",
                "typescriptEnum": "",
                "reason": "No choice list is defined for this property.",
            }

        final_enum_name = enum_name.strip() if enum_name else self._build_default_enum_name(type_id, property_id)
        members = self._build_enum_members(details["choices"])

        python_lines = ["from enum import Enum", "", f"class {final_enum_name}(str, Enum):"]
        ts_lines = [f"export enum {final_enum_name} {{"]
        for member_name, member_value in members:
            python_lines.append(f"    {member_name} = {member_value!r}")
            ts_lines.append(f"  {member_name} = {member_value!r},")
        ts_lines.append("}")

        return {
            **details,
            "enumName": final_enum_name,
            "pythonEnum": "\n".join(python_lines),
            "typescriptEnum": "\n".join(ts_lines),
        }

    def _get_type_property(self, type_id: str, property_id: str):
        cmis_type = self.repo.getTypeDefinition(type_id)
        properties = getattr(cmis_type, "properties", {})
        if property_id not in properties:
            raise KeyError(f"Property '{property_id}' was not found on type '{type_id}'.")
        return properties[property_id]

    def _extract_property_choices(self, prop) -> list[dict[str, Any]]:
        xml_doc = getattr(prop, "xmlDoc", None)
        if xml_doc is None:
            return []

        top_level_choices = []
        for node in getattr(xml_doc, "childNodes", []):
            if getattr(node, "nodeType", None) != node.ELEMENT_NODE:
                continue
            if getattr(node, "localName", "") != "choice":
                continue
            top_level_choices.append(self._choice_node_to_dict(node))

        return top_level_choices

    def _choice_node_to_dict(self, choice_node) -> dict[str, Any]:
        display_name = ""
        if getattr(choice_node, "attributes", None) and choice_node.attributes.get("displayName") is not None:
            display_name = str(choice_node.attributes.get("displayName").value)

        values: list[str] = []
        nested: list[dict[str, Any]] = []
        for child in getattr(choice_node, "childNodes", []):
            if getattr(child, "nodeType", None) != child.ELEMENT_NODE:
                continue
            local_name = getattr(child, "localName", "")
            if local_name == "value":
                text = self._element_text(child)
                if text != "":
                    values.append(text)
            elif local_name == "choice":
                nested.append(self._choice_node_to_dict(child))

        result: dict[str, Any] = {"displayName": display_name, "values": values}
        if nested:
            result["children"] = nested
        return result

    def _flatten_choice_values(self, choices: list[dict[str, Any]]) -> list[str]:
        flat: list[str] = []

        def _walk(nodes: list[dict[str, Any]]) -> None:
            for node in nodes:
                for value in node.get("values", []):
                    if value not in flat:
                        flat.append(value)
                children = node.get("children", [])
                if children:
                    _walk(children)

        _walk(choices)
        return flat

    def _build_default_enum_name(self, type_id: str, property_id: str) -> str:
        base = f"{type_id}_{property_id}_choice"
        safe = re.sub(r"[^0-9A-Za-z_]+", "_", base).strip("_")
        if not safe:
            safe = "CmisChoice"
        if safe[0].isdigit():
            safe = f"_{safe}"
        parts = [part for part in safe.split("_") if part]
        return "".join(part[:1].upper() + part[1:] for part in parts)

    def _build_enum_members(self, choices: list[dict[str, Any]]) -> list[tuple[str, str]]:
        values = self._flatten_choice_values(choices)
        members: list[tuple[str, str]] = []
        seen_names: dict[str, int] = {}
        for value in values:
            candidate = re.sub(r"[^0-9A-Za-z]+", "_", value).strip("_").upper()
            if not candidate:
                candidate = "VALUE"
            if candidate[0].isdigit():
                candidate = f"VALUE_{candidate}"
            index = seen_names.get(candidate, 0)
            seen_names[candidate] = index + 1
            member_name = candidate if index == 0 else f"{candidate}_{index + 1}"
            members.append((member_name, value))
        return members

    def _element_text(self, node) -> str:
        parts: list[str] = []
        for child in getattr(node, "childNodes", []):
            if getattr(child, "nodeType", None) == child.TEXT_NODE:
                parts.append(str(getattr(child, "data", "")))
        return "".join(parts).strip()

    def browse_folder(self, folder_path: str = "/", limit: int | None = None) -> list[dict[str, Any]]:
        folder = self.repo.getObjectByPath(folder_path)
        max_items = limit or self.config.default_limit
        children = folder.getChildren()

        result: list[dict[str, Any]] = []
        for idx, child in enumerate(children):
            if idx >= max_items:
                break
            properties = child.getProperties()
            result.append(
                {
                    "id": child.getObjectId(),
                    "name": properties.get("cmis:name"),
                    "typeId": properties.get("cmis:objectTypeId"),
                    "baseType": properties.get("cmis:baseTypeId"),
                    "path": properties.get("cmis:path"),
                }
            )
        return result

    def check_folder_exists(self, folder_path: str) -> dict[str, Any]:
        if not folder_path.startswith("/"):
            raise ValueError(f"Invalid folder path '{folder_path}'. Path must start with '/'.")

        try:
            self.repo.getObjectByPath(folder_path)
            return {
                "exists": True,
                "folderPath": folder_path,
            }
        except ObjectNotFoundException as exc:
            return {
                "exists": False,
                "folderPath": folder_path,
                "reason": f"{type(exc).__name__}: {exc}",
            }
        except Exception as exc:  # noqa: BLE001
            reason = f"{type(exc).__name__}: {exc}"
            if "E_OBJECT_NOT_FOUND" in reason:
                return {
                    "exists": False,
                    "folderPath": folder_path,
                    "reason": reason,
                }
            raise

    def ensure_folder(self, folder_path: str) -> dict[str, Any]:
        state = self.check_folder_exists(folder_path)
        if state["exists"]:
            return {
                **state,
                "created": False,
            }

        if folder_path == "/":
            return {
                "exists": True,
                "folderPath": folder_path,
                "created": False,
            }

        if folder_path.count("/") != 1:
            raise ValueError(
                f"Auto-create supports only root-level paths like '/Temp'. Got '{folder_path}'."
            )

        folder_name = folder_path.strip("/")
        created = self.create_folder(parent_folder_path="/", name=folder_name)
        verified = self.check_folder_exists(folder_path)

        return {
            **verified,
            "created": True,
            "createdFolder": created,
        }

    def search(self, cmis_query: str, limit: int | None = None) -> list[dict[str, Any]]:
        max_items = limit or self.config.default_limit
        rows = self.repo.query(cmis_query, searchAllVersions="false")

        result: list[dict[str, Any]] = []
        for idx, row in enumerate(rows):
            if idx >= max_items:
                break
            props = row.getProperties()
            result.append(
                {
                    "id": props.get("cmis:objectId"),
                    "name": props.get("cmis:name"),
                    "typeId": props.get("cmis:objectTypeId"),
                    "lastModifiedBy": props.get("cmis:lastModifiedBy"),
                    "lastModificationDate": str(props.get("cmis:lastModificationDate")),
                }
            )
        return result

    def create_document(
        self,
        folder_path: str,
        name: str,
        object_type_id: str,
        properties: dict[str, Any] | None = None,
        content: str | None = None,
        mime_type: str = "text/plain",
    ) -> dict[str, Any]:
        folder = self.repo.getObjectByPath(folder_path)
        merged_properties = {
            "cmis:objectTypeId": object_type_id,
            **(properties or {}),
        }
        content_stream = BytesIO(content.encode("utf-8")) if content is not None else BytesIO(b"")

        doc = folder.createDocument(
            name,
            merged_properties,
            contentFile=content_stream,
            contentType=mime_type,
        )
        return {
            "id": doc.getObjectId(),
            "name": name,
            "folderPath": folder_path,
            "objectTypeId": object_type_id,
        }

    def create_folder(
        self,
        parent_folder_path: str,
        name: str,
        object_type_id: str = "cmis:folder",
        properties: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        parent_folder = self.repo.getObjectByPath(parent_folder_path)
        merged_properties = {
            "cmis:objectTypeId": object_type_id,
            **(properties or {}),
        }

        folder = parent_folder.createFolder(name, merged_properties)
        folder_props = folder.getProperties()

        return {
            "id": folder.getObjectId(),
            "name": folder_props.get("cmis:name", name),
            "parentFolderPath": parent_folder_path,
            "objectTypeId": object_type_id,
            "path": folder_props.get("cmis:path"),
        }

    def update_properties(self, object_id: str, properties: dict[str, Any]) -> dict[str, Any]:
        obj = self.repo.getObject(object_id)
        obj.updateProperties(properties)
        updated = obj.getProperties()
        return {
            "id": object_id,
            "name": updated.get("cmis:name"),
            "typeId": updated.get("cmis:objectTypeId"),
            "updatedFields": list(properties.keys()),
        }

    def download_document(self, object_id: str, target_path: str) -> dict[str, Any]:
        obj = self.repo.getObject(object_id)
        stream = obj.getContentStream()
        data = stream.read()

        output_path = Path(target_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(data)

        return {
            "id": object_id,
            "targetPath": str(output_path),
            "bytesWritten": len(data),
        }
