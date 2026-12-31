# What it watches

## What it runs on

| Part | Who tells Prometheus |
|---|---|
| The cluster | its parts themselves, see [the cluster itself](#the-cluster-itself) |
| Nodes, pods, volumes | `node-exporter`, `kube-state-metrics` and the kubelets, in `cluster/` |
| RabbitMQ, ClickHouse | themselves |
| Postgres | CloudNativePG itself, or `postgres-exporter`. Both must ask [queries.yml](../cluster/postgres/queries.yml) |
| PgBouncer, Valkey | a second container in their pods |
| Kafka | an exporter by Strimzi, or `kafka-exporter` |
| Storage | SeaweedFS itself. In a cloud its provider watches it |
| Gateway | its proxies, also when the next certificate ends |
| Caddy | itself, where a product has one in front of its programs |
| Copies of the databases | the time of the last good nightly job, or that of the archive. On machines outside, what the storage itself has |

- **Postgres has no measures for each database**, as every customer has one. The usual ones made two rows for each of 837 databases. Ask
  `pg_stat_database` about a single one.
- **PgBouncer has two rows for each database that was busy in the last hour**, with the name of its database. It has no sum of them.
- **Not watched:** the Postgres and the storage of a cloud beyond what our queries see. Set alarms of the cloud for their disks and copies.

**Each technology has a folder in `cluster/`,** with how to find it (`jobs.yml`), its alerts with their tests, and its dashboard. A pod of any product in any
namespace is watched when it has these two, and nothing changes here:

```yaml
metadata: { labels: { watch: rabbitmq } }
spec: { containers: [{ ports: [{ name: metrics, containerPort: 15692 }] }] }
```

| `watch:` | What gives the measures on that port |
|---|---|
| `metap` | a program on [metap](https://github.com/metap-org/metap), its `INTERNAL_PORT`. `app` on the pod is its name in the alerts, `cell` its cell |
| `postgres` | `postgres-exporter` with [queries.yml](../cluster/postgres/queries.yml) and without its own ([an example](https://github.com/tuannm99/podzone/blob/master/deployments/kubernetes/postgres-exporter/postgres-exporter.yml)). CloudNativePG needs no label, but the queries |
| `pgbouncer` | `pgbouncer-exporter` as a second container |
| `kafka` | `kafka-exporter`. That of Strimzi needs no label |
| `valkey` | `redis_exporter` as a second container, also for Redis |
| `seaweedfs` | itself, with `-metricsPort` |
| `rabbitmq` | itself, with the plugin `rabbitmq_prometheus`, port 15692 |
| `clickhouse` | itself, port 9363, with the lines at the head of its `jobs.yml` in `config.d` |
| `caddy` | itself, with the global option `metrics` and a site such as `:2019 { metrics /metrics }`. `app` on the pod is its name, so `ServiceDown` tells of it |

A network policy must let the namespace `monitoring` in. The proxies of Envoy Gateway and the parts of RKE2 need nothing.

Tried on 2026-12-27 in k3s in Docker, with the stores of staging in one namespace and RabbitMQ and ClickHouse in another: all were found. A queue without a reader,
one with a slow reader, messages in a `.dlq`, RabbitMQ without memory, and ClickHouse with too many parts and with writes that it refused each brought their alert.
`RabbitPeersAway`, `ClickHouseWritesFail`, `ClickHouseReadOnly` and `ClickHouseReplicaBehind` have tests of their rules but were not caused.

- **`queries.yml` of Postgres needs version 16** for one measure of the alerts' numbers. With `postgres-exporter`, the time of the oldest transaction is
  that of its own login only. CloudNativePG sees all.
- **Of Strimzi's brokers** come numbers when `metricsConfig` of the `Kafka` names a ConfigMap with `cluster/kafka/measures.yml`. Without it the two
  dashboards of the brokers are empty, and that of topics and readers is not.

## The dashboards

Grafana opens with **All at a glance**: a tile for each program and each thing they stand on, green or red, then twelve numbers, the alerts that fire and the
newest errors. A click on a tile opens the page of it.

**Those of the technologies are not ours.** They come from who makes each, or are what most people use, and `dashboards/take.py` says from which commit.
`make dashboards` takes them again. Do not edit them: change the commit there, and look at the difference.

| Dashboard | From | Shows |
|---|---|---|
| Postgres | CloudNativePG | servers, replication, the log and its archive, backups, checkpoints, settings, transactions, locks, sizes |
| PgBouncer | Grafana Labs | who waits, connections, time of statements |
| Kafka: the brokers, and KRaft | Strimzi | controllers, partitions without enough copies, traffic, disks, Java, votes |
| Kafka: topics and readers | Strimzi | messages, and how far each reader is |
| Valkey and Redis | redis_exporter | memory, commands and their time, hits, keys that went |
| SeaweedFS | SeaweedFS | masters, volumes, filer, S3, upkeep |
| ClickHouse: a server | grafana.com 14192 | inserts, queries, merges, parts, ZooKeeper or Keeper, pools, distributed tables |
| ClickHouse: copies and Keeper, disks and network | Grafana Labs | queues of copies, read-only tables, latency |
| RabbitMQ | RabbitMQ | nodes, queues, messages, connections |
| Gateway: proxies, and what is behind it | Envoy Gateway | connections, answers, time, health of what is behind |
| Caddy | Grafana Labs | requests, answers, time |
| Node Exporter Full | rfmoz | everything about one machine |

Ours are only those that nobody else can have, or that nobody has: All at a glance, One program, Programs on metap, Logs, What it runs on, The cluster itself,
The watching itself, and one page of ClickHouse with who leads Keeper, how far copies are behind, its disks and the parts of a partition.

- A tile shows how many copies answer. It is red with 0 when one that ran in the last 6 hours is gone. A database counts when it answers itself: the program that
  measures it can be well while the database is away.
- A page of something that the cluster does not have is empty. So is a panel about a part that nobody uses, such as erasure coding of SeaweedFS.
- Postgres tells of its 50 busiest databases only, as there is one for each workspace.
- Prometheus keeps only what a dashboard or an alert asks for. `make check` fails when a dashboard asks for more, and when a ConfigMap is larger than
  `kubectl apply` takes.

## The cluster itself

RKE2 is watched too, by `cluster/rke2/`: etcd, API server, scheduler, controller manager, DNS, network, certificates and the copies of etcd.
The dashboard is "The cluster itself". Another kind of cluster has none of these parts, so there it says nothing.

**Each server needs these lines in its `/etc/rancher/rke2/config.yaml` for that.** Without them `MeasuresMissing` tells about etcd, scheduler and
controller manager.

```yaml
etcd-expose-metrics: true
supervisor-metrics: true
kube-controller-manager-arg: [bind-address=0.0.0.0]
kube-scheduler-arg: [bind-address=0.0.0.0]
```

**The firewall of the nodes must let only the nodes and the pods to these ports**, as etcd asks nobody for a password and tells its measures to all:

| Port | Of |
|---|---|
| 2381 | etcd |
| 9091 | network |
| 10257, 10259 | controller manager, scheduler |
| 9345, 10250 | RKE2, kubelet |

**A copy of etcd** is made each 12 hours on the disk of each node. To have them outside too, add `etcd-s3: true` and `etcd-s3-config-secret: etcd-copies`,
and make this once:

```bash
kubectl create secret generic etcd-copies -n kube-system --type etcd.rke2.cattle.io/s3-config-secret --from-literal=etcd-s3-endpoint=<host> \
  --from-literal=etcd-s3-bucket=<bucket> --from-literal=etcd-s3-access-key=<key> --from-literal=etcd-s3-secret-key=<secret>
```

`etcd` has all secrets of the cluster, so its copies are as secret as they are. The token of the first node is needed to read one, and must be kept elsewhere.

**When more than half of the servers are lost,** on one that is left:

```bash
kubectl get etcdsnapshotfiles      # before, or look into the bucket. Take the newest
systemctl stop rke2-server
rke2 server --cluster-reset --cluster-reset-restore-path=<name of the copy> --etcd-s3 --etcd-s3-endpoint=<host> --etcd-s3-bucket=<bucket> \
  --etcd-s3-access-key=<key> --etcd-s3-secret-key=<secret>
systemctl start rke2-server        # then on each other one: remove /var/lib/rancher/rke2/server/db and start it
```

This brings back what Kubernetes knows, and not the volumes. For a copy on the disk of that node leave out the lines with `s3`.

**Tried** on 2026-12-27 with three nodes of RKE2 1.35 in Docker:

| What was done | What came |
|---|---|
| All DNS off | `DnsAway` after 1 minute |
| The disk of etcd on one node made slow, 0.8 s for a write | `EtcdSlow` after 5 minutes. Kubernetes went on |
| So slow that etcd did not answer | RKE2 ended itself on that node, another took the lead, then `NodeAway` and `EtcdMemberAway` |
| Certificates for only 10 days | `ClusterCertificateEnds`. After a new start of RKE2 they had a year again |
| Two of three nodes off | `EtcdStopped` after 95 seconds. Pods on the third went on, also Prometheus |
| etcd from its copy in the storage | the API was back after 70 seconds. That the other two join again was not tried |

`DnsAlone`, `DnsFails`, `EtcdFull`, `EtcdChangesLeader`, `EtcdCopyOld`, `ClusterApiFails`, `NetworkFails`, `NodeShortOf` and `ClockWrong` have tests of their rules, or only a
look at their measures, but were not caused.

## Machines outside

What runs on a machine that is no node of the cluster, such as a RabbitMQ on a virtual machine, is named in a `*-machines.yml` that the
product puts into the ConfigMap `prometheus`, as it does with its alerts. [The example](../checks/all/machines.example.yml) has one of each kind.

| `watch` | What answers there |
|---|---|
| `machine` | node-exporter, started with `--collector.systemd` so that `UnitFailed` works, port 9100 |
| `postgres`, `pgbouncer`, `rabbitmq`, `clickhouse`, `valkey`, `kafka`, `seaweedfs` | the same as in a pod |
| `patroni`, `etcd` | a Postgres of several machines, ports 8008 and 2381. [ground](https://github.com/metap-org/ground) makes one, and opens them for `pg_monitor_from` |
| `valkey`, `clickhouse` as clusters | `ground` makes them too. Each Valkey also needs `cluster: <its name>`, or its alerts do not know who belongs together. Keeper is a second target of `clickhouse`, port 9364. Ports 9121, 15692, 9363 and 9364 are open for `valkey_monitor_from`, `rabbit_monitor_from` and `clickhouse_monitor_from` |
| `metap` | the port for measures of a program on metap, which also needs `service: <its name>` |

- Each needs `namespace`, which the alerts and dashboards show, and `node`, the name of the machine. `MachineAway` then keeps the other alerts about it quiet.
- The machine must let the nodes of the cluster in at these ports, and nobody else: the measures have no login.
- Its logs do not come here yet.
- **Copies of data** that a machine makes are in what its node-exporter shows, as `backup_*`: when the newest one was made, by asking the storage, whether the log
  arrives, and when one was last brought back in a try. `ground` writes these files for its Postgres and ClickHouse, and node-exporter must read their folder
  (`--collector.textfile.directory=/var/lib/prometheus/node-exporter`). A machine that makes no copies, as in dev, has none of these measures and no alerts.

## Logs

The dashboard "Logs" has the lines of all programs and of what they run on, for 90 days. It filters by environment, cell, program, level and text.
Click an alert in it for the lines of that program. A message about an alert has a link that does the same, if `GRAFANA_URL` is in the secret
`alertmanager`.

- Alloy runs on each node, reads the files of its pods and sends them to Loki. A line has the same `namespace`, `cell` and `service` as the measures of its
  program.
- Good answers to `/health`, `/ready` and `/metrics` are left out, as they are most of the lines of a quiet program.
- When Loki is away, Alloy waits for it and sends the lines later. After some minutes it gives up, and `LogsLost` tells it. No program waits for Loki.
- Loki takes 4 MB of lines a second at most, so that one broken program cannot fill the disk in a night.
- Loki asks for no password. Only Grafana, Alloy and Prometheus reach it, and the lines have ids of customers, so be careful who gets the password of Grafana.
- A search over many days reads every line. With 10 million lines it took 40 seconds, and after 3 minutes it ends. For more than that see [lines.md](lines.md).

## Where logs and traces are

Loki and Tempo write to an S3 of their own, and have only the last hour on their own disks. It is not the storage of the products, whose lines are wanted when it is away.

- **`cold` in `cluster/` is that S3:** SeaweedFS with one copy, on the disk of one node. When that disk dies, all old lines and traces are gone.
- **[An S3 outside](#an-s3-outside) of the cluster is better,** and with three nodes `cold` is what still has one copy.
- **When Loki or its node dies with its disk, up to about 75 minutes of lines are lost:** a line goes to the S3 after an hour at the latest, and the index
  that finds it every 15 minutes. For Tempo it is about half an hour. A restart alone loses nothing. With
  [three nodes](#watching-with-three-nodes) no line is lost.
- **Loki, Tempo and what packs old measures do not start while the S3 is away.** Those that run go on.
- **When the S3 is away nothing is lost,** as long as the disks of Loki and Tempo have room. The lines of the last hour can still be searched, and `LogsOnlyHere` tells it.
  **Older lines are then missing in a search without an error,** and come back up to 5 minutes after the S3 does.

Tried on 2026-12-27 in k3s in Docker: Loki and Tempo killed and their volumes deleted, and the S3 away for 16 minutes. A line of six days ago among 400,000 was found in
half a second to a second. Not tried: the deletion after 90 and 14 days.

How much room: Loki packs lines to an eighth. An order of a shop made 17 lines, about 5 KB.

| All day | For 90 days |
|---|---|
| 1 order a second | 5 GB |
| 20 orders a second | 100 GB, the volume of `cold` |
| 500 orders a second | 2.4 TB. Take an S3 outside, or fewer days (`retention_period` in `loki.yml`) |

Nothing is deleted sooner when the disk is full, but `DiskFills` tells it before.

### An S3 outside

Make three buckets, not those of the products, and a login that may read, write, delete and list in them. Then:

```bash
kubectl create secret generic cold -n monitoring --from-literal=S3_ACCESS_KEY=<yours> --from-literal=S3_SECRET_KEY=<yours>
kubectl create secret generic cold-ca -n monitoring --from-file=ca.crt      # only if the S3 has a certificate of your own
```

```yaml
resources: [https://github.com/metap-org/watch//three-nodes?ref=<commit>]
components: [https://github.com/metap-org/watch//s3-outside?ref=<commit>]
configMapGenerator:
  - name: cold
    namespace: monitoring
    behavior: merge
    literals: ['S3_ENDPOINT=s3.example.com', S3_REGION=eu-central-1, LOGS_BUCKET=shop-logs, TRACES_BUCKET=shop-traces, MEASURES_BUCKET=shop-measures]
```

- **`cold` is then gone from the cluster.** Its volume `data-cold-0` stays until you delete it.
- **Old lines do not move by themselves.** Copy the buckets with `rclone sync` before, once while all runs and once more with Loki and Tempo stopped. Or begin anew.
- **The buckets need no rule that deletes:** Loki does it after 90 days, Tempo after 14, Thanos after a year.
- **Use another S3 than that of the backups,** or at least another login: who can delete lines must not be able to delete backups.

Tried on 2026-12-30 in k3s in Docker with three nodes and an S3 with HTTPS and a certificate of our own: lines, traces and measures came there. While it had no
buckets Loki and Tempo did not start, and while it refused to write all three kept what they had and sent it later.

## Watching with three nodes

`three-nodes` is `cluster` with copies on other nodes. Take it when the cluster has three nodes or more:

| Part | Copies | While one node is off |
|---|---|---|
| Prometheus | 2, which each see all | Grafana shows both as one, through Thanos |
| Alertmanager | 2, which agree on who tells it | an alert still comes, and once |
| Loki | 3, which each have all lines | lines come in and are found. Without two of them no line is taken, and Alloy waits |
| Grafana, `kube-state-metrics`, the Alloy for traces | 1 | they start elsewhere, a minute and a half after the node is gone |
| Tempo, `cold` | 1 | no traces and no old lines and measures until their node is back. An S3 outside keeps the last two |

- **Measures stay for a year.** Prometheus has 30 days itself. Beside it Thanos copies them every 2 hours to the bucket `measures`, and Grafana finds them as before.
  All stay as they are: with fewer measures for old times the dashboards were empty, as they ask for the rate of 1 to 5 minutes.
- **Room for them:** about 8 GB a year for 1,000 series with both copies, guessed with 2 bytes for each measure. `count({__name__!=""})` says how many series there are.
- **After two faults within an hour a search can miss lines for a while.** Loki answers when two of three did, and those may be the two that were away. The third
  still has the lines, and they are found again when it wrote them to the S3, after 80 minutes at the latest.
- `MeasuresOnlyHere` and `MeasuresNotPacked` tell when Thanos cannot work, `AlertmanagersApart` when messages would come twice.
- **An upgrade takes one node at a time:** `kubectl drain` waits until what left the last node runs again (`budgets.yml`).
- There must be one `thanos-compact` for a bucket. So two clusters need two buckets.

Tried on 2026-12-27 in k3s in Docker with three nodes. The one with a Prometheus, an Alertmanager, a Loki, `cold` and `kube-state-metrics` was killed: no line and no
heartbeat was missing, and `NodeAway` came once, 5 minutes later. Then
a second Loki lost its disk: a third of the lines was not found at first, and all of them were once the third had written. A year of measures of our making was drawn in a quarter of a second. All of it together took 0.2 CPUs
and 1.4 GB of memory, without programs of ours to watch.

## Traces

A trace shows where the time of one request went: each call to another program, each statement, each wait for a connection, and the job that it
started. Tempo has them for 14 days. The ways to one, all in Grafana:

- a dot in the chart "99 of 100 are faster than" is a slow or failed request. Click it;
- open a line in the dashboard "Logs", then "Trace";
- in "Explore" with Tempo, `{name="job checkout.place" && duration>1s}` finds the slow ones. Each line of a trace leads back to its log.

What to know before you read one:

- **Most traces are not kept.** Alloy waits 10 seconds, then keeps those that failed, those that took 500 ms or longer, and 1 % of the others
  (`KEEP_PERCENT`). It keeps at most 300 spans a second of the failed ones, and as many of the slow ones. A trace is slow too when its job came late.
- A program with thousands of requests a second can make spans of some of them only.
- **The statements of quick work are not there.** A program only sends them when its request or job failed or took 100 ms (`TRACE_PARTS_MS`), as they are most of the
  spans and of the cost. A trace of 600 ms can so have a part of 80 ms without its statements.
- Jobs that ran together have the same time in each of their traces. The statements are in the trace that the link of the job leads to.
- A statement has no values, a request has its route and not its path, and a failed statement has its code and not its text.
- When nobody takes the spans, they are lost, and a program says so in its log once a minute. No request waits for them. `TracesLost` tells it when Tempo or
  Alloy refuse some.
- A program on metap sends its spans to `OTEL_EXPORTER_OTLP_ENDPOINT`, which is `http://traces.monitoring:4318`.
- There is one Alloy for them, as it must see all spans of a trace. While it starts again, about ten seconds of traces are lost.

## Alerts

`infrastructure.yml` has the rules about nodes, pods and the watching itself, and each folder those about its technology. Those that every program on metap
needs are in metap, and `cluster/metap/` has a copy of the version in `METAP`: `make metap-rules METAP=<commit>` takes another. The rules of a product are
[in its repository](../README.md#a-product). `make check` tests all.

Alertmanager tells Telegram, Slack and a mailbox about all alerts, and sends an SMS for the critical ones. It says it once for an environment,
again after 2 hours for a critical one and 12 for a warning, and when it is over, but that not by SMS. When a second program fails, the same message comes
again with both, after a minute for a critical one and 5 for a warning.

**In a cluster nobody is told until the secret `alertmanager` is there.** A channel without its settings is off, so it can begin with one:

| Channel | Settings |
|---|---|
| Telegram | `TELEGRAM_BOT_TOKEN` from @BotFather, `TELEGRAM_CHAT_ID` of the person or group. The bot must be in the group |
| Slack | `SLACK_WEBHOOK_URL`, an "incoming webhook" of a channel |
| Mail | `MAIL_TO`, `MAIL_FROM`, `SMTP_ADDRESS` as `host:port`, `SMTP_USER`, `SMTP_PASSWORD` |
| When all of it is gone | `HEARTBEAT_URL`, see [from outside](#from-outside) |
| Link to the logs | `GRAFANA_URL`, such as `https://grafana.example.com`. Without it the messages have no link |
| SMS | `SMS_URL`, `SMS_TO`, `SMS_PAYLOAD` such as `{"to": "TO", "body": "TEXT"}`, and `SMS_TOKEN` or `SMS_USER` with `SMS_PASSWORD`. The provider must take JSON, as Alertmanager cannot send forms, which Twilio wants |

```bash
# alerts.env, which is not for git: one NAME=value in each line, without quotes around the value
kubectl create secret generic alertmanager -n monitoring --from-env-file=alerts.env
kubectl rollout restart -n monitoring statefulset/alertmanager
kubectl logs -n monitoring alertmanager-0 | grep "alerts go to"
```

### mockhub in staging

`mockhub/` puts [mockhub](https://github.com/tuannm99/mockhub), which plays all four, into a staging cluster, in the namespace `mockhub`. The four channels end there, and a product can send its mails and SMS
there too, and nothing goes to a real person. The head of its `kustomization.yml` has the commands. The image has to be built once, as nobody publishes one:
`docker build` of that repository, then push it to a registry of yours and set `images` in a kustomization of your own.

- **To read what came:** `kubectl port-forward -n mockhub svc/mockhub 8686`, then http://localhost:8686 with any name and the token of the secret
  `mockhub`. All pods can send to it. Only the job below can read, as the mails have links to sign in.
- **Every 6 hours the job `alerts-try`** gives Alertmanager a critical alert and a warning, and looks whether each channel has them once, and the SMS
  only the critical one. Its log says which channel is wrong. When it did not succeed for 7 hours, `AlertsNotSeen` tells it.
  To try it now: `kubectl create job -n mockhub --from=cronjob/alerts-try try`, about a minute.
- **Not in production.** Alertmanager does not start with an address of mockhub where this folder is not applied, so a secret that was copied by mistake is
  noticed. For production the real channels have to be tried by hand, as nobody else can
  say that a phone rang: `kubectl exec -n monitoring alertmanager-0 -- amtool --alertmanager.url=http://localhost:9093 alert add Try severity=critical --annotation=summary=try`

Tried on 2026-12-27 in k3s in Docker with two nodes: all four channels got both alerts, with one and with two Alertmanagers. With a wrong setting for
each channel the job failed and named it. It also failed when the two Alertmanagers could not reach each other, and all came twice.

| Alert | What to do |
|---|---|
| `PromiseBreaks`, `PromiseSlips` | a promise of the product, see its own documents. Look for what fails with the dashboard "Logs" and the traces, as for `RequestsFail` |
| `SmsFails` | the log of the service has the answer of the provider: no money left, a login that ended, or it is away |
| `SmsLimit` | look in `meta_sms` who sends so many. Somebody abuses a page, or its limits are too low by now |
| `MailFails` | mails to people outside, not those about accounts. The log of the service has the answer of the mail server: it is away, a login that ended, or it refuses the sender |
| `MailLimit` | look in `meta_mail` who sends so many. A store sells more than `MAIL_PER_TENANT` allows, or somebody abuses a page |
| `ServiceDown`, `CopyDown` | look why the pods do not run |
| `DependencyDown` | bring back what `name` says. All goes on by itself after that |
| `RequestsFail`, `RequestsSlow` | look for "internal error" and "slow query" in the log of the service |
| `JobsLate`, `OutboxLate`, `PoolsWait` | more workers, or larger pools |
| `JobsFail` | the log of the worker. The job in `meta_queue_jobs` has the reason in `last_error` |
| `ChannelFails` | the log of Alertmanager has the answer of that channel. Mostly a key that ended, or an address that changed. `webhook` is SMS or the heartbeat |
| `AlertsNotSeen` | `kubectl logs -n mockhub -l app=alerts-try` says which channel is wrong. Only in [staging](#mockhub-in-staging) |
| `NothingMeasured`, `MeasuresMissing` | Prometheus finds no pods, or cannot reach them: labels, network or rights |
| `NodeAway`, `PodNotReady` | `kubectl describe` of the node or pod. A copy of Postgres or Kafka waits for its node |
| `NodeShortOf` | the node has too little memory, disk or processes left. `kubectl describe node` says for what |
| `ClockWrong` | the time server of the node (`timedatectl`, `chronyc tracking`) |
| `EtcdStopped` | bring back nodes until more than half of them run. If their disks are lost: [from a copy](#the-cluster-itself) |
| `EtcdMemberAway` | `journalctl -u rke2-server` on the node. Do not take another one away before it is back |
| `EtcdSlow`, `EtcdChangesLeader` | something else writes to that disk, or it is too slow. etcd wants an SSD of its own |
| `EtcdFull` | who writes so much into Kubernetes: `kubectl get events -A`, and what operators keep. Then `etcdctl defrag` |
| `EtcdCopyOld` | `kubectl get etcdsnapshotfiles`, and the log of `rke2-server` at the hours 0 and 12 |
| `ClusterApiFails` | the log of `kube-apiserver` in `kube-system`. Often etcd is slow |
| `ClusterCertificateEnds` | start `rke2-server` again on that node, one node after the other. It then makes new ones |
| `DnsAway`, `DnsAlone`, `DnsFails` | the pods `rke2-coredns` in `kube-system` |
| `NetworkFails` | the pod `rke2-canal` of that node |
| `DiskFull`, `DiskFills` | make room or a larger volume. Kubernetes ends pods on a node with less than 10 % left |
| `OutOfMemory`, `PodRestarts` | `kubectl logs --previous`. Then a higher limit, or look for the leak |
| `PostgresArchiveFails` | the storage outside and its key. Until then the log fills its disk, and Postgres stops when that is full |
| `PostgresConnections`, `PgBouncerWaits`, `PgBouncerBusy` | too few connections, or too many programs. PgBouncer uses one CPU, so more copies help |
| `PostgresReplicaBehind` | the disk and network of that node. If its log is gone, make the replica again |
| `PostgresTransactionIds` | a transaction that never ends, or a slot that nobody reads, stops vacuum. There are weeks left |
| `CopyOld` | the log of the last job, or the status of the archive (`kubectl describe objectstore`). A run by hand counts too. Where no copies are wanted, as in dev, `kubectl patch cronjob postgres-backup -p '{"spec":{"suspend":true}}'` keeps it quiet |
| `BackupOld` | `what` says of which program. Postgres: `journalctl -u ground-pg-backup` on the primary, by hand `systemctl start ground-pg-backup`. ClickHouse: the same with `ground-ch-backup`, on both copies |
| `BackupLogFails` | the storage of the copies and its key: `runuser -u postgres -- pgbackrest --stanza=<name> check`. Postgres stops when its disk is full of log |
| `BackupNotSeen` | `systemctl status ground-pg-backup-check.timer`, or `ground-ch-…`, and whether the storage answers from that machine |
| `BackupNotTried` | `journalctl -u ground-pg-backup-try`, or `ground-ch-…`. Mostly too little room on the disk. A copy that cannot be brought back is none |
| `PostgresNoPrimary` | `patronictl -c /etc/patroni/config.yml list` on any of its machines. Two of three have to run |
| `PostgresTwoPrimaries` | on the one that `patronictl list` does not call Leader: `systemctl restart patroni` |
| `PostgresMachineAway`, `PostgresEtcdAway` | the machine, then `journalctl -u patroni -u etcd`. If it is lost, put an empty one with the same address there and run `ground` again |
| `PostgresReplicaAlone` | `journalctl -u patroni` there. If its log is gone: `ground-pg-rejoin --yes` there |
| `PostgresMoved` | nothing, but look why the old one went |
| `PostgresPaused` | `patronictl resume` |
| `PostgresEtcdSlow` | something else writes to that disk, or it is too slow |
| `RabbitTakesNothing` | more memory or disk for RabbitMQ, or empty the queue that is largest. Until then all who send wait |
| `RabbitDeadMessages` | the log of the program that reads the queue says why it failed. Repair it, then move the messages back or delete them |
| `RabbitNobodyReads`, `RabbitReaderBehind` | the program that reads the queue is away or too slow. If nobody needs it any more, delete the queue |
| `RabbitPeersAway`, `RabbitNoMajority` | the network between its servers, or some are away: `rabbitmqctl cluster_status`. With more than half of them back all goes on. A lost machine: put an empty one with the same address there and run `ground` again |
| `ClickHouseManyParts`, `ClickHouseRefusesWrites` | write seldom and many rows at once, or turn on `async_insert`. A finer partition than a day makes it worse |
| `ClickHouseWritesFail` | `system.query_log`, `type != 'QueryFinish'` |
| `MachineAway` | the machine, then the network and firewall between it and the cluster |
| `MachineOutOfMemory` | `systemctl status` and `ps aux --sort=-rss` there |
| `UnitFailed` | `journalctl -u <the program>` on that machine |
| `ClickHouseReadOnly`, `ClickHouseReplicaBehind` | whether Keeper answers, then `system.replicas` |
| `ClickHouseKeeperAway` | the machine, then `journalctl -u clickhouse-keeper`. If it is lost, put an empty one with the same address there and run `ground` again |
| `ValkeyFull` | what fills it: `valkey-cli --bigkeys`. Then a larger `maxmemory`, or let it throw old keys away if it is only a cache |
| `ValkeyDiskFails` | room on its disk |
| `ValkeyNoPrimary` | `ground-valkey-status` on each machine. Sentinel needs two of three |
| `ValkeyPrimaryAlone` | the other two machines. It takes writes again when one of them is back |
| `ValkeyMachineAway`, `ValkeyReplicaAlone` | the machine, then `journalctl -u valkey-server -u valkey-sentinel`. If it is lost, put an empty one with the same address there and run `ground` again |
| `KafkaCopiesMissing`, `KafkaReaderBehind` | a broker is away, or the worker is too slow or down |
| `LogsLost` | see whether Loki runs and has room. Else the dashboard "Logs" shows which program writes so much |
| `AlertmanagersApart` | the network between the nodes, port 9094 with TCP and UDP |
| `MeasuresOnlyHere` | as `LogsOnlyHere`. There is time for 30 days |
| `MeasuresNotPacked` | the log of `thanos-compact-0` says which block is wrong. Move it out of the bucket, then start the pod again |
| `LogsOnlyHere` | whether `cold` runs and has room, or the S3 outside answers and takes the login. There is time until the disks of Loki and Tempo are full |
| `LinesLost`, `LinesWait`, `LinesOnlyHere` | [lines.md](lines.md#when-something-is-wrong) |
| `TracesLost` | see whether Tempo and `traces` run, and have room and memory |
| `GatewayDown`, `GatewayFails` | the pods in `envoy-gateway-system`, then what is behind it and has no measures of its own |
| `CertificateEnds` | `kubectl describe certificate -n gateway`. cert-manager should have made a new one two weeks ago |

A service that was taken away on purpose stays in `ServiceDown` for up to 6 hours. Silence it at http://localhost:9093 after
`kubectl port-forward -n monitoring svc/alertmanager 9093`.

## From outside

Nothing in the cluster can say that the cluster is gone. Two things do, and both are off until somebody sets them up:

1. **A heartbeat.** Make a check at a service such as healthchecks.io that expects a request every minute and waits 5 more. Put its address into the
   secret `alertmanager` as `HEARTBEAT_URL`. Alertmanager asks it while it and Prometheus work, and the service tells you when that stops. It takes a request
   with any body.
2. **`outside/`** on a small computer of another provider, with Docker. It asks for the addresses in `checks/targets.yml`, and has its own alerts and
   channels, and a heartbeat of its own. The head of its `compose.yml` has the commands.

A page alone says little, as it may come from a cache. Better is an address that only answers well when the program and its database do. A product has such
checks in a folder of its own, with `blackbox.yml` and `targets.yml`, and `CHECKS=<that folder> docker compose up -d` takes them.

Tried by stopping a whole Docker with its Prometheus and Alertmanager: the heartbeat of the cluster stopped at once, and "SiteAway" came from outside after 2 minutes
and 20 seconds. Not tried yet with a real cluster, a real service for heartbeats or real certificates.
