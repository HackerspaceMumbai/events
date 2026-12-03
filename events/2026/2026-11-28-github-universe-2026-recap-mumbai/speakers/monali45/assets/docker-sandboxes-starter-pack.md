# Docker Sandboxes starter pack

Docker Sandboxes run AI coding agents in isolated environments. Local sandboxes
use microVMs with their own filesystem, network, and Docker daemon; cloud
sandboxes run on Docker-managed infrastructure.

## Get started

1. [Install the `sbx` CLI](https://docs.docker.com/ai/sandboxes/install/) and sign in to Docker.
2. Set up authentication for your chosen agent. For GitHub Copilot, see the
   [Copilot kit instructions](https://hub.docker.com/r/sbx/copilot).
3. From your project directory, start a sandbox:

   ```sh
   sbx run sbx/copilot:latest .
   ```

4. Review the agent's changes before running or committing them.

The Copilot kit starts Copilot with `--yolo`, allowing tool execution without
approval prompts. A directly mounted workspace is writable, so changes appear
on your host immediately. Review the
[security model](https://docs.docker.com/ai/sandboxes/security/) and consider
[clone mode](https://docs.docker.com/ai/sandboxes/usage/#clone-mode) for a
private in-sandbox clone.

## Sandbox kits

Kits package agents, tools, and configuration into reusable sandbox
environments. Explore the [Docker Hub kit catalog](https://hub.docker.com/search?type=sbx_kit):

- [GitHub Copilot](https://hub.docker.com/r/sbx/copilot) - Copilot CLI and a development environment.
- [Claude Code](https://hub.docker.com/r/sbx/claude) - Anthropic's coding agent.
- [Codex](https://hub.docker.com/r/sbx/codex) - OpenAI's coding agent.
- [Shell](https://hub.docker.com/r/sbx/shell) - Bash development environment with Docker, Git, and Python.

## Useful documentation

- [Docker Sandboxes overview](https://docs.docker.com/ai/sandboxes/) - Local and cloud options.
- [Local getting started guide](https://docs.docker.com/ai/sandboxes/get-started/) - First sandbox, network policy, and lifecycle.
- [Agents](https://docs.docker.com/ai/sandboxes/agents/) - Supported agents and authentication.
- [Customize with kits](https://docs.docker.com/ai/sandboxes/customize/) - Create and use reusable environments.
- [Security model](https://docs.docker.com/ai/sandboxes/security/) - Isolation, workspace access, credentials, and network policy.
- [`sbx` CLI reference](https://docs.docker.com/reference/cli/sbx/) - Commands and options.
