"""Finds a file that nobody applies, a dashboard that cannot be read, two dashboards with the same address, a ConfigMap that is too
large for `kubectl apply`, and a dashboard that asks for a measure that Prometheus does not keep."""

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
        # These two are for the Postgres and the Kafka of a product.
        if path.is_dir() or name.endswith("_test.yml") or name in ("kustomization.yml", "postgres/queries.yml", "kafka/measures.yml"):
            continue
        if name not in listed:
            wrong.append(f"{folder}/kustomization.yml does not have {name}")
        if path.suffix == ".json":
            uid = json.loads(path.read_text())["uid"]
            if uid in seen:
                wrong.append(f"{name} and {seen[uid]} have the same uid {uid}")
            seen[uid] = name

# `kubectl apply` keeps all of an object in an annotation too, which takes 262,144 bytes. A product adds dashboards of its own.
most = 200_000
listed = (root / "cluster/kustomization.yml").read_text().split("configMapGenerator:")[1]
for part in re.split(r"\n  - (?=name: |\{ name: )", listed)[1:]:
    files = re.findall(r"(?:^      - |files: \[|, |=)([\w./-]+\.\w+)(?=[\],\s])", part, re.M)
    # In the annotation it is JSON, where each line end and quote takes two bytes.
    size = sum(len(json.dumps((root / "cluster" / f).read_text())) for f in files)
    if size > most:
        wrong.append(f"the ConfigMap {part.split('name: ')[1].split()[0].strip(',')} has {size} bytes, more than {most}")

# A dashboard whose measures Prometheus throws away is empty, and nobody would know why.
kinds = "ClickHouse|SeaweedFS|caddy|envoy|kafka|pgbouncer|rabbitmq|redis"
gone = {
    # Of an older version.
    "ClickHouseMetrics_PartsInMemory",
}
labels = {"kafka_broker", "kafka_partition", "kafka_topic", "pgbouncer_cluster", "rabbitmq_cluster", "rabbitmq_endpoint", "rabbitmq_node", "rabbitmq_version",
          "envoy_cluster_name", "envoy_http_conn_manager_prefix", "envoy_response_code_class", "envoy_tls_certificate"}
for jobs in sorted((root / "cluster").glob("*/jobs.yml")):
    # A regex over several lines ends each with a backslash, as YAML has it.
    text = re.sub(r"\\\n\s*", "", jobs.read_text())
    kept = [re.compile(r) for r in re.findall(r"""source_labels: \[__name__\](?:, |\n\s*)regex: ["']?(.+?)["']?(?:, action: keep|\n\s*action: keep)""", text)]
    if not kept:
        continue
    for board in jobs.parent.glob("*.json"):
        def queries(panels):
            for panel in panels:
                yield from (t.get("expr", "") for t in panel.get("targets") or [])
                yield from queries(panel.get("panels") or [])
        # What is in quotes is the value of a label.
        asked = {m for q in queries(json.loads(board.read_text())["panels"]) for m in re.findall(rf"\b(?:{kinds})\w*_\w+", re.sub(r'"[^"]*"', "", q))}
        for measure in sorted(asked - gone - labels):
            if not any(k.fullmatch(measure) for k in kept):
                wrong.append(f"{board.relative_to(root)} asks for {measure}, and {jobs.relative_to(root)} does not keep it")

print("\n".join(wrong) or "all files are applied")
sys.exit(bool(wrong))
