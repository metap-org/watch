# Lines of requests, searched by any field

`lines/` adds a ClickHouse to the watching. It takes the lines that tell all about one request: who asked, for what, what was answered, and why.
Every field of such a line can be searched and counted, over months.

## When to take it

Loki finds a line by its program and time, and reads all the others for the rest. That is enough for a product with a few requests a second. ClickHouse has each field for
itself and reads only that.

The same 10 million lines of a gateway over 30 days (500 bytes each, 5 GB), measured on 2026-12-27 with 2 CPUs and 4 GB for each, both with their
lines in a SeaweedFS on the same computer:

| | Loki | ClickHouse |
|---|---|---|
| Find one request by its id | 47 s | 1.4 s, the first time 3.4 s |
| Count the requests of one address | 35 to 37 s | 1.4 s, first 2.1 s |
| Count what a field deep inside says (`waf.action`) | 35 to 36 s | 1.5 s, first 3.3 s |
| Which of 2,000 sites fails most | refuses: more than 500 results | 2.7 s, first 3.9 s |
| CPU for one search | 67 to 80 s | 1 to 3 s |
| Read for one search | 7 to 8 GB | 0.3 to 0.6 GB |
| Memory for one search | the whole program had 0.5 to 2.8 GB | 9 to 31 MB |
| Room in the storage | 100 bytes a line | 58 bytes a line |

Much of a line here is two random ids, which nothing can pack. Loki was asked alone. ClickHouse was asked while Loki still took its lines in, and later alone with the
three quarters of the lines that were in the S3, which gave 1.6 to 2.2 s. Not measured: billions of lines, and an S3 that is far away.

Take it when searches in the dashboard "Logs" take too long, or when somebody has to count by a field. It costs another program with 1 to 4 GB of memory.

## Set it up

```bash
kubectl create secret generic lines -n monitoring --from-literal=WRITE_PASSWORD="$(openssl rand -hex 24)" --from-literal=READ_PASSWORD="$(openssl rand -hex 24)"
```

Name the component in the `kustomization.yml` that is applied, and give the pods of the product a label:

```yaml
components: [https://github.com/metap-org/watch//lines?ref=<commit>]
```

```yaml
metadata: { labels: { lines: wide } }
```

From then on a line of these pods goes to ClickHouse **instead of Loki** when it is JSON and has the fields `path` and `status`. All others go to Loki as before,
such as errors and what a program says when it starts. A line may have any other fields, and nothing has to be told beforehand. Up to 1,024 different ones are fast.

An S3 outside: name [`s3-outside`](what.md#an-s3-outside) too, and set `LINES_URL=https://<address>/<bucket>/lines/` with the other values. The bucket may be one of the others, as `lines/` is a folder of it.
The certificate must be one that everybody knows: ClickHouse does not read `cold-ca`.

## Search

The dashboard "Requests, by any field" takes two fields with their values, and counts by a third. A field inside another has a point: `waf.action`. "Explore" with "Lines" takes SQL:

```sql
SELECT line.ip::String AS ip, count() AS requests FROM lines.lines
WHERE $__timeFilter(time) AND service = 'edge' AND line.status::Int64 = 403 GROUP BY ip ORDER BY requests DESC LIMIT 20
```

- Always write the type of a field, `::String` or `::Int64`.
- A search may take 60 seconds and 2 GB of memory. The login of Grafana can only read, and only this table.

## Where the lines are

| Age | Where |
|---|---|
| up to 7 days | the disk of ClickHouse |
| 7 to 187 days | the S3 of the watching, and searched there |
| older | deleted |

- **When the disk of ClickHouse is lost, so are the last 7 days.** A new one with an empty disk finds all lines in the S3 by itself.
- With less than a tenth of the disk free, lines go to the S3 sooner.
- **The columns and the days of the table cannot be changed**, as ClickHouse does not change a table in such a storage. Another number of days needs a second table
  in `tables.xml` with another UUID, and the old one until its lines are too old. New fields in a line need nothing.
- There must be one ClickHouse for a folder in the S3.

## When something is wrong

| What happens | What it means |
|---|---|
| ClickHouse is away | Alloy waits with up to 50,000 lines in memory, and the rest stay in the files of the node, about 50 MB for each container. `LinesWait` tells it. The lines for Loki do not wait. All come later, and once |
| `LinesLost` | ClickHouse answered no, and Alloy does not ask again: a wrong password, no memory or a full disk. `kubectl logs -n monitoring clickhouse-0` says which |
| `LinesOnlyHere` | the S3 is away or refuses the login. New lines are taken as long as the disk has room. A search that needs old lines waits and then fails, so none are missing without an error |
| Alloy starts again | the lines that it had in memory are lost, normally those of 2 seconds |

Tried on 2026-12-27 in k3s in Docker, with 1,800 lines a second from one pod: ClickHouse killed, and the S3 away for two minutes. All 637,202 lines were there afterwards, each once. A
ClickHouse with an empty disk had its 7.5 million lines from the S3 after 8 seconds. Not tried: that lines are deleted after 187 days, a restart of Alloy, several nodes, and an S3 outside.
