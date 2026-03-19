# Contributing to Open Kiro

## Development Setup

```bash
git clone https://github.com/aleck31/open-kiro.git
cd open-kiro
uv sync
cp .env.example .env  # edit with your config
```

## Running

```bash
openkiro api           # API Gateway
openkiro dashboard     # Dashboard
openkiro all           # Both together
```

## Testing & Linting

```bash
uv run pytest tests/ -v    # 30 tests
uv run ruff check src/     # linter
```

## Code Conventions

- Standard `logging` (not loguru)
- Type hints everywhere
- Secrets in `.env`, app config in `config.toml`
- Chinese UI text are fine

## Pull Requests

1. Create a feature branch (`git checkout -b feature/my-feature`)
2. Run tests and ruff before committing
3. Write a concise commit message
4. Open a PR against `master`

## Reporting Issues

Please include:
- Python version
- kiro-cli version
- Error logs (redact any API keys or tokens)
- Steps to reproduce
