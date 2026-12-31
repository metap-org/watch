#!/usr/bin/env python3
"""Takes the dashboards that the makers of each technology keep, or that most people use. `make dashboards`.

The panels stay as they are. What changes: names of labels that are different here, and values that Grafana has by itself are left
out, as an object of Kubernetes takes no more than 262,144 bytes. To take newer ones, change the commit and look at the difference.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent.parent / "cluster"

STRIMZI = "strimzi/strimzi-kafka-operator f997598671e8ac2ec0194d45d153175650b1a92a examples/metrics/grafana-dashboards/"
GATEWAY = "envoyproxy/gateway 47915cf0b7c892860e05c59e212820c94e1065c5 charts/gateway-addons-helm/dashboards/"
MIXINS = "grafana/jsonnet-libs f263d3d42cb9c33d324ab8a2ea366b9a03af4df3 "
# cadvisor and kube-state-metrics have other jobs here, and rows of cadvisor have no image.
CONTAINERS = [('job="kubelet", metrics_path="/metrics/cadvisor", ', ""), (', image!=""', ""), ('job="kube-state-metrics", ', "")]
# The memory that counts against the limit, as everywhere here.
USAGE = [("container_memory_usage_bytes", "container_memory_working_set_bytes")]
MIXIN_JOB = [('job=~"integrations/clickhouse",', ""), ('job=~"integrations/clickhouse"', "")]

# file: (repository commit path, uid, title, what is replaced in its text)
TAKEN = {
    "postgres/cloudnativepg.json": (
        "cloudnative-pg/grafana-dashboards 01f62f5f8d88712323fafcdbf0a5e9ccde98b6c6 charts/cluster/grafana-dashboard.json",
        "postgres", "Postgres (CloudNativePG)",
        # postgres-exporter has no "collector", and this one has a row for each server too.
        CONTAINERS + [("cnpg_collector_up", "cnpg_pg_replication_lag")]),
    "postgres/pgbouncer.json": (MIXINS + "pgbouncer-mixin/dashboards_out/pgbouncer-overview.json", "pgbouncer", "PgBouncer", []),
    "kafka/kafka.json": (STRIMZI + "strimzi-kafka.json", "kafka", "Kafka: the brokers (Strimzi)", USAGE),
    "kafka/kraft.json": (STRIMZI + "strimzi-kraft.json", "kafka-kraft", "Kafka: KRaft (Strimzi)", USAGE),
    "kafka/exporter.json": (STRIMZI + "strimzi-kafka-exporter.json", "kafka-exporter", "Kafka: topics and readers (Strimzi)", []),
    "valkey/redis.json": ("oliver006/redis_exporter 58066a1483aa17e6164b60e326e7ac9f2f7abbf6 contrib/grafana_prometheus_redis_dashboard.json", "valkey", "Valkey and Redis (redis_exporter)", []),
    "seaweedfs/seaweedfs.json": ("seaweedfs/seaweedfs 1eaf47aeb3ffbacf9e0139639567603f8abef628 other/metrics/grafana_seaweedfs.json", "seaweedfs", "SeaweedFS",
        # One job for all its parts.
        [(f'job="seaweedfs-{part}"', 'job="storage"') for part in ("master", "volume", "filer")] + [('job=~"seaweedfs-.*"', 'job="storage"')]),
    "rabbitmq/rabbitmq.json": ("rabbitmq/rabbitmq-server 92e7e71c7b5db2270fc2c0850603241a44818fcc deps/rabbitmq_prometheus/docker/grafana/dashboards/RabbitMQ-Overview.json", "rabbitmq", "RabbitMQ", []),
    # 14192 of grafana.com.
    "clickhouse/server.json": (
        "apecloud/kubeblocks-addons e837732e968a55f7f7e532338f3a43b0b513d48b addons/clickhouse/dashboards/clickhouse.json", "clickhouse-server", "ClickHouse: a server (14192)", [
            (', app_kubernetes_io_instance=~"$cluster", apps_kubeblocks_io_component_name=~"$component", pod=~"$instance"', ', instance=~"$instance"'),
            (', app_kubernetes_io_instance=~"$cluster", apps_kubeblocks_io_component_name=~"$component"', ""),
            ("}, pod)", "}, instance)"),
            # Its name since version 23.
            ("ClickHouseProfileEvents_MergesTimeMilliseconds", "ClickHouseProfileEvents_MergeTotalMilliseconds"),
        ]),
    "clickhouse/replica.json": (MIXINS + "clickhouse-mixin/dashboards_out/clickhouse-replica.json", "clickhouse-replica", "ClickHouse: copies and Keeper (Grafana Labs)", MIXIN_JOB),
    "clickhouse/latency.json": (MIXINS + "clickhouse-mixin/dashboards_out/clickhouse-latency.json", "clickhouse-latency", "ClickHouse: disks and network (Grafana Labs)", MIXIN_JOB),
    "envoy/proxies.json": (GATEWAY + "envoy-proxy-global.json", "envoy", "Gateway: proxies (Envoy Gateway)", []),
    "envoy/routes.json": (GATEWAY + "envoy-clusters.json", "envoy-routes", "Gateway: what is behind it (Envoy Gateway)", []),
    "caddy/caddy.json": (MIXINS + "caddy-mixin/dashboards_out/caddy-overview.json", "caddy", "Caddy (Grafana Labs)", []),
    "node-exporter.json": ("rfmoz/grafana-dashboards 379822b9c49a10a3d42c3eec5ed8e6b24271c7bc prometheus/node-exporter-full.json", "node-exporter", "Node Exporter Full", []),
}

# Variables that nothing here has.
WITHOUT = {"clickhouse/server.json": ("cluster", "component")}

# What a time series has anyway.
USUAL = {
    "axisCenteredZero": False, "axisColorMode": "text", "axisLabel": "", "axisPlacement": "auto", "barAlignment": 0, "barWidthFactor": 0.6,
    "drawStyle": "line", "gradientMode": "none", "hideFrom": {"legend": False, "tooltip": False, "viz": False}, "insertNulls": False,
    "lineInterpolation": "linear", "lineWidth": 1, "pointSize": 5, "scaleDistribution": {"type": "linear"}, "showPoints": "auto",
    "spanNulls": False, "stacking": {"group": "A", "mode": "none"}, "thresholdsStyle": {"mode": "off"}, "fillOpacity": 0,
    "axisBorderShow": False,
}


def smaller(panel):
    panel.pop("pluginVersion", None)
    defaults = panel.get("fieldConfig", {}).get("defaults", {})
    if panel["type"] == "timeseries" and "custom" in defaults:
        defaults["custom"] = {k: v for k, v in defaults["custom"].items() if k not in USUAL or USUAL[k] != v}
    if defaults.get("mappings") == []:
        del defaults["mappings"]
    for target in panel.get("targets") or []:
        # They are the same as that of the panel.
        if target.get("datasource") == panel.get("datasource"):
            target.pop("datasource", None)
        for key in ("exemplar", "hide", "instant", "useBackend", "fullMetaSearch", "disableTextWrap"):
            if target.get(key) is False:
                del target[key]
        for key in ("interval", "metric", "step", "legendLink"):
            if target.get(key) in ("", None):
                target.pop(key, None)
    for one in panel.get("panels") or []:
        smaller(one)


def take(file, source, uid, title, replaced):
    repository, commit, path = source.split()
    with urllib.request.urlopen(f"https://raw.githubusercontent.com/{repository}/{commit}/{path}") as answer:
        text = answer.read().decode()
    board = json.loads(text)
    for key in ("__inputs", "__requires", "__elements", "id", "iteration", "gnetId", "weekStart", "version"):
        board.pop(key, None)

    def change(value):
        if isinstance(value, dict):
            return {k: change(v) for k, v in value.items()}
        if isinstance(value, list):
            return [change(v) for v in value]
        if isinstance(value, str):
            for old, new in replaced:
                value = value.replace(old, new)
        return value

    for old, _ in replaced:
        if json.dumps(old)[1:-1] not in json.dumps(board).replace("\\\\\\\"", "\\\""):
            print(f"{file}: nothing has {old!r}")
    board = change(board)
    board.update(uid=uid, title=title, editable=False, tags=["watch"], refresh="30s", time={"from": "now-1h", "to": "now"},
                 description=f"From https://github.com/{repository}, {path} at {commit[:12]}. Taken by dashboards/take.py: do not edit.")
    board["links"] = [
        {"title": "All at a glance", "type": "link", "url": "/d/overview", "icon": "dashboard", "keepTime": True},
        {"title": "More about", "type": "dashboards", "tags": ["watch"], "asDropdown": True, "keepTime": True},
    ]
    # Grafana here has one Prometheus and one Loki, so nobody has to choose.
    board["templating"]["list"] = [v for v in board["templating"]["list"] if v["name"] not in WITHOUT.get(file, ())]
    for variable in board["templating"]["list"]:
        if variable["type"] == "datasource":
            variable.update(hide=2, current={}, regex="", includeAll=False, multi=False)
        else:
            variable["current"] = {}
            variable.pop("options", None) if variable["type"] == "query" else None
            if variable["type"] == "query":
                variable["refresh"] = 2
    for panel in board["panels"]:
        smaller(panel)
    # A line for each panel, so that a newer one shows what is different.
    panels = ",\n".join(json.dumps(p, ensure_ascii=False, separators=(",", ":")) for p in board.pop("panels"))
    head = json.dumps(board, ensure_ascii=False, separators=(",", ":"))
    out = ROOT / file
    out.write_text(f'{head[:-1]},"panels":[\n{panels}\n]}}\n')
    json.loads(out.read_text())
    print(f"{file}: {len(json.dumps(out.read_text()))} bytes")


if __name__ == "__main__":
    wanted = sys.argv[1:]
    for name, how in TAKEN.items():
        if not wanted or name in wanted:
            take(name, *how)
