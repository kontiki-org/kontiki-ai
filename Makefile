# Kontiki service. See README.md.

PACKAGE ?= kontiki_ai

export POETRY_VIRTUALENVS_CREATE := true
export POETRY_VIRTUALENVS_IN_PROJECT := true

.PHONY: install run-amqp down-amqp test fmt lint check publish

install:
	poetry install

# LavinMQ only — Behave owns the registry mock (do not start a real Registry).
run-amqp:
	docker compose up -d --wait --wait-timeout 60 lavinmq

down-amqp:
	docker compose down

test:
	@if [ -z "$$(find tests/integration -name '*.feature' 2>/dev/null)" ]; then \
		echo "no features"; \
	else \
		$(MAKE) run-amqp; \
		poetry install; \
		poetry run behave tests/integration --stop; \
	fi

fmt:
	poetry run isort $(PACKAGE) tests
	poetry run black $(PACKAGE) tests

lint:
	poetry run flake8 $(PACKAGE) tests

check: fmt lint

# Tag and push the version already set in pyproject.toml.
# Bump first if needed: poetry version x.y.z && git commit …
# Actions publishes ghcr.io/<owner>/kontiki-ai:<version> and the PyPI
# package kontiki-ai at that version.
publish:
	@version=$$(poetry version -s); \
	printf '%s' "$$version" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$$' || { \
		echo "pyproject.toml version must be x.y.z, got: $$version" >&2; \
		exit 1; \
	}; \
	echo "Publishing $$version"; \
	git tag "$$version"; \
	git push origin HEAD; \
	git push origin "$$version"
