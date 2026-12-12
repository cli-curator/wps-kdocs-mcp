# 授权：人做的那部分

AI 卡在这里是正常的——它没有浏览器，也拿不到你的账号。这一页就是它卡住时会让你做的事。

> **本文按 WorkBuddy 桌面客户端编写。** 手机端（安卓 / iOS）跑不了 stdio MCP，授权这一步照样能做（浏览器里点同意就行），但装了也没地方挂。

## 为什么必须你自己申请应用

`app_id` / `app_key` 是金山文档开放平台发给**开发者账号**的，不是发给某个工具的。任何开源项目都无法替你申请，就像任何 App 都不能替你注册微信。

好消息是：申请免费，一次搞定，之后一直用。

---

## 第 1 步 · 注册应用

1. 打开 <https://developer.kdocs.cn>，用你的金山文档 / WPS 账号登录
2. 进「控制台」→「我的应用」→「创建应用」
3. 应用类型选**个人**（企业内部应用不适用本仓库）
4. 填应用名、描述，随便写，只有你自己看
5. 创建完，记下两个值：
   - **App ID**
   - **App Key**（有的后台叫 Secret）

> 这两个值不要发到公开群里，不要贴进 issue。它们等于你应用的身份证。

## 第 2 步 · 配回调地址

在应用详情里找「回调地址 / Redirect URI」，填一个**你自己能控制的地址**，例如：

```
http://localhost:8080/callback
```

要点：

- 必须与后面 `auth url --redirect-uri=` 传的**完全一致**（协议、端口、路径一个字符都不能差）
- 不要求这个地址真的能起服务——你只需要浏览器跳转后，从地址栏里把 `code=` 后面那串复制出来
- 填 `https://` 的话，某些后台要求域名备案，用 `http://localhost` 最省事

## 第 3 步 · 申请权限（scope）

在应用的权限 / scope 设置里，勾上：

| scope | 用途 |
|---|---|
| `user_basic` | 读账号基本信息 |
| `access_personal_files` | 列目录、上传、新建、移动、删除 |
| `download_personal_files` | 下载、读正文 |

少勾了会 403，多勾了自己心里不舒服。就这三个够用。

## 第 4 步 · 写入本地凭据

```bash
python3 scripts/kdocs.py auth set app_id=<你的APPID> app_key=<你的APPKEY>
```

写入位置：`~/.kdocs/credentials.json`，权限 `0600`（只有你自己能读）。

也可以用环境变量，适合 CI / 容器：

```bash
export KDOC_APP_ID=xxx
export KDOC_APP_KEY=xxx
export KDOC_ACCESS_TOKEN=xxx
```

## 第 5 步 · 浏览器授权

```bash
python3 scripts/kdocs.py auth url --redirect-uri=http://localhost:8080/callback
```

把输出的 URL 复制到浏览器打开 → 用你的 WPS 账号登录 → 点「同意」。

浏览器会跳到 `http://localhost:8080/callback?code=ABCDEFG&state=kdocs`。
页面打不开是正常的（你没起服务），**看地址栏**，复制 `code=` 后面到 `&` 之前的那一段。

```bash
python3 scripts/kdocs.py auth token --code=<刚才复制的code>
```

成功会返回 `token 已保存`，`access_token` 和 `refresh_token` 一起落到本地。

## 第 6 步 · 验证

```bash
python3 scripts/kdocs.py auth status
# {"code":0,"configured_keys":["access_token","app_id","app_key","refresh_token"]}

python3 scripts/kdocs.py user
# 返回你的昵称 / 账号信息就说明通了
```

---

## 常见问题

**`401` 一直不退**
token 过期了。重跑第 5 步即可，`app_id` / `app_key` 不用重配。默认有效期通常一年。

**`403` 权限不足**
scope 没勾全，回第 3 步补上，然后**重新走一次第 5 步**——旧 token 不会自动获得新权限。

**回调地址报错 `redirect_uri mismatch`**
后台登记的和命令里传的不一致。注意 `http` vs `https`、`localhost` vs `127.0.0.1`、末尾有没有 `/`，这些在后台看来都是不同的地址。

**`code` 用一次就失效**
正常。code 是一次性的，换完 token 就作废。如果换 token 失败，重新生成 URL 走一遍。

**换电脑了怎么办**
`~/.kdocs/credentials.json` 复制过去即可（记得 `chmod 600`）。或者在新机器上重走第 5 步。

**能不能不申请应用、直接用别人的**
不能。别人给的 `app_key` 等于把别人的应用身份借给你，token 也是别人的账号——既不合规，也随时会被吊销。

---

## AI 卡在这里时，它会说什么

> 需要你先完成授权：在 developer.kdocs.cn 建应用拿到 app_id/app_key，然后跑
> `python3 scripts/kdocs.py auth set app_id=... app_key=...`、
> `auth url --redirect-uri=...`、`auth token --code=...`。
> 详细步骤见 docs/AUTH.md。

看到这段，照做就行，不用怀疑它是不是在偷懒——这一步它真做不了。
