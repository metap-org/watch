.PHONY: help check rules configs folders dashboards metap-rules mockhub-image
PROMETHEUS := prom/prometheus:v3.5.0
ALLOY := grafana/alloy:v1.23.0
KUBECTL ?= kubectl
# Whose rules cluster/metap has. `make metap-rules METAP=<commit>` takes another.
METAP ?= $(shell cat METAP)

help:
	@echo "make check          the tests of all rules, and whether all files can be applied. Needs Docker, kubectl and Python"
	@echo "make dashboards     take those of the makers of each technology, at the commits in dashboards/take.py"
	@echo "make metap-rules    take the rules of metap (METAP=<commit>)"
	@echo "make mockhub-image  build and push the mockhub of staging"

check: rules configs folders

rules:
	docker run --rm -v $(CURDIR):/w:ro -w /w --entrypoint sh $(PROMETHEUS) -c 'promtool test rules */*_test.yml */*/*_test.yml'

configs:
	docker run --rm -v $(CURDIR):/w:ro --entrypoint sh $(ALLOY) -c 'for f in /w/cluster/*.alloy /w/lines/*.alloy; do alloy fmt -t $$f || exit 1; done'
	docker run --rm --user root -v $(CURDIR)/cluster:/w:ro -v $(CURDIR)/checks/config.sh:/config.sh:ro --entrypoint sh $(PROMETHEUS) /config.sh
	python3 checks/files.py

# Each as it is applied, and three-nodes with the component lines.
folders:
	$(KUBECTL) kustomize cluster >/dev/null
	$(KUBECTL) kustomize three-nodes >/dev/null
	$(KUBECTL) kustomize mockhub >/dev/null
	$(KUBECTL) kustomize checks/all >/dev/null
	$(KUBECTL) kustomize checks/s3-outside | (! grep -n 'cold:8333')

dashboards:
	python3 dashboards/take.py

metap-rules:
	curl -fsS https://raw.githubusercontent.com/metap-org/metap/$(METAP)/pkg/observe/rules/alerts.yml -o cluster/metap/alerts.yml
	curl -fsS https://raw.githubusercontent.com/metap-org/metap/$(METAP)/pkg/observe/rules/alerts_test.yml -o cluster/metap/alerts_test.yml
	curl -fsS https://raw.githubusercontent.com/metap-org/metap/$(METAP)/pkg/observe/rules/dashboard.json -o cluster/metap/dashboard.json
	echo $(METAP) > METAP

# Nobody publishes one. The first build takes long.
MOCKHUB = 278feb3f32b5147ecfcc4f0eb857e14b827b443b
mockhub-image:
	docker build -t tuannm99/podzone-mockhub:$(MOCKHUB) https://github.com/tuannm99/mockhub.git#$(MOCKHUB)
	docker push tuannm99/podzone-mockhub:$(MOCKHUB)
