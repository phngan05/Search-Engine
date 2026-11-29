import json
import os

import httpx

from .generate import objects


def main():
    payload = "\n".join(json.dumps(o) for o in objects(os.getenv("ELASTICSEARCH_INDEX", "papers-v1"))) + "\n"
    response = httpx.post(os.getenv("KIBANA_URL", "http://localhost:5601") + "/api/saved_objects/_import",
                          params={"overwrite": "true"}, headers={"kbn-xsrf": "true"},
                          files={"file": ("dashboard.ndjson", payload, "application/ndjson")}, timeout=60)
    response.raise_for_status()
    result = response.json()
    if not result.get("success"):
        raise RuntimeError(f"Dashboard import failed: {result}")
    print(json.dumps({"success": True, "objects": result.get("successCount")}))


if __name__ == "__main__":
    main()
