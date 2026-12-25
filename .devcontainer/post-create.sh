#!/usr/bin/env bash
# Runs once when the container is created (devcontainer.json's postCreateCommand).
set -euo pipefail

# Docker creates the root of a new anonymous volume as root. Give the three
# container-local volume roots under ~/.gemini to vscode, so that Antigravity can write
# its binaries, daemon state and install logs. Do not change the host-mounted ~/.gemini.
sudo chown vscode:vscode "$HOME/.gemini/bin" "$HOME/.gemini/antigravity" "$HOME/.gemini/logs"

# gpg reaches the owner's key only through the gpg-agent that VS Code forwards. When the
# forward drops, gpg starts a local agent that has no keys. That agent takes the socket,
# and signing fails with "No secret key" until the next reconnect. no-autostart stops
# the local agent: gpg then fails with "No agent running", and a reconnect fixes it.
install -d -m 0700 "$HOME/.gnupg"
grep -qxF no-autostart "$HOME/.gnupg/gpg.conf" 2>/dev/null \
  || echo no-autostart >> "$HOME/.gnupg/gpg.conf"

# The base image can lag behind security fixes to the trust stores. Debian's
# ca-certificates 20250419+deb13u1 and pip 26.2.2 (whose vendored certifi is 2026.10.19)
# drop "emSign ECC Root CA - G3", whose intermediates' private keys are guessable (the
# eMudhra/emSign incident, 2026-10). Both steps are no-ops once the image has caught up.
# The image's own Python by full path: the checkout's .venv survives rebuilds and can
# come first on PATH, and it has no pip.
PY=/usr/local/bin/python
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --only-upgrade ca-certificates
if ! "$PY" -c 'import sys
from importlib.metadata import version
sys.exit(tuple(map(int, version("pip").split(".")[:3])) < (26, 2, 2))'; then
  # By URL and hash, so the upgrade doesn't depend on the old pip's certifi.
  sudo "$PY" -m pip install -q --root-user-action=ignore \
    "pip @ https://files.pythonhosted.org/packages/3f/06/3e4420302363fbb71be3c7f35ce042f54bfca330e3e66b3a2e3c4cca579f/pip-26.2.2-py3-none-any.whl#sha256=fd7f4dfa8190e014013b9f08f3e973f4e4c26ffd179a204895533a7254813a70"
fi

# Codex CLI for terminal use; the VS Code extension bundles its own executable.
npm install -g @openai/codex

# Docker is Codex's isolation boundary. Use container-local system defaults without
# editing the host-mounted ~/.codex config. Interactive sessions load config.toml.
# Dev-team roles in `codex exec` use codex-noninteractive.toml, which never asks for
# approval, when the local .dev-team.toml sets [permissions].codex to that file.
sudo install -d -m 0755 /etc/codex
sudo install -m 0644 .devcontainer/codex-interactive.toml /etc/codex/config.toml
sudo install -m 0644 .devcontainer/codex-interactive.toml /etc/codex/codex-interactive.toml
sudo install -m 0644 .devcontainer/codex-noninteractive.toml /etc/codex/codex-noninteractive.toml

# Install the Antigravity CLI into ~/.local/bin so self-updates stay writable,
# and link it into /usr/local/bin so non-login shells find it on PATH. A network
# failure must not stop the plugin setup below. pipefail makes a curl failure fail
# the condition. Link agy only after a successful install.
if ! { curl -fsSL https://antigravity.google/cli/install.sh | bash \
    && sudo ln -sf "$HOME/.local/bin/agy" /usr/local/bin/agy; }; then
  echo "post-create: Antigravity CLI not installed; rerun the install later" >&2
fi

# Install container-local Antigravity CLI settings for --settings launches.
# Docker provides isolation; this container cannot create Linux namespaces.
sudo install -d -m 0755 /etc/antigravity
sudo install -m 0644 .devcontainer/antigravity.json /etc/antigravity/settings.json

# Install container-local non-interactive Claude Code settings for --settings launches.
# Dev-team roles in `claude -p` use this file when the local .dev-team.toml sets
# [permissions].claude to /etc/claude/claude-noninteractive.json. Docker provides isolation.
sudo install -d -m 0755 /etc/claude
sudo install -m 0644 .devcontainer/claude-noninteractive.json /etc/claude/claude-noninteractive.json

# Shared dev-team workflow. Each client registers its own plugin; failure in one must
# not skip the other. Network failure must not prevent container creation; rerun the
# affected client's commands below later. Use these user-scope commands, not the
# project-scope command in README.md.
# Claude: register the marketplace and install the plugin at user scope, so one copy
# serves every repo and updates once. Project registration rewrites a tracked
# declaration and drops autoUpdate.
# Re-registering at user scope also drops existing user preferences, so only add the
# marketplace when it is absent. Installing again is a no-op. A failed listing or
# parsing step is nonfatal.
if ! { claude_marketplace_state=$(claude plugin marketplace list --json | python3 -c '
import json, sys
registered = any(item["name"] == "j3ko-agent-plugins" for item in json.load(sys.stdin))
print("registered" if registered else "missing")') \
    && { if [ "$claude_marketplace_state" = missing ]; then
      claude plugin marketplace add j3ko/agent-plugins --scope user
    fi; } \
    && claude plugin install dev-team@j3ko-agent-plugins --scope user; }; then
  echo "post-create: Claude dev-team plugin not installed; if the old j3ko-agents marketplace is registered, first run 'claude plugin marketplace remove j3ko-agents'; then rerun its commands in .devcontainer/post-create.sh" >&2
fi

# User-scope registration writes the marketplace into the user settings without
# autoUpdate, so Claude never refreshes it. There is no CLI flag for it: turn it on in
# the user settings, unless the entry is missing or already sets autoUpdate either way.
if ! python3 - "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json" <<'EOF'
import json, sys
from pathlib import Path
path = Path(sys.argv[1])
if not path.exists():
    sys.exit(0)
settings = json.loads(path.read_text())
entry = settings.get("extraKnownMarketplaces", {}).get("j3ko-agent-plugins")
if isinstance(entry, dict) and "autoUpdate" not in entry:
    entry["autoUpdate"] = True
    path.write_text(json.dumps(settings, indent=2) + "\n")
EOF
then
  echo "post-create: could not turn on Claude auto-update for j3ko-agent-plugins; rerun its step in .devcontainer/post-create.sh" >&2
fi

if ! { codex plugin marketplace add j3ko/agent-plugins \
    && codex plugin add dev-team@j3ko-agent-plugins; }; then
  echo "post-create: Codex dev-team plugin not installed; if the old j3ko-agents marketplace is registered, first run 'codex plugin marketplace remove j3ko-agents'; then rerun its commands in .devcontainer/post-create.sh" >&2
fi

echo "post-create: In Codex CLI, review and trust the dev-team SessionStart hook in /hooks, then fully restart Codex."
echo "post-create: Fully restart again after the hook reports role changes. Updated plugin bundles may need renewed trust."
