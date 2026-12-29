# Contribution Guidelines

Contributing to this project should be as easy and transparent as possible, whether it's:

- Reporting a bug
- Discussing the current state of the code
- Submitting a fix
- Proposing new features

## GitHub Workflow

GitHub is used to host code, track issues and feature requests, and accept pull requests.

1. Fork the repository and create your branch from `main`.
2. Update the documentation in `README.md` / `docs/` when behavior or options change.
3. Keep `custom_components/brandweerrooster/strings.json`, `translations/en.json`, and `translations/nl.json` in exact key parity.
4. Make sure formatting, linting, and tests pass (see below).
5. Open a pull request!

See [docs/architecture.md](docs/architecture.md) for the module map, data flow, and API v2 endpoints.

## Reporting Bugs

Open a bug report via [GitHub Issues](https://github.com/kdjager/ha-brandweerrooster/issues) and include:

- A clear summary and steps to reproduce
- Expected vs. actual behavior
- Your Home Assistant version, integration version, and host (`www.brandweerrooster.nl` or `www.fireservicerota.co.uk`)
- Relevant debug log lines and your redacted **Diagnostics** JSON (see [docs/troubleshooting.md](docs/troubleshooting.md))

## Coding Style & Validation

This repository uses [Ruff](https://docs.astral.sh/ruff/) with strict rules (`select = ["ALL"]` in `.ruff.toml`, max line length 88):

```bash
python3 -m ruff format . --check
python3 -m ruff check .
./scripts/typecheck
```

## Testing

Install the pinned test dependencies into a dedicated virtual environment (kept separate from `requirements_dev.txt`):

```bash
python3 -m pip install -r requirements_test.txt
```

Run the full test suite with coverage enforcement (minimum 95%, matching the `.github/workflows/test.yml` CI workflow):

```bash
./scripts/test
```

You can pass extra `pytest` arguments directly, or override the interpreter path via `PYTEST_BIN=/path/to/pytest ./scripts/test -v`.

### Dev Container

A VS Code dev container is included with a standalone Home Assistant instance configured via [`config/configuration.yaml`](config/configuration.yaml). Start Home Assistant inside the container with:

```bash
hass -c config
```

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
