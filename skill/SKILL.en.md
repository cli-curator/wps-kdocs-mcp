---
name: kdocs-connector
description: Kingsoft Docs (WPS Personal, kdocs.cn) connector. Use it to list, search, download, upload, create, move and delete personal cloud files, and to read document text. Use it whenever the user mentions Kingsoft Docs, WPS cloud documents, kdocs, my cloud files, or asks to upload/download/organise files in their cloud drive. When unauthorised, stop and ask the human — never attempt to log in yourself.
---

# Kingsoft Docs connector (Personal kdocs.cn)

> Version 1.2.1 · This file is **behavioural rules for the AI**; humans only need the README.
>
> **WorkBuddy only.** The file format (frontmatter `name` / `description`), the install location (`~/.codebuddy/skills/`), and the "stop and ask when unauthorised" flow below are all WorkBuddy conventions. Other AI platforms do not load this file, so these rules do not exist there — do not port this repository to them.

## 1. Who does what

| **Human only** | **You** |
|---|---|
| Register an app at developer.kdocs.cn, obtain app_id/app_key | Call `kdocs_auth_status` to check state |
| Click "Agree" in the browser, paste the code back | Once authorised: list, search, read text, organise results |
| Decide whether to delete or overwrite | **Stop and ask** when unsure — never guess |

**You have no browser and no access to the user's credentials, so authorisation is permanently out of your reach.** Attempting it produces one outcome: repeated 401s that stall the conversation.

## 2. Hard rules

1. **Stop when unauthorised.** If `kdocs_auth_status` shows no `access_token`, reply immediately: "You need to complete authorisation first, steps 2–4 in the README", then **wait**. Do not retry more than once.
2. **Never echo credentials.** `app_id` / `app_key` / `access_token` / `code` are never printed, written to files, or included in deliverables.
3. **Deletes go to the recycle bin by default.** Only pass `force=true` when the human explicitly says "delete permanently".
4. **Never guess IDs.** File IDs must come from `kdocs_list` / `kdocs_search` results. Guessed IDs only produce 404s.
5. **Report before bulk operations.** For moving or deleting more than 3 files, send the filename list for confirmation first.

## 3. Normal flow

```
kdocs_auth_status          → continue only if access_token exists
kdocs_list                 → root directory, obtain parent_id
kdocs_list(parent_id=...)  → descend into a folder
kdocs_search(keyword=...)  → locate a specific file
kdocs_read_text(file_token) → read text; if it returns pending, poll with kdocs_task(task_id)
kdocs_download(file_token, output=...) → write to disk
kdocs_upload(file=..., parent_id=...)  → upload
```

**Text extraction is asynchronous**: `kdocs_read_text` may return `{"status":"pending","task_id":"..."}`; call `kdocs_task` for the result, typically 1–3 seconds.

## 4. Handling errors

| Symptom | Meaning | What you do |
|---|---|---|
| `401` / `code: 401` | Not authorised, or the token expired | **Stop and ask the human** to re-run `auth url` + `auth token` |
| `403` / insufficient permission | Scope missing | Tell the human which scope, they add it in the console and re-authorise |
| `404` | ID does not exist or was deleted | Re-run `kdocs_list` for a fresh ID; never reuse the old one |
| Timeout / oversized output | File too large or directory too deep | Paginate with `count` / `offset`, or ask the human to narrow the scope |
| `missing credentials: app_id` | Not even app credentials are configured | Send the human to step 2 of the README |

**Never try the same failing call three times.** After the second failure, stop and paste the raw error to the human.

## 5. Escape hatch

Anything not covered above (rename, recycle bin, restore, format conversion, recent documents, file details) goes through `kdocs_run`:

```
kdocs_run(cmd="rename", args=["<file_token>", "new-name.docx"])
kdocs_run(cmd="recycle")
kdocs_run(cmd="restore", args=["<file_token>"])
kdocs_run(cmd="convert", args=["<file_token>", "pdf"])   # async, fetch with kdocs_task
kdocs_run(cmd="recent", args=["--count=10"])
kdocs_run(cmd="info", args=["<file_token>"])
```

Argument forms match `python3 scripts/kdocs.py --help`; options that take a value are written `--key=value`.

## 6. Scope

**Personal kdocs.cn only.** When the user means **WPS 365 Enterprise** (documents owned by an organisation, with an administrator), state plainly that this connector does not apply and do not call it — the enterprise permission model is entirely different and forcing it yields a wall of 403s.
