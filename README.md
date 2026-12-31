# watch

Watches a Kubernetes cluster and all products in it: measures, logs, traces and alerts. Made for RKE2, and used by podzone and other products on
[metap](https://github.com/metap-org/metap). A product keeps only the rules of its own business.

| Folder | What it is |
|---|---|
| [`cluster/`](cluster/kustomization.yml) | Prometheus, Alertmanager, Grafana, Loki, Tempo, and a folder for each technology with its alerts and dashboards. Once for each cluster |
| [`three-nodes/`](three-nodes/kustomization.yml) | instead of `cluster/`, with copies on three nodes and measures for a year |
| [`lines/`](docs/lines.md) | ClickHouse, for a product with so many requests that a search in Loki takes too long. Add it to one of the two |
| [`s3-outside/`](docs/what.md#an-s3-outside) | keeps logs, traces and old measures in an S3 outside of the cluster. Add it to one of the first two |
| [`mockhub/`](mockhub/kustomization.yml) | plays Telegram, Slack, mail and SMS in staging, so nobody real is told |
| [`dashboards/`](dashboards/take.py) | where the dashboards of each technology come from. `make dashboards` takes them |
| [`outside/`](outside/compose.yml) | looks at a site from another place, for when the whole cluster is gone |

[What it watches](docs/what.md) says what each part does, what every alert means and what to do about it.

## Start

```bash
kubectl create namespace monitoring
kubectl create secret generic grafana -n monitoring --from-literal=password=<yours>
kubectl create secret generic cold -n monitoring --from-literal=S3_ACCESS_KEY=watch --from-literal=S3_SECRET_KEY="$(openssl rand -hex 24)"
kubectl create secret generic alertmanager -n monitoring --from-env-file=<yours>      # who is told, see docs/what.md
kubectl apply -k cluster          # or three-nodes
kubectl port-forward -n monitoring svc/grafana 3000
```

## A product

Prometheus finds a pod in any namespace by a label and a port with the name `metrics`, so a new program or database needs nothing here:

```yaml
metadata: { labels: { app: checkout, watch: metap } }      # or postgres, rabbitmq, clickhouse, ... see docs/what.md
spec: { containers: [{ ports: [{ name: metrics, containerPort: 4000 }] }] }
```

A network policy must let the namespace `monitoring` in.

What is on a machine outside of the cluster is named in a file, see [Machines outside](docs/what.md#machines-outside).

Its own rules and dashboards are a kustomize component in the repository of the product. The names of the files say what they are: `*-alerts.yml`, `*-jobs.yml`, `*.json`.

```yaml
apiVersion: kustomize.config.k8s.io/v1alpha1
kind: Component
configMapGenerator:
  - { name: prometheus, namespace: monitoring, behavior: merge, files: [shop-alerts.yml=alerts.yml] }
  - { name: dashboards, namespace: monitoring, behavior: merge, files: [shop.json=dashboard.json] }
```

A cluster then has one `kustomization.yml` that puts together what it needs. Always name a commit, and not a branch:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources: [https://github.com/metap-org/watch//cluster?ref=<commit>]
components:
  - https://github.com/metap-org/watch//lines?ref=<commit>
  - <the component of the product>
```

- An alert needs the label `severity`: `critical` wakes somebody, `warning` can wait.
- When it says better what `JobsLate` or `JobsFail` of metap mean for one kind of job, give it `instead_of: JobsLate` and `kind: <that kind>`. Then only yours is told.
- [podzone](https://github.com/tuannm99/podzone/tree/master/deployments/kubernetes/monitoring) is an example.

## Change something

`make check` runs the tests of all alerts and looks whether everything can be applied. Each alert has a test, and a line in the
table of [what.md](docs/what.md#alerts) that says what to do.
