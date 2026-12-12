# wps-kdocs-mcp

**把你的金山文档 / WPS 个人版云盘，接进任何支持 MCP 的 AI 客户端。**
零第三方依赖，纯标准库，凭据只存在你自己机器上。

> 个人版 `kdocs.cn` 专用。**WPS 365 企业版**是另一套 API，不在本仓库范围。

---

## 先说清楚：谁做什么

这套东西一半靠人、一半靠 AI。**AI 做不了人的那几步，别让它硬试**——试了只会一直报 401，然后你们两个都卡住。

| | 人（一次性，约 5 分钟） | AI（每次对话，自动） |
|---|---|---|
| 1 | 去 [developer.kdocs.cn](https://developer.kdocs.cn) 注册应用，拿 `app_id` / `app_key` | 调用 `kdocs_auth_status` 确认授权状态 |
| 2 | 在浏览器里点"同意授权"，把回调里的 `code` 交给 AI 或自己执行 | 拿到授权后直接 `kdocs_list` / `kdocs_search` / `kdocs_read_text` |
| 3 | 决定删不删、传到哪个目录这类"要担责任"的事 | 把结果整理成人能看的形式，不确定就停下来问 |

**AI 绝对不要做的事**（写进 `skill/SKILL.md` 的硬规则）：

- ❌ 自己去注册应用、猜 `app_id`、伪造 token
- ❌ 代替人在浏览器里点"同意"——它没有浏览器，也拿不到人的账号
- ❌ 把 `app_id` / `app_key` / `access_token` 打印到对话、写进文件、提交到仓库
- ❌ 未经人确认就 `--force` 彻底删除

**人必须做的事**，只有一件是真正绕不开的：**注册应用**。因为 `app_id` / `app_key` 是发给你这个开发者账号的，不是发给某个工具的，任何开源项目都没法替你申请。

---

## 人：五步接上（一次性）

```bash
# 1. 拿到代码
git clone https://github.com/haogepan1-netizen/wps-kdocs-mcp.git
cd wps-kdocs-mcp

# 2. 填自己的应用凭据（去 developer.kdocs.cn 建应用后就有）
python3 scripts/kdocs.py auth set app_id=<你的APPID> app_key=<你的APPKEY>

# 3. 生成授权链接，浏览器打开，点"同意"
python3 scripts/kdocs.py auth url --redirect-uri=<后台登记的回调地址>
#   → 复制输出的 URL 到浏览器
#   → 同意后浏览器会跳转到回调地址，地址栏里带着 code=xxxxx

# 4. 用 code 换 token（token 自动存到 ~/.kdocs/credentials.json，权限 0600）
python3 scripts/kdocs.py auth token --code=<上一步的code>

# 5. 验证
python3 scripts/kdocs.py auth status   # 应显示 app_id / app_key / access_token 都已配置
python3 scripts/kdocs.py user          # 应返回你的账号信息
```

第 2 步的 `app_id` / `app_key` 在哪：开放平台控制台 → 我的应用 → 应用详情。回调地址必须与后台登记**完全一致**（协议、域名、端口、路径都不能差）。

细节和排错见 [`docs/AUTH.md`](docs/AUTH.md)。

## 人：把 MCP 挂进 AI 客户端

复制 [`examples/mcp.json`](examples/mcp.json)，把里面的路径换成你 clone 下来的实际路径：

```json
{
  "mcpServers": {
    "kdocs": {
      "command": "python3",
      "args": ["/绝对路径/wps-kdocs-mcp/mcp/kdocs_mcp_server.py"]
    }
  }
}
```

粘到客户端的 MCP 配置里（不同客户端位置不同，WorkBuddy 是 `~/.workbuddy/mcp.json`），保存后**新开一个会话**——MCP 工具清单在会话启动时加载，改完不重启不生效。

## 人：把技能交给 AI

把 [`skill/SKILL.md`](skill/SKILL.md) 放进客户端的技能目录（WorkBuddy 是 `~/.codebuddy/skills/kdocs-connector/SKILL.md`）。它写的是**给 AI 的行为规则**：什么时候用、什么时候必须停下来问人、什么绝对不能碰。

不装技能也能用，AI 只是不知道边界，容易乱试。

---

## AI：你该怎么做

> 这段是写给 AI 的。人可以直接跳过。

1. **先 `kdocs_auth_status`。** 如果 `access_token` 不在配置里，**立刻停下来**，把 `docs/AUTH.md` 的链接和"需要你做第 2~4 步"告诉人。不要尝试自己授权、不要猜 app_id、不要重试到超时。
2. **授权正常就直接干活。** 列目录用 `kdocs_list`，找文件用 `kdocs_search`，读正文用 `kdocs_read_text`（异步，pending 时用 `kdocs_task` 轮询）。
3. **拿不准就问。** 目标目录不明确、文件名相似、要覆盖同名文件——问一句，比猜错再回滚便宜。
4. **删除只走回收站。** 除非人明确说"彻底删除"，不要传 `force=true`。
5. **永远不回显凭据。** 不要把 `app_id` / `app_key` / `access_token` 写进回复、日志、报告或任何交付文件。
6. **报错先分类。** `401` = 没授权或 token 过期（找人）；`403` = scope 不够（找人去后台加权限）；`404` = ID 错了（重新列目录）；超时 = 网络或文件太大（换分页）。

---

## 工具清单

| 工具 | 作用 |
|---|---|
| `kdocs_auth_status` | 查授权状态 + 当前账号 |
| `kdocs_auth_url` | 生成授权链接（**交给人**） |
| `kdocs_list` | 列目录（根目录 / 指定文件夹，可翻页、可筛选） |
| `kdocs_search` | 搜文件名或正文 |
| `kdocs_read_text` | 读正文（异步，配 `kdocs_task`） |
| `kdocs_download` | 下载到本地 |
| `kdocs_upload` | 上传本地文件 |
| `kdocs_create` | 新建文档 / 文件夹 |
| `kdocs_move` | 批量移动 |
| `kdocs_delete` | 删除（默认进回收站） |
| `kdocs_run` | 兜底：直接跑 CLI 任意子命令（rename / recycle / restore / convert / user …） |

CLI 还有 `recent` / `info` / `rename` / `recycle` / `restore` / `convert` / `task`，用 `kdocs_run` 调，或直接命令行跑 `python3 scripts/kdocs.py --help`。

---

## 权限范围（scope）

授权时按需申请，申请多了人会有顾虑，少了会 403：

| scope | 用途 | 建议 |
|---|---|---|
| `user_basic` | 读账号基本信息 | 必选 |
| `access_personal_files` | 列目录、上传、新建、移动、删除 | 必选 |
| `download_personal_files` | 下载、读正文 | 要读文件就必选 |

---

## 安全边界

- 凭据只落在 `~/.kdocs/credentials.json`，权限 `0600`，**不进仓库**（`.gitignore` 已挡）
- 本仓库不含任何 token、密钥、平台凭据；`scripts/kdocs.py` 只从本地文件或环境变量读
- 所有请求直连 `https://developer.kdocs.cn`，不经过任何中间服务器
- 服务端只认你自己的委托 token，工具方拿不到你的数据

## 许可

MIT，仅覆盖本仓库的代码与文档。金山文档 / WPS 的 API、商标归金山办公所有，使用需遵守其开放平台条款。
