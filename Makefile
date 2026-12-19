.PHONY: dev test lint chart build

dev:
	docker compose -f compose.yaml up -d

test:
	python -m pytest

lint:
	helm lint deploy/helm/jaryan --strict

chart:
	helm template jaryan deploy/helm/jaryan
