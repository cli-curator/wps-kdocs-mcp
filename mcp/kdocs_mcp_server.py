#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kdocs MCP server — 把金山文档（个人版 kdocs.cn）接进任意支持 MCP 的 AI 客户端。

设计原则：
  1. 零第三方依赖（只用 Python 标准库），Python 3.9+ 可跑
  2. 不碰凭据：本文件不读、不打印、不缓存任何 token；
     所有授权都交给 scripts/kdocs.py，凭据存 ~/.kdocs/credentials.json（0600）
  3. 只做一件事：把 MCP 工具调用翻译成 `python3 kdocs.py <子命令>` 并返回 JSON

协议：MCP stdio（newline-delimited JSON-RPC 2.0）
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.environ.get("KDOCS_CLI_PY", os.path.join(HERE, "..", "scripts", "kdocs.py"))
PY = os.environ.get("KDOCS_PYTHON", sys.executable)
MAX_OUT = 100_000  # 单条结果字符上限，超出截断，防止把上下文打爆

SERVER_INFO = {"name": "kdocs-connector", "version": "1.2.1"}
PROTOCOL = "2024-11-05"


# ------------------------------------------------------------------ CLI 封装
def run_cli(argv):
    """执行 kdocs.py，返回 (stdout+stderr, 返回码)。"""
    cmd = [PY, CLI] + [str(a) for a in argv]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return json.dumps({"code": -1, "message": "命令超时（180s）"}, ensure_ascii=False), 124
    out = (r.stdout or "").strip()
    err = (r.stderr or "").strip()
    if r.returncode != 0 and not out:
        out = err or json.dumps({"code": r.returncode, "message": "命令失败，无输出"}, ensure_ascii=False)
    elif err and r.returncode == 0:
        out = out  # 成功时忽略 stderr 噪音
    return out, r.returncode


def fmt(out):
    """能解析成 JSON 就美化，否则原样返回。"""
    try:
        d = json.loads(out)
        s = json.dumps(d, ensure_ascii=False, indent=1)
    except Exception:
        s = out
    if len(s) > MAX_OUT:
        s = s[:MAX_OUT] + f"\n\n[已截断：原始输出 {len(s)} 字符，请用 count/offset 分页]"
    return s


def is_error(text):
    """CLI 返回的 JSON 里 code 非 0 视为业务错误，标记 isError 让客户端显性提示。"""
    try:
        d = json.loads(text.split("\n\n")[0])
    except Exception:
        return False
    c = d.get("code")
    return isinstance(c, int) and c != 0


def schema(props, required=None):
    return {"type": "object", "properties": props, "required": required or []}


S = {"type": "string"}
I = {"type": "integer"}
B = {"type": "boolean"}


# ------------------------------------------------------------------ 工具定义
TOOLS = [
    {
        "name": "kdocs_auth_status",
        "description": "查授权状态。返回已配置的凭据项（不返回凭据值）。未授权时请让**人**去完成授权，不要自行尝试登录。",
        "inputSchema": schema({}),
    },
    {
        "name": "kdocs_auth_url",
        "description": "生成授权链接。**这一步必须交给人**：把返回的 URL 原样发给用户，让他在浏览器里点同意，再把回调里的 code 贴回来。AI 无法代替人完成。",
        "inputSchema": schema({
            "scope": {**S, "description": "权限范围，逗号分隔。默认 user_basic,access_personal_files,download_personal_files"},
            "redirect_uri": {**S, "description": "回调地址，必须与开放平台后台登记的一致"},
        }),
    },
    {
        "name": "kdocs_list",
        "description": "列出云文档。不带 parent_id 列根目录；带 parent_id 列该文件夹。",
        "inputSchema": schema({
            "parent_id": {**S, "description": "文件夹 ID；省略=根目录"},
            "count": {**I, "description": "条数，默认 50"},
            "offset": {**I, "description": "偏移，用于翻页"},
            "filter": {"type": "string", "enum": ["folder", "file"], "description": "只要文件夹或只要文件"},
            "flat": {**B, "description": "扁平列出（忽略目录层级）"},
        }),
    },
    {
        "name": "kdocs_search",
        "description": "搜索云文档。默认按文件名；content=true 时按正文内容搜。",
        "inputSchema": schema({
            "keyword": {**S, "description": "关键词"},
            "content": {**B, "description": "true=搜正文，默认搜文件名"},
            "count": {**I, "description": "条数"},
        }, ["keyword"]),
    },
    {
        "name": "kdocs_read_text",
        "description": "读取文档正文（纯文本）。异步接口：首次返回 task_id 且 status=pending 时，用 kdocs_task 查结果。",
        "inputSchema": schema({
            "file_token": {**S, "description": "文件 ID"},
        }, ["file_token"]),
    },
    {
        "name": "kdocs_task",
        "description": "查询异步任务结果（读取正文 / 格式转换都走这个）。",
        "inputSchema": schema({
            "task_id": {**S, "description": "任务 ID"},
        }, ["task_id"]),
    },
    {
        "name": "kdocs_download",
        "description": "下载云文件到本地，返回保存路径。",
        "inputSchema": schema({
            "file_token": {**S, "description": "文件 ID"},
            "output": {**S, "description": "本地保存路径（目录或文件名）；省略则存当前目录"},
        }, ["file_token"]),
    },
    {
        "name": "kdocs_upload",
        "description": "上传本地文件到云文档。",
        "inputSchema": schema({
            "file": {**S, "description": "本地文件绝对路径"},
            "parent_id": {**S, "description": "目标文件夹 ID；省略=根目录"},
            "parent_path": {**S, "description": "目标路径（如 /工作/报告），与 parent_id 二选一"},
        }, ["file"]),
    },
    {
        "name": "kdocs_create",
        "description": "新建空白文档或文件夹。",
        "inputSchema": schema({
            "kind": {"type": "string", "enum": ["file", "folder"], "description": "file=文档，folder=文件夹"},
            "name": {**S, "description": "名称（文档要带后缀，如 周报.docx）"},
            "parent_id": {**S, "description": "父目录 ID；省略=根目录"},
        }, ["kind", "name"]),
    },
    {
        "name": "kdocs_move",
        "description": "把一批文件移动到指定文件夹。",
        "inputSchema": schema({
            "file_tokens": {"type": "array", "items": S, "description": "文件 ID 列表"},
            "parent_id": {**S, "description": "目标文件夹 ID"},
        }, ["file_tokens", "parent_id"]),
    },
    {
        "name": "kdocs_delete",
        "description": "删除文件（默认进回收站，可恢复）。force=true 为彻底删除，**执行前必须向人确认**。",
        "inputSchema": schema({
            "file_token": {**S, "description": "文件 ID"},
            "force": {**B, "description": "true=彻底删除，不可恢复"},
        }, ["file_token"]),
    },
    {
        "name": "kdocs_run",
        "description": ("兜底通道：直接执行 kdocs.py 的任意子命令，用于上面没覆盖的操作。"
                        "可用 cmd：user / recent / info / rename / recycle / restore / convert / auth。"
                        "args 按 CLI 顺序传，例如 {\"cmd\":\"convert\",\"args\":[\"<file_token>\",\"pdf\"]}。"),
        "inputSchema": schema({
            "cmd": {**S, "description": "子命令名"},
            "args": {"type": "array", "items": S, "description": "命令行参数数组（不含 -- 前缀的选项请写成 --key=value 形式）"},
        }, ["cmd"]),
    },
]


# ------------------------------------------------------------------ 工具执行
def call_tool(name, a):
    if name == "kdocs_auth_status":
        out, _ = run_cli(["auth", "status"])
        try:
            keys = json.loads(out).get("configured_keys") or []
        except Exception:
            keys = []
        if "access_token" not in keys:
            return (fmt(out) + "\n\n未授权：缺少 access_token。"
                    "请让人按 docs/AUTH.md 完成授权（auth url → 浏览器同意 → auth token --code=...），"
                    "不要自行重试或猜测凭据。")
        u, _ = run_cli(["user"])
        return fmt(out) + "\n\n当前用户:\n" + fmt(u)

    if name == "kdocs_auth_url":
        argv = ["auth", "url"]
        if a.get("scope"):
            argv += ["--scope", a["scope"]]
        if a.get("redirect_uri"):
            argv += ["--redirect-uri", a["redirect_uri"]]
        out, _ = run_cli(argv)
        return ("请把下面这个链接发给**人**，由他在浏览器打开并同意授权；"
                "拿到回调里的 code 后，让他在终端执行：\n"
                "  python3 scripts/kdocs.py auth token --code=<code>\n\n" + out)

    if name == "kdocs_list":
        argv = ["list"]
        if a.get("parent_id"):
            argv += ["--parent-id", a["parent_id"]]
        if a.get("count"):
            argv += ["--count", str(a["count"])]
        if a.get("offset"):
            argv += ["--offset", str(a["offset"])]
        if a.get("filter"):
            argv += ["--filter", a["filter"]]
        if a.get("flat"):
            argv += ["--flat"]
        return fmt(run_cli(argv)[0])

    if name == "kdocs_search":
        argv = ["search", a["keyword"]]
        if a.get("content"):
            argv += ["--content"]
        if a.get("count"):
            argv += ["--count", str(a["count"])]
        return fmt(run_cli(argv)[0])

    if name == "kdocs_read_text":
        return fmt(run_cli(["content", a["file_token"]])[0])

    if name == "kdocs_task":
        return fmt(run_cli(["task", a["task_id"]])[0])

    if name == "kdocs_download":
        argv = ["download", a["file_token"]]
        if a.get("output"):
            argv += ["--output", a["output"]]
        return fmt(run_cli(argv)[0])

    if name == "kdocs_upload":
        argv = ["upload", a["file"]]
        if a.get("parent_id"):
            argv += ["--parent-id", a["parent_id"]]
        if a.get("parent_path"):
            argv += ["--parent-path", a["parent_path"]]
        return fmt(run_cli(argv)[0])

    if name == "kdocs_create":
        argv = ["create", a["kind"], a["name"]]
        if a.get("parent_id"):
            argv += ["--parent-id", a["parent_id"]]
        return fmt(run_cli(argv)[0])

    if name == "kdocs_move":
        return fmt(run_cli(["move"] + list(a["file_tokens"]) + ["--parent-id", a["parent_id"]])[0])

    if name == "kdocs_delete":
        argv = ["delete", a["file_token"]]
        if a.get("force"):
            argv += ["--force"]
        return fmt(run_cli(argv)[0])

    if name == "kdocs_run":
        return fmt(run_cli([a["cmd"]] + list(a.get("args") or []))[0])

    raise ValueError("未知工具: " + name)


# ------------------------------------------------------------------ JSON-RPC
def reply(mid, result=None, error=None):
    msg = {"jsonrpc": "2.0", "id": mid}
    if error is not None:
        msg["error"] = {"code": -32000, "message": str(error)}
    else:
        msg["result"] = result
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle(req):
    mid = req.get("id")
    method = req.get("method")

    if method == "initialize":
        reply(mid, {
            "protocolVersion": PROTOCOL,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        })
    elif method == "notifications/initialized":
        return
    elif method == "tools/list":
        reply(mid, {"tools": TOOLS})
    elif method == "tools/call":
        params = req.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            text = call_tool(name, args)
            reply(mid, {"content": [{"type": "text", "text": text}], "isError": is_error(text)})
        except Exception as e:
            reply(mid, {"content": [{"type": "text", "text": f"调用失败：{e}"}], "isError": True})
    elif method == "ping":
        reply(mid, {})
    else:
        reply(mid, error="不支持的方法: " + str(method))


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        try:
            handle(req)
        except Exception as e:
            if req.get("id") is not None:
                reply(req["id"], error=e)


if __name__ == "__main__":
    main()
