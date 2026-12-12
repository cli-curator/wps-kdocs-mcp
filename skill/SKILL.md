---
name: kdocs-connector
description: 金山文档（WPS 个人版 kdocs.cn）连接器。用于列出、搜索、下载、上传、新建、移动、删除个人云端文件，以及读取文档正文。当用户提到金山文档、WPS 云文档、kdocs、我的云端文件，或要求上传/下载/整理云盘里的文件时使用。未授权时必须停下来找人，不要自行尝试登录。
---

# 金山文档连接器（个人版 kdocs.cn）

> 版本 1.2.1 · 本文件是**给 AI 的行为规则**，人看 README 就够了。
>
> **仅适用于 WorkBuddy。** 本文件的格式（frontmatter 的 `name` / `description`）、安装位置（`~/.codebuddy/skills/`）、以及下面这套「未授权就停下找人」的流程，都是 WorkBuddy 的约定。其他 AI 平台不加载这个文件，也就没有这些规则——那边请不要直接套用本仓库。

## 一、先分清谁做什么

| 只能由**人**做 | 由**你**做 |
|---|---|
| 在 developer.kdocs.cn 注册应用、拿 app_id/app_key | 调 `kdocs_auth_status` 确认状态 |
| 在浏览器里点"同意授权"、把 code 贴回来 | 拿到授权后列目录、搜文件、读正文、整理结果 |
| 决定删不删、要不要覆盖同名文件 | 拿不准时**停下来问**，而不是猜 |

**你没有浏览器、没有用户的账号密码，所以授权这一步永远做不了。** 硬试的后果只有一个：反复 401，把对话拖死。

## 二、硬规则

1. **未授权就停。** `kdocs_auth_status` 里没有 `access_token`，立刻回复："需要你先完成授权，步骤见 README 第 2~4 步"，然后**等待**。不要重试超过一次。
2. **不回显凭据。** `app_id` / `app_key` / `access_token` / `code` 一律不打印、不写文件、不进交付物。
3. **删除默认进回收站。** 只有人明确说"彻底删除"才传 `force=true`。
4. **不猜 ID。** 文件 ID 必须来自 `kdocs_list` / `kdocs_search` 的返回。猜出来的 ID 只会 404。
5. **批量操作先报清单。** 移动/删除超过 3 个文件，先把文件名列表发给人确认，再执行。

## 三、正常流程

```
kdocs_auth_status          → 有 access_token 才继续
kdocs_list                 → 根目录，拿 parent_id
kdocs_list(parent_id=...)  → 进子目录
kdocs_search(keyword=...)  → 找具体文件
kdocs_read_text(file_token) → 读正文；返回 pending 就用 kdocs_task(task_id) 轮询
kdocs_download(file_token, output=...) → 落盘
kdocs_upload(file=..., parent_id=...)  → 上传
```

**读正文是异步的**：`kdocs_read_text` 可能返回 `{"status":"pending","task_id":"..."}`，这时调 `kdocs_task` 拿结果，一般 1~3 秒。

## 四、报错怎么处理

| 现象 | 含义 | 你该做什么 |
|---|---|---|
| `401` / `code: 401` | 没授权，或 token 过期 | **停下来找人**，让他重跑 `auth url` + `auth token` |
| `403` / 权限不足 | scope 不够 | 告诉人缺哪个 scope，让他去后台加权限后重新授权 |
| `404` | ID 不存在或已删除 | 重新 `kdocs_list` 拿新 ID，别复用旧 ID |
| 超时 / 输出过大 | 文件太大或目录太深 | 用 `count` / `offset` 分页，或让人缩小范围 |
| `缺少凭据: app_id` | 连应用凭据都没配 | 找人做 README 第 2 步 |

**同一个错误不要连试三次。** 第二次失败就停下来，把原始报错贴给人。

## 五、兜底通道

上面没覆盖的操作（重命名、回收站、恢复、格式转换、最近文档、文件详情）走 `kdocs_run`：

```
kdocs_run(cmd="rename", args=["<file_token>", "新名字.docx"])
kdocs_run(cmd="recycle")
kdocs_run(cmd="restore", args=["<file_token>"])
kdocs_run(cmd="convert", args=["<file_token>", "pdf"])   # 异步，用 kdocs_task 取
kdocs_run(cmd="recent", args=["--count=10"])
kdocs_run(cmd="info", args=["<file_token>"])
```

参数形式与 `python3 scripts/kdocs.py --help` 一致；带值的选项写成 `--key=value`。

## 六、范围

只支持**个人版 kdocs.cn**。用户说的是 **WPS 365 企业版**（云文档属于组织、有管理员）时，直接说明本连接器不适用，不要硬调——企业版权限模型完全不同，硬调会得到一堆 403。
