# Family of Kontiki services. See README.md.

PY ?= python3

.PHONY: up run test image fmt lint check down

up:
	mkdir -p logs
	docker compose up -d --wait

run:
	$(PY) scripts/dev.py run "$(SERVICE)"

test:
	$(PY) scripts/dev.py test "$(SERVICE)"

image:
	$(PY) scripts/dev.py image "$(SERVICE)"

fmt:
	$(PY) scripts/dev.py fmt

lint:
	$(PY) scripts/dev.py lint

check: fmt lint

down:
	docker compose down
