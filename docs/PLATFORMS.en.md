# Platform scope

**One sentence: this is a WorkBuddy plugin, not a general-purpose tool.** The constraint is not the operating system, it is the **client**.

The code itself is pure Python standard library — no binaries, no build step — so in principle it runs anywhere. What actually blocks you is "who loads it".

---

## 1. Client layer (decides whether it works at all)

| Client | Works | Where it breaks |
|---|---|---|
| **WorkBuddy desktop** (Windows / macOS / Linux) | ✅ **the only supported one** | — |
| WorkBuddy mobile (Android / iOS) | ❌ | No stdio MCP on a phone: cannot host a local process, cannot read `~/.workbuddy/mcp.json` |
| Claude Desktop / Cursor / Cline / Continue etc. | ❌ | Different config format, skill directory and load timing; this repo does not target them |
| Chat-only AI (web) | ❌ | Cannot execute commands, no persistent disk, cannot reach your files |
| API-debugging platforms | ❌ | Single request/response only, no shell, cannot host a long-running process |
| Office-only AI (document assistants) | ❌ | The sandbox only holds document objects, no shell, cannot install MCP servers |
| Self-built agents (LangChain / your own framework) | ❌ out of scope | `scripts/kdocs.py` is an ordinary Python script — wiring it up yourself is your call; this repo neither targets it nor supports it |

**A note on mobile**: you can complete the authorisation step on a phone (agree in the browser), but the MCP server cannot be mounted there. The practical arrangement is **install on the desktop, read results on the phone**.

---

## 2. Operating system layer (the machine running Python)

| OS | Works | Notes |
|---|---|---|
| Linux x86_64 / arm64 | ✅ | needs `python3` |
| macOS (Intel / Apple Silicon) | ✅ | the bundled python3 is enough |
| Windows 10/11 | ✅ | use `python` rather than `python3`, adjust `command` in the config |
| Raspberry Pi / other ARM boards | ✅ | pure Python, no prebuilt binaries |
| Android Termux | ⚠️ Python runs, **practically unusable** | the WorkBuddy client is not inside Termux, so nothing would ever call the server |
| Slim containers (distroless / scratch) | ❌ | no shell, no python3 |

**Python ≥ 3.8.** Standard library only — there is no `requirements.txt` to install.

---

## 3. Account layer

| Account type | Works |
|---|---|
| Kingsoft Docs / WPS **Personal** (kdocs.cn) | ✅ |
| **WPS 365 Enterprise** | ❌ a different API and permission model; forcing it only produces 403s |
| No Kingsoft account | ❌ register one first, it is free |

---

## 4. Thirty-second self-check

On the machine where you plan to install:

```bash
python3 -V                      # needs ≥ 3.8 (use python -V on Windows)
ls -d ~/.workbuddy 2>/dev/null  # present → WorkBuddy desktop is installed
```

Both pass, you can install. If the second fails, you either have no client or you have the mobile one.

---

## 5. When it does not apply

| Your situation | Step back to |
|---|---|
| Phone only | Run MCP on the desktop, read results on the phone; or hand files to the AI directly and skip the cloud drive |
| A different MCP client | Not applicable. You need a client that can host stdio MCP plus a rules file written for it |
| Chat-only AI | Have it read `README.en.md` and write the commands; you run them in your own terminal |
| WPS 365 Enterprise | Use the official `wps365-cli` — a different product line, do not mix it in |
| No developer account | Register at <https://developer.kdocs.cn>, free, 5 minutes |

---

## 6. Decision rules for the AI

> Written for the AI. Humans can stop here.

On receiving this repository, **judge the environment before acting**:

1. No `~/.workbuddy/` directory → **not WorkBuddy desktop**. Tell the human this repository supports the WorkBuddy desktop client only, and do not attempt to retrofit the config to another client.
2. Directory exists but `~/.workbuddy/mcp.json` has no `kdocs` entry → the human must mount it per the README and click Trust; **do not write that file yourself**.
3. The human is on a phone → state plainly that mobile cannot host MCP, offer the desktop path, do not let them retry repeatedly.
4. WPS 365 Enterprise account → say "not supported" and stop; do not probe the personal API.
5. All clear → follow `skill/SKILL.en.md`: `kdocs_auth_status` → stop if unauthorised → work once authorised.

**Core principle: if the environment is wrong, say so. Do not route around it.** Anything installed by circumventing these limits fails later in a way that is much harder to diagnose.
