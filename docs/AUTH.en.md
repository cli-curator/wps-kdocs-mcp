# Authorisation: the part humans do

The AI getting stuck here is normal — it has no browser and no access to your account. This page is what it will ask you to do when it stalls.

> **Written for the WorkBuddy desktop client.** Phones (Android / iOS) cannot host a stdio MCP server. You can still complete the authorisation (agree in a browser), but there is nowhere to mount the server.

## Why you must register the app yourself

`app_id` / `app_key` are issued by the Kingsoft Docs open platform to a **developer account**, not to a tool. No open-source project can apply on your behalf, in the same way no app can register a WeChat account for you.

The good news: registration is free, done once, and then it keeps working.

---

## Step 1 · Register an app

1. Open <https://developer.kdocs.cn> and sign in with your Kingsoft Docs / WPS account
2. Go to Console → My apps → Create app
3. Choose the **personal** app type (enterprise internal apps are out of scope here)
4. Fill in a name and description — anything, only you will see it
5. Note the two values once created:
   - **App ID**
   - **App Key** (called Secret in some consoles)

> Do not post these in public channels or issues. They are your app's identity card.

## Step 2 · Configure a redirect URI

In the app details, find "Redirect URI" and enter an address **you control**, for example:

```
http://localhost:8080/callback
```

Key points:

- It must match the value passed to `auth url --redirect-uri=` **exactly** — scheme, port and path, character for character
- The address does not need to serve anything. You only need to read the `code=` value out of the browser's address bar after the redirect
- If you enter `https://`, some consoles require a filed domain. `http://localhost` is the least painful option

## Step 3 · Request scopes

In the app's permission / scope settings, enable:

| scope | Purpose |
|---|---|
| `user_basic` | Read basic account info |
| `access_personal_files` | List, upload, create, move, delete |
| `download_personal_files` | Download and read document text |

Fewer produces 403s; more makes people uncomfortable. These three are enough.

## Step 4 · Store local credentials

```bash
python3 scripts/kdocs.py auth set app_id=<YOUR_APPID> app_key=<YOUR_APPKEY>
```

Written to `~/.kdocs/credentials.json`, mode `0600` (readable only by you).

Environment variables also work, which suits CI / containers:

```bash
export KDOC_APP_ID=xxx
export KDOC_APP_KEY=xxx
export KDOC_ACCESS_TOKEN=xxx
```

## Step 5 · Authorise in the browser

```bash
python3 scripts/kdocs.py auth url --redirect-uri=http://localhost:8080/callback
```

Open the printed URL in a browser → sign in with your WPS account → click "Agree".

The browser then lands on `http://localhost:8080/callback?code=ABCDEFG&state=kdocs`.
The page failing to load is expected (nothing is listening) — **look at the address bar** and copy everything between `code=` and `&`.

```bash
python3 scripts/kdocs.py auth token --code=<the code you copied>
```

On success it reports the token was saved; `access_token` and `refresh_token` are both written locally.

## Step 6 · Verify

```bash
python3 scripts/kdocs.py auth status
# {"code":0,"configured_keys":["access_token","app_id","app_key","refresh_token"]}

python3 scripts/kdocs.py user
# returns your nickname / account info — that means it works
```

---

## Troubleshooting

**`401` that never clears**
The token expired. Re-run step 5; `app_id` / `app_key` do not need re-entering. Tokens typically last a year.

**`403` insufficient permission**
A scope is missing. Add it in step 3, then **redo step 5** — an existing token does not gain new scopes.

**`redirect_uri mismatch`**
What you registered and what you passed differ. Watch for `http` vs `https`, `localhost` vs `127.0.0.1`, and a trailing `/` — the console treats all of these as different addresses.

**The `code` stops working after one use**
Expected. Codes are single-use; once exchanged they are dead. If the exchange failed, generate a new URL and go again.

**Moving to another machine**
Copy `~/.kdocs/credentials.json` across (`chmod 600` it), or redo step 5 on the new machine.

**Can I skip registration and use someone else's app?**
No. Someone else's `app_key` means borrowing their app identity, and the token would be their account — non-compliant, and revocable at any moment.

---

## What the AI says when it stalls here

> I need you to complete authorisation first: create an app at developer.kdocs.cn to get app_id/app_key, then run
> `python3 scripts/kdocs.py auth set app_id=... app_key=...`,
> `auth url --redirect-uri=...`, `auth token --code=...`.
> Full steps in docs/AUTH.en.md.

If you see that, just do it — it is not being lazy. This step is genuinely impossible for it.
