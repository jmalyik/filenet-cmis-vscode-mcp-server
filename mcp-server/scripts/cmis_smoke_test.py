from __future__ import annotations

import argparse
import json
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from cmis_mcp import server


def _print_block(title: str, payload: Any) -> None:
    print(f"\n=== {title} ===")
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))


def _run_step(name: str, func: Callable[[], Any], failures: list[str]) -> Any | None:
    try:
        result = func()
        _print_block(name, result)
        return result
    except Exception as exc:  # noqa: BLE001
        failures.append(f"{name}: {type(exc).__name__}: {exc}")
        print(f"\n=== {name} FAILED ===")
        print(f"{type(exc).__name__}: {exc}")
        return None


def _ensure_folder_for_writes(folder_path: str, failures: list[str]) -> str | None:
    if not folder_path.startswith("/"):
        failures.append(f"ensure_folder: invalid path '{folder_path}' (must start with '/')")
        return None

    checked = _run_step(
        f"check_folder_exists ({folder_path})",
        lambda: server.check_folder_exists(folder_path=folder_path),
        failures,
    )
    if checked is None:
        return None

    ensured = _run_step(
        f"ensure_folder ({folder_path})",
        lambda: server.ensure_folder(folder_path=folder_path),
        failures,
    )
    if ensured is None:
        return None

    verified = _run_step(
        f"ensure_folder verify ({folder_path})",
        lambda: server.check_folder_exists(folder_path=folder_path),
        failures,
    )
    if not verified or not verified.get("exists"):
        failures.append(f"ensure_folder verify ({folder_path}): folder still missing after ensure.")
        return None

    return folder_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run local smoke tests against CMIS MCP tools without VSIX packaging."
    )
    parser.add_argument("--prefix", default="", help="Prefix for discover_document_classes")
    parser.add_argument("--limit", type=int, default=20, help="Result limit for list/query operations")
    parser.add_argument("--folder", default="/", help="Folder path used for browse/create tests")
    parser.add_argument(
        "--run-write-tests",
        action="store_true",
        help="Also run create/update/download tests (writes one test document).",
    )
    args = parser.parse_args()

    failures: list[str] = []

    _run_step("ping", server.ping, failures)

    repositories = _run_step("list_repositories", server.list_repositories, failures)
    connection = _run_step("check_connection", server.check_connection, failures)

    if not connection or not connection.get("connected"):
        print("\nConnection not established; skipping schema/query/write tests.")
        if failures:
            print("\nFailures:")
            for failure in failures:
                print(f"- {failure}")
            return 1
        return 1

    classes = _run_step(
        "discover_document_classes",
        lambda: server.discover_document_classes(prefix=args.prefix, limit=args.limit),
        failures,
    )

    if classes:
        first_type_id = classes[0].get("id")
        if first_type_id:
            _run_step(
                f"inspect_type_properties ({first_type_id})",
                lambda: server.inspect_type_properties(type_id=first_type_id),
                failures,
            )

    _run_step(
        f"browse_folder ({args.folder})",
        lambda: server.browse_folder(folder_path=args.folder, limit=args.limit),
        failures,
    )

    _run_step(
        "query_documents",
        lambda: server.query_documents(
            cmis_query="SELECT cmis:objectId, cmis:name, cmis:objectTypeId FROM cmis:folder",
            limit=args.limit,
        ),
        failures,
    )

    if args.run_write_tests:
        write_folder = _ensure_folder_for_writes(args.folder, failures)
        if not write_folder:
            print("\nSkipping write tests because target folder could not be prepared.")
            write_folder = None

        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        test_name = f"mcp-smoke-{timestamp}.txt"

        created = None
        if write_folder:
            created = _run_step(
                "create_document",
                lambda: server.create_document(
                    folder_path=write_folder,
                    name=test_name,
                    content=f"CMIS MCP smoke test at {timestamp}",
                    mime_type="text/plain",
                ),
                failures,
            )

        if created and created.get("id"):
            object_id = created["id"]

            _run_step(
                "update_document_metadata",
                lambda: server.update_document_metadata(
                    object_id=object_id,
                    properties={"cmis:name": test_name},
                ),
                failures,
            )

            with tempfile.TemporaryDirectory() as temp_dir:
                download_path = Path(temp_dir) / test_name
                _run_step(
                    "download_document",
                    lambda: server.download_document(object_id=object_id, target_path=str(download_path)),
                    failures,
                )

    print("\n=== SUMMARY ===")
    if failures:
        print("Smoke test completed with failures:")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print("Smoke test completed successfully.")
    if repositories is not None:
        print(f"Repository count: {len(repositories)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
