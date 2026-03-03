from cmis_mcp.config import CMISConfig
from cmislib.model import CmisClient

cfg = CMISConfig.from_env()
client = CmisClient(cfg.url, cfg.username, cfg.password)
repo = client.getRepository(cfg.repository_id)

print("repo type:", type(repo))

for label, action in [
    ("query", lambda: repo.query("SELECT cmis:objectId, cmis:name FROM cmis:document", searchAllVersions=False)),
    ("getObjectByPath", lambda: repo.getObjectByPath("/Temp")),
    ("getObjectRoot", lambda: repo.getObject("root")),
    ("getTypeChildren", lambda: repo.getTypeChildren("cmis:document")),
]:
    try:
        result = action()
        if label == "query":
            first = next(iter(result), None)
            print(label, "ok", bool(first))
        else:
            print(label, "ok", type(result))
    except Exception as exc:  # noqa: BLE001
        print(label, "err", type(exc).__name__, exc)
