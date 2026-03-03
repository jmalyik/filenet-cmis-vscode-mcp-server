from __future__ import annotations

import xml.etree.ElementTree as ET

import requests
from requests.auth import HTTPBasicAuth

from cmis_mcp.config import CMISConfig


def main() -> int:
    cfg = CMISConfig.from_env()
    response = requests.get(
        cfg.url,
        auth=HTTPBasicAuth(cfg.username, cfg.password),
        timeout=30,
        headers={
            "Accept": "application/atomsvc+xml, application/xml;q=0.9,*/*;q=0.8",
        },
    )

    print("status:", response.status_code)
    print("content-type:", response.headers.get("Content-Type", ""))

    text = response.text
    print("body-head:\n", text[:1200])

    if response.status_code != 200:
        return 1

    namespaces = {
        "app": "http://www.w3.org/2007/app",
        "atom": "http://www.w3.org/2005/Atom",
        "cmisra": "http://docs.oasis-open.org/ns/cmis/restatom/200908/",
        "cmis": "http://docs.oasis-open.org/ns/cmis/core/200908/",
    }

    root = ET.fromstring(text.encode("utf-8"))
    workspaces = root.findall("app:workspace", namespaces)
    print("workspaces:", len(workspaces))

    for idx, ws in enumerate(workspaces[:10], start=1):
        title = ws.findtext("atom:title", default="", namespaces=namespaces)
        repo_info = ws.find("cmisra:repositoryInfo", namespaces)
        repo_id = ""
        repo_name = ""
        if repo_info is not None:
            repo_id = repo_info.findtext("cmis:repositoryId", default="", namespaces=namespaces)
            repo_name = repo_info.findtext("cmis:repositoryName", default="", namespaces=namespaces)
        print(f"[{idx}] title={title!r} repositoryId={repo_id!r} repositoryName={repo_name!r}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
