#!/bin/sh
# Whether Prometheus takes its settings, with the jobs and alerts of all folders. In the image of Prometheus, with cluster/ at /w.
# Not with --syntax-only, which does not look into the jobs of the folders.
set -e
cd /w
cp prometheus.yml infrastructure.yml /etc/prometheus/
for file in */jobs.yml */alerts.yml; do
	cp "$file" "/etc/prometheus/$(echo "$file" | tr / -)"
done
# What a pod has.
account=/var/run/secrets/kubernetes.io/serviceaccount
mkdir -p $account
touch $account/ca.crt $account/token
promtool check config /etc/prometheus/prometheus.yml
