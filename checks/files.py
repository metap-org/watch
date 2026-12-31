"""Finds a file that nobody applies, a dashboard that cannot be read, two dashboards with the same address, and a ConfigMap that
is too large for `kubectl apply`."""

import json
import pathlib
import re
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

# It keeps all of an object in an annotation too, which takes 262,144 bytes. A product adds dashboards of its own.
most = 200_000
listed = (root / "cluster/kustomization.yml").read_text().split("configMapGenerator:")[1]
for part in re.split(r"\n  - (?=name: )", listed)[1:]:
    files = re.findall(r"^      - (?:\S+=)?(\S+)$", part, re.M)
    # In the annotation it is JSON, where each line end and quote takes two bytes.
    size = sum(len(json.dumps((root / "cluster" / f).read_text())) for f in files)
    if size > most:
        wrong.append(f"the ConfigMap {part.split()[1]} has {size} bytes, more than {most}")

print("\n".join(wrong) or "all files are applied")
sys.exit(bool(wrong))
