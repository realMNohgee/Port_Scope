# Port_Scope 🔍
![CI](https://github.com/realMNohgee/Port_Scope/actions/workflows/ci.yml/badge.svg) ![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg) ![License](https://img.shields.io/badge/license-MIT-blue.svg)

**Local port usage dashboard. See who's listening, find conflicts, suggest free ports. Zero dependencies, pure Python stdlib.**

Port_Scope gives you instant visibility into what's happening on your machine's network ports. Built for developers and sysadmins who need to debug port collisions, find available ports, or just understand what's listening where — without installing anything.

> Part of the **Trust & Reliability Layer for Agentic AI** — provenance, economics, truth, and interop tools for people building on agentic models.

## Why it exists

Port conflicts are a silent source of deployment failures, debugging headaches, and "it works on my machine" moments. Most port tools require installing `nmap`, `netstat`, or platform-specific packages. Port_Scope runs on any macOS or Linux system with just Python 3 and gives you the full picture in one command.

## One tool, many domains

| Domain | What Port_Scope does |
|---|---|
| 🔧 **DevOps** | Audit listening ports before deployments, detect conflicts in CI |
| 🐛 **Debugging** | Instantly identify what process is squatting on your port |
| 🏗️ **Development** | Find free ports for new services without guesswork |
| 🔒 **Security** | Audit open ports and unexpected listeners on any machine |

## Install

```bash
git clone git@github.com:realMNohgee/Port_Scope.git
cd Port_Scope
python3 port_scope.py --help
```

## Quick start

```bash
# See everything listening
python3 port_scope.py list

# Who's on port 8000?
python3 port_scope.py who 8000

# Find 5 free ports starting from 3000
python3 port_scope.py free --count 5 --start 3000

# Detect port conflicts
python3 port_scope.py conflicts

# Scan a range for open ports
python3 port_scope.py scan --range 8000-8010

# Everything outputs JSON for pipelines
python3 port_scope.py list --format json
```

## Commands

| Command | Description |
|---|---|
| `list` | Show all listening ports with process name, PID, protocol, address |
| `who <port>` | Identify what process is using a specific port |
| `free [--count N] [--start PORT]` | Suggest N free ports starting from PORT |
| `conflicts` | Detect port conflicts: multiple processes on the same listen port |
| `scan [--range START-END] [--timeout S]` | Scan a port range, report open/closed/filtered |

All commands support `--format text|json`.

## License

MIT — see [LICENSE](LICENSE).

---

🧰 **[Tool on Hermtica Marketplace](https://hermtica.com/marketplace)** — the open, agent-agnostic marketplace for AI agent tools.
