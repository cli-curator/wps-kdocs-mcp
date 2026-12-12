# wps-kdocs-mcp

**English** · [中文](README.md)

![MCP handshake: initialize → tools/list, 12 tools (real output)](docs/demo.png)

**Connect Kingsoft Docs / WPS Personal cloud storage to WorkBuddy.** Zero third-party dependencies, standard library only, credentials stay on your own machine.

> ## ⚠️ WorkBuddy only
>
> **No other AI platform, and no other MCP client, will work.** This is not "untested" — it is bound by design to specific WorkBuddy mechanisms:
>
> | Bound to | Where / how WorkBuddy does it | What happens elsewhere |
> |---|---|---|
> | MCP config | `~/.workbuddy/mcp.json` | Different path, different fields, different naming |
> | Skill directory | `~/.codebuddy/skills/kdocs-connector/` | Most clients have no "skill" layer at all |
> | `SKILL.md` format | frontmatter `name` + `description` | Format not recognised, rules never load |
> | Tool list loading | at session start | Some require a process restart, some a manual refresh |
> | First connection | you must click "Trust" | No such step, or it has another name |
>
> **A desktop client is mandatory.** A stdio MCP server spawns a Python process on your machine; phones (Android / iOS) cannot do that — they can view results, not host the server.
>
> Two further boundaries: **personal `kdocs.cn` only**; **WPS 365 Enterprise** is a different API and out of scope.
>
> Per-item reasoning, a 30-second self-check, and what to do when it does not apply → [`docs/PLATFORMS.en.md`](docs/PLATFORMS.en.md)

---

## Two ways to install

| Way | For | How |
|---|---|---|
| **Clone the repo** (recommended) | you want it working and current | `git clone https://github.com/cli-curator/wps-kdocs-mcp.git` |
| **Download the package** | you just want to use it | `kdocs-connector.zip` from the [v1.2.1 release](https://github.com/cli-curator/wps-kdocs-mcp/releases/tag/v1.2.1) |

The English package is `kdocs-connector-en.zip` on the same release. Both packages are built from `main` and contain the same code — only the documentation language differs.

---

## First, who does what

Half of this is human work and half is the AI's. **Do not let the AI attempt the human steps** — it will only produce a stream of 401s and leave you both stuck.

| | Human (once, ~5 minutes) | AI (every conversation, automatic) |
|---|---|---|
| 1 | Register an app at [developer.kdocs.cn](https://developer.kdocs.cn), obtain `app_id` / `app_key` | Call `kdocs_auth_status` to check authorisation |
| 2 | Click "Agree" in the browser, hand the `code` back | Once authorised, call `kdocs_list` / `kdocs_search` / `kdocs_read_text` |
| 3 | Decide whether to delete, which folder to upload to — anything with consequences | Present results in a readable form; ask when unsure |

**What the AI must never do** (hard rules in `skill/SKILL.md`):

- ❌ Register an app itself, guess `app_id`, forge a token
- ❌ Click "Agree" on the human's behalf — it has no browser and no access to your account
- ❌ Print `app_id` / `app_key` / `access_token` into a conversation, a file, or a repository
- ❌ `--force` a permanent delete without explicit confirmation

**The one step a human truly cannot delegate** is **registering the app**. `app_id` / `app_key` are issued to your developer account, not to a tool — no open-source project can apply on your behalf.

---

## Human: five steps to get connected (once)

```bash
# 1. get the code
git clone https://github.com/cli-curator/wps-kdocs-mcp.git
cd wps-kdocs-mcp

# 2. store your own app credentials (from developer.kdocs.cn)
python3 scripts/kdocs.py auth set app_id=<YOUR_APPID> app_key=<YOUR_APPKEY>

# 3. generate an authorisation URL, open it, click "Agree"
python3 scripts/kdocs.py auth url --redirect-uri=<your registered callback>
#   → copy the printed URL into a browser
#   → after agreeing, the browser lands on the callback with code=xxxxx in the address bar

# 4. exchange the code for a token (stored in ~/.kdocs/credentials.json, mode 0600)
python3 scripts/kdocs.py auth token --code=<code from the previous step>

# 5. verify
python3 scripts/kdocs.py auth status   # app_id / app_key / access_token all present
python3 scripts/kdocs.py user          # returns your account info
```

Where the `app_id` / `app_key` live: developer console → My apps → app details. The callback URI must match what you registered **exactly** — scheme, host, port and path.

Details and troubleshooting: [`docs/AUTH.en.md`](docs/AUTH.en.md).

## Human: wire the MCP server into WorkBuddy

The config lives at `~/.workbuddy/mcp.json` (`C:\Users\you\.workbuddy\mcp.json` on Windows). Copy [`examples/workbuddy-mcp.json`](examples/workbuddy-mcp.json) and replace the path with your actual clone location:

```json
{
  "mcpServers": {
    "kdocs": {
      "command": "python3",
      "args": ["/absolute/path/wps-kdocs-mcp/mcp/kdocs_mcp_server.py"]
    }
  }
}
```

Two more steps afterwards — skip either and it will not connect:

1. Go back to the MCP list and click **Trust** — new servers are not enabled automatically
2. **Start a new session** — the tool list loads at session start

## Human: install the skill

Put [`skill/SKILL.md`](skill/SKILL.md) at `~/.codebuddy/skills/kdocs-connector/SKILL.md`. It contains the **behavioural rules for the AI**: when to act, when it must stop and ask, what it must never touch.

It works without the skill, but then the AI does not know the boundaries and will try things it should not.

---

## AI: what you should do

> This section is written for the AI. Humans can skip it.

1. **Call `kdocs_auth_status` first.** If `access_token` is absent, **stop immediately**, give the human the `docs/AUTH.en.md` link and tell them steps 2–4 are needed. Do not attempt authorisation yourself, do not guess `app_id`, do not retry until timeout.
2. **If authorised, get to work.** `kdocs_list` to browse, `kdocs_search` to find, `kdocs_read_text` to read (asynchronous — poll with `kdocs_task` when it returns `pending`).
3. **Ask when unsure.** Ambiguous target folder, similar filenames, overwriting an existing file — one question is cheaper than a wrong action plus a rollback.
4. **Deletes go to the recycle bin.** Never pass `force=true` unless the human explicitly said "delete permanently".
5. **Never echo credentials.** No `app_id` / `app_key` / `access_token` in replies, logs, reports or any deliverable.
6. **Classify errors before reacting.** `401` = not authorised or token expired (ask the human); `403` = insufficient scope (human adds it in the console); `404` = wrong ID (re-list); timeout = network or oversized file (paginate).

---

## Tools

| Tool | Purpose |
|---|---|
| `kdocs_auth_status` | Authorisation state + current account |
| `kdocs_auth_url` | Generate an authorisation URL (**hand it to the human**) |
| `kdocs_list` | List a directory (root or a folder; paginated, filterable) |
| `kdocs_search` | Search filenames or document text |
| `kdocs_read_text` | Read document text (asynchronous, pair with `kdocs_task`) |
| `kdocs_task` | Fetch an async task result (text extraction, format conversion) |
| `kdocs_download` | Download to local disk |
| `kdocs_upload` | Upload a local file |
| `kdocs_create` | Create a document or folder |
| `kdocs_move` | Batch move |
| `kdocs_delete` | Delete (recycle bin by default) |
| `kdocs_run` | Escape hatch: run any CLI subcommand (rename / recycle / restore / convert / user …) |

The CLI also offers `recent` / `info` / `rename` / `recycle` / `restore` / `convert` / `task` — call them through `kdocs_run`, or directly via `python3 scripts/kdocs.py --help`.

---

## Scopes

Request only what you need: too many scopes alarms the human, too few produce 403s.

| scope | Purpose | Recommendation |
|---|---|---|
| `user_basic` | Read basic account info | required |
| `access_personal_files` | List, upload, create, move, delete | required |
| `download_personal_files` | Download and read document text | required if you read files |

---

## Security boundaries

- Credentials live only in `~/.kdocs/credentials.json`, mode `0600`, **never committed** (`.gitignore` blocks it)
- This repository contains no tokens, keys or platform credentials; `scripts/kdocs.py` reads only from the local file or environment variables
- The server only ever sees your own delegated token — the tool author has no access to your data

---

## Licence

MIT. See [LICENSE](LICENSE).
