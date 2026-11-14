# Contributing

1. Branch from the default branch; one concern per PR.
2. Install dependencies: `pip install torch --index-url https://download.pytorch.org/whl/cpu` then `pip install -r requirements.txt`.
3. Run `pytest` and `ruff check scripts tests` before you open a PR.
4. Update project READMEs and data documentation whenever data or models change.
5. Never commit secrets; copy `.env.example` to `.env` (ignored).
