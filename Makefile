.PHONY: install dev test demo run lint clean

install:
	pip install -e .

dev:
	pip install -e ".[dev]"

test:
	pytest -q

demo:
	python -m algotrader.cli run --demo --dry-run

run:
	python -m algotrader.cli run

backtest:
	python -m algotrader.cli backtest --demo

clean:
	rm -rf .pytest_cache __pycache__ */__pycache__ .coverage build dist *.egg-info
