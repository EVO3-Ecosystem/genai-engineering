# Rebuild everything from the live arXiv API. Models download from the Hugging Face Hub (HF_TOKEN optional).
.PHONY: data index golden eval figures test all
PY ?= python

data:
	$(PY) src/fetch_arxiv.py
index:
	$(PY) src/build_index.py
golden:
	$(PY) evals/build_golden.py
eval: index golden
	$(PY) evals/run_evals.py
figures:
	$(PY) generate_figures.py
test:
	$(PY) -m pytest -q
all: data eval figures test
