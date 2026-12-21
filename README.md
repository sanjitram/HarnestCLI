# HarnestCLI

An agentic lightweight terminal coding assistant built with Python 3.12 and Google's
Gen AI SDK. It uses a manual function-calling loop, keeps conversation history
for the terminal session, and scopes repository access to `--repo`.

## Install

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env`. Never commit the `.env` file.
Docker must be installed and available to the current user for test execution.
Tests run against a temporary snapshot that excludes sensitive/generated paths
and symlinks, mounted read-only with networking disabled, no host environment
passed through, a read-only container filesystem, resource limits, and a
timeout. There is deliberately no fallback to executing tests on the host.

## Run

```bash
python main.py --repo ./workspace
```

Example request:

```text
Inspect the repository, implement the missing pagination function and run the tests.
```

The harness lists tool calls, shows diffs, and requires explicit approval before
writing files. It does not expose a general-purpose shell tool. Use `/help`,
`/clear`, or `/exit` at the input prompt.

## Configuration

Copy `harness.example.json` and pass its location with `--config`. It can
configure the system prompt, available tools, per-tool enable/disable
permissions, iteration limit, test command, test timeout, and Docker image.
Disabled tools are enforced in the executor, not just hidden from the model.
Modification approval remains mandatory and cannot be disabled by config.

The test command is run by a shell *inside* the isolated container; treat
repository test code and custom test commands as untrusted. Do not mount
additional host paths or pass secrets to the container.

## Run harness unit tests
Demo tests included
```bash
python -m unittest discover -s tests -v
```

The demonstration app and tests live in `workspace/`. Its `paginate` function
is intentionally incomplete so the agent can inspect, implement, and test it.
