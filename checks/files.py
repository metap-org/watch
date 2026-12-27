"""Finds a file that nobody applies, a dashboard that cannot be read, and two dashboards with the same address."""

import json
import pathlib
import sys

root = pathlib.Path(__file__).parent.parent
wrong, seen = [], {}
for folder in ("cluster", "lines"):
    listed = (root / folder / "kustomization.yml").read_text()
    for path in sorted((root / folder).rglob("*")):
        name = str(path.relative_to(root / folder))
        # queries.yml is for the Postgres of a product.
        if path.is_dir() or name.endswith("_test.yml") or name in ("kustomization.yml", "postgres/queries.yml"):
            continue
        if name not in listed:
            wrong.append(f"{folder}/kustomization.yml does not have {name}")
        if path.suffix == ".json":
            uid = json.loads(path.read_text())["uid"]
            if uid in seen:
                wrong.append(f"{name} and {seen[uid]} have the same uid {uid}")
            seen[uid] = name

print("\n".join(wrong) or "all files are applied")
sys.exit(bool(wrong))
