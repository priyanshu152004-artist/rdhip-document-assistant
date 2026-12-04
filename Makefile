.PHONY: up down test eval scenario seed dev clean

up:            ## build and start (http://localhost:8000)
	docker compose up --build

down:
	docker compose down

test:          ## run the test suite inside the container
	docker compose run --rm app pytest -q

eval:          ## retrieval and citation evaluation -> eval/results.md
	docker compose run --rm app python eval/run_eval.py

scenario:      ## run the panel scenario against the running app
	python scripts/panel_scenario.py --url http://localhost:8000

seed:          ## regenerate the sample PDF set
	python seed/generate_corpus.py

dev:           ## run locally without Docker (needs tesseract + poppler)
	uvicorn app.main:app --reload --port 8000

clean:
	docker compose down -v
	rm -rf data .pytest_cache
