.PHONY: up down seed demo test bench lint web-dev

up:            ## Start PostGIS, the API (:8000) and the web app (:3000)
	docker compose up -d --build

down:
	docker compose down

seed:          ## Re-load the sample deforestation alerts (also done automatically by `make up`)
	docker compose run --rm seed

demo:          ## Run an analysis on the sample supplier plots
	curl -s -F file=@data/sample/supplier_plots.geojson -F name="Demo co-op" localhost:8000/analyses | python3 -m json.tool

test:          ## Run the test suite (needs `docker compose up -d db`)
	cd backend && python -m pytest -v

bench:
	cd backend && PYTHONPATH=. python ../scripts/benchmark.py

lint:
	cd backend && ruff check .
	cd frontend && npm run lint && npm run typecheck

web-dev:       ## Run the web app in dev mode against a local API
	cd frontend && npm install && npm run dev
