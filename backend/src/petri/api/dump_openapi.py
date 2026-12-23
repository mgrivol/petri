"""Print the OpenAPI schema: `python -m petri.api.dump_openapi`."""

import json

from petri.api import app

if __name__ == "__main__":
    print(json.dumps(app.openapi(), indent=2))
