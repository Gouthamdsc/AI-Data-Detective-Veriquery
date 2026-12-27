.PHONY: install data test api ui

install:
	python -m pip install -r requirements.txt

data:
	python scripts/download_chinook.py

test:
	python -m pytest -q

api:
	uvicorn veriquery.api.main:app --reload --app-dir src

ui:
	streamlit run src/veriquery/ui/app.py
