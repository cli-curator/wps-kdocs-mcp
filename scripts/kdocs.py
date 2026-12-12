#!/usr/bin/env python3
"""金山文档（个人版 kdocs.cn）开放平台轻量 CLI。

只依赖 Python 标准库，封装 OAuth 与四类文件操作：
  列出/搜索、上传/下载、创建/删除/重命名/移动、读取文档内容。

配置文件：~/.kdocs/credentials.json（权限 0600）
  {"app_id": "...", "app_key": "...", "access_token": "...", "refresh_token": "..."}
环境变量优先：KDOC_APP_ID / KDOC_APP_KEY / KDOC_ACCESS_TOKEN

请求主机固定 developer.kdocs.cn，基础路径 /api/v1/openapi。
"""
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
import urllib.error

HOST = "https://developer.kdocs.cn"
BASE = HOST + "/api/v1/openapi"
CONF = os.path.expanduser("~/.kdocs/credentials.json")


# ---------- 凭据管理 ----------
def load_conf():
    conf = {}
    if os.path.exists(CONF):
        try:
            with open(CONF, encoding="utf-8") as f:
                conf = json.load(f)
        except Exception as e:
            die(f"凭据文件读取失败: {e}")
    for env, key in (("KDOC_APP_ID", "app_id"),
                     ("KDOC_APP_KEY", "app_key"),
                     ("KDOC_ACCESS_TOKEN", "access_token")):
        if os.environ.get(env):
            conf[key] = os.environ[env]
    return conf


def save_conf(conf):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF, "w", encoding="utf-8") as f:
        json.dump(conf, f, ensure_ascii=False, indent=2)
    os.chmod(CONF, 0o600)


def need(conf, *keys):
    missing = [k for k in keys if not conf.get(k)]
    if missing:
        die("缺少凭据: " + ", ".join(missing) + "。请先运行 auth 子命令或设置环境变量。")


def die(msg):
    print(json.dumps({"code": -1, "message": msg}, ensure_ascii=False), file=sys.stderr)
    sys.exit(1)


# ---------- HTTP ----------
def request(method, path, conf, params=None, data=None, files=None, raw=False):
    params = dict(params or {})
    token = conf.get("access_token")
    if token:
        params["access_token"] = token
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)

    body = None
    headers = {"Accept": "application/json"}
    if files:
        # multipart/form-data
        boundary = "----kdocs" + os.urandom(8).hex()
        parts = []
        for k, v in (data or {}).items():
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n")
        for field, (filename, content) in files.items():
            parts.append(
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{filename}\"\r\n"
                f"Content-Type: application/octet-stream\r\n\r\n")
            parts.append(content)
            parts.append("\r\n")
        parts.append(f"--{boundary}--\r\n")
        body = "".join(parts).encode("utf-8")
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    elif data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            out = resp.read()
    except urllib.error.HTTPError as e:
        out = e.read()
    except urllib.error.URLError as e:
        die(f"网络请求失败: {e}")

    if raw:
        return out
    try:
        return json.loads(out.decode("utf-8"))
    except Exception:
        return {"code": -1, "raw": out.decode("utf-8", "replace")[:500]}


def show(res):
    print(json.dumps(res, ensure_ascii=False, indent=2))


# ---------- 子命令 ----------
def cmd_auth(args):
    conf = load_conf()
    if args.action == "url":
        need(conf, "app_id")
        scope = args.scope or "user_basic,access_personal_files,download_personal_files"
        q = urllib.parse.urlencode({
            "app_id": conf["app_id"], "scope": scope,
            "redirect_uri": args.redirect_uri, "state": args.state or "kdocs"})
        print(HOST + "/h5/auth?" + q)
        return
    if args.action == "token":
        need(conf, "app_id", "app_key")
        if not args.code:
            die("用 code 换 token 需要提供 --code")
        # 注意：token 接口不在 /openapi 下
        url = (HOST + "/api/v1/oauth2/access_token?" +
               urllib.parse.urlencode({"code": args.code,
                                       "app_id": conf["app_id"],
                                       "app_key": conf["app_key"]}))
        req = urllib.request.Request(url, headers={"Content-Type": "application/json"}, method="GET")
        with urllib.request.urlopen(req, timeout=60) as resp:
            res = json.loads(resp.read().decode("utf-8"))
        if res.get("code") == 0 and isinstance(res.get("data"), dict):
            conf["access_token"] = res["data"].get("access_token")
            conf["refresh_token"] = res["data"].get("refresh_token")
            save_conf(conf)
            show({"code": 0, "message": "token 已保存到 " + CONF, "expires_in": res["data"].get("expires_in")})
        else:
            show(res)
        return
    if args.action == "set":
        data = {}
        for kv in args.kv:
            if "=" not in kv:
                die(f"格式应为 key=value: {kv}")
            k, v = kv.split("=", 1)
            data[k] = v
        conf.update(data)
        save_conf(conf)
        show({"code": 0, "message": "已保存 " + ", ".join(data.keys())})
        return
    if args.action == "status":
        show({"code": 0, "configured_keys": sorted(k for k in ("app_id", "app_key", "access_token", "refresh_token") if conf.get(k)),
              "config_path": CONF})
        return


def cmd_user(args):
    show(request("GET", "/user/basic", load_conf()))


def cmd_list(args):
    p = {}
    for k in ("parent_id", "count", "offset", "order", "order_by", "filter"):
        v = getattr(args, k, None)
        if v is not None:
            p[k] = v
    path = "/personal/files/flat" if args.flat else "/personal/files"
    show(request("GET", path, load_conf(), p))


def cmd_recent(args):
    show(request("GET", "/personal/files/recent", load_conf(), {"count": args.count}))


def cmd_search(args):
    p = {"file_name": args.keyword}
    if args.parent_id:
        p["parent_id"] = args.parent_id
    if args.count:
        p["count"] = args.count
    if args.offset is not None:
        p["offset"] = args.offset
    path = "/personal/files/search/content" if args.content else "/personal/files/search/name"
    if args.content:
        p["key_word"] = args.keyword
        p.pop("file_name", None)
    show(request("GET", path, load_conf(), p))


def cmd_info(args):
    show(request("GET", f"/personal/files/{urllib.parse.quote(args.file_token)}/simple", load_conf()))


def cmd_download(args):
    conf = load_conf()
    res = request("GET", f"/personal/files/{urllib.parse.quote(args.file_token)}/download", conf)
    if res.get("code") != 0 or not isinstance(res.get("data"), dict) or not res["data"].get("url"):
        show(res)
        sys.exit(1)
    url = res["data"]["url"]
    out = args.output or res["data"].get("fname") or "download.bin"
    req = urllib.request.Request(url, headers={"User-Agent": "kdocs-connector"})
    with urllib.request.urlopen(req, timeout=120) as r, open(out, "wb") as f:
        f.write(r.read())
    show({"code": 0, "message": "已下载", "output": out, "size": res["data"].get("fsize")})


def cmd_upload(args):
    conf = load_conf()
    path = os.path.abspath(args.file)
    if not os.path.isfile(path):
        die(f"文件不存在: {path}")
    with open(path, "rb") as f:
        content = f.read()
    data = {}
    if args.parent_id:
        data["parent_id"] = args.parent_id
    if args.parent_path:
        data["parent_path"] = args.parent_path
    res = request("POST", "/personal/files/upload", conf,
                  data=data,
                  files={"file": (os.path.basename(path), content)})
    show(res)


def cmd_create(args):
    conf = load_conf()
    if args.kind == "folder":
        data = {"name": args.name}
        if args.parent_id:
            data["parent_id"] = args.parent_id
        show(request("POST", "/personal/files/folder", conf, data=data))
    else:
        data = {"filename": args.name}
        if args.parent_id:
            data["parent_id"] = args.parent_id
        if args.parent_path:
            data["parent_path"] = args.parent_path
        show(request("POST", "/personal/files", conf, data=data))


def cmd_rename(args):
    show(request("PUT", f"/personal/files/{urllib.parse.quote(args.file_token)}/name",
                 load_conf(), data={"new_name": args.new_name}))


def cmd_move(args):
    # 批量移动接口为异步任务
    data = {"file_tokens": args.file_tokens, "parent_id": args.parent_id}
    show(request("POST", "/personal/tasks/files/move", load_conf(), data=data))


def cmd_delete(args):
    # 单个：移入回收站；--force 批量删除
    if args.force:
        show(request("POST", "/personal/tasks/files/delete", load_conf(),
                     data={"file_tokens": args.file_tokens}))
    else:
        show(request("DELETE", f"/personal/files/{urllib.parse.quote(args.file_token)}", load_conf()))


def cmd_recycle(args):
    p = {}
    if args.count:
        p["count"] = args.count
    if args.offset is not None:
        p["offset"] = args.offset
    show(request("GET", "/personal/recycles", load_conf(), p))


def cmd_restore(args):
    show(request("POST", "/personal/recycles/recover", load_conf(),
                 data={"file_tokens": args.file_tokens}))


def cmd_content(args):
    # 文档正文提取（异步任务）：提交后查询任务
    conf = load_conf()
    res = request("POST", "/office/extract/plaintext", conf,
                  data={"file_token": args.file_token})
    show(res)


def cmd_task(args):
    show(request("GET", f"/office/tasks/{urllib.parse.quote(args.task_id)}", load_conf()))


def cmd_convert(args):
    conf = load_conf()
    data = {"file_token": args.file_token}
    show(request("POST", f"/office/convert/files/to/{args.to}", conf, data=data))


def build_parser():
    ap = argparse.ArgumentParser(description="金山文档个人版 CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("auth", help="认证/凭据管理")
    a.add_argument("action", choices=["url", "token", "set", "status"])
    a.add_argument("--code", help="授权回调得到的 code（用于 token）")
    a.add_argument("--scope", help="授权 scope，逗号分隔")
    a.add_argument("--redirect-uri", help="回调地址（需与开发者后台一致）")
    a.add_argument("--state", default="kdocs")
    a.add_argument("kv", nargs="*", help="set 用：key=value，如 access_token=xxx")
    a.set_defaults(func=cmd_auth)

    p = sub.add_parser("user", help="当前用户信息")
    p.set_defaults(func=cmd_user)

    p = sub.add_parser("list", help="列出文档")
    p.add_argument("--parent-id")
    p.add_argument("--count", type=int)
    p.add_argument("--offset", type=int)
    p.add_argument("--order", choices=["asc", "desc"])
    p.add_argument("--order-by", choices=["mtime", "fname", "fsize"])
    p.add_argument("--filter", choices=["folder", "file"])
    p.add_argument("--flat", action="store_true", help="扁平列表（忽略目录）")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("recent", help="最近文档")
    p.add_argument("--count", type=int)
    p.set_defaults(func=cmd_recent)

    p = sub.add_parser("search", help="搜索文档")
    p.add_argument("keyword")
    p.add_argument("--parent-id")
    p.add_argument("--count", type=int)
    p.add_argument("--offset", type=int)
    p.add_argument("--content", action="store_true", help="按内容搜索（默认按文件名）")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("info", help="文档简易信息")
    p.add_argument("file_token")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("download", help="下载文档")
    p.add_argument("file_token")
    p.add_argument("--output", "-o")
    p.set_defaults(func=cmd_download)

    p = sub.add_parser("upload", help="上传本地文档")
    p.add_argument("file")
    p.add_argument("--parent-id")
    p.add_argument("--parent-path")
    p.set_defaults(func=cmd_upload)

    p = sub.add_parser("create", help="创建空白文档/文件夹")
    p.add_argument("kind", choices=["file", "folder"])
    p.add_argument("name")
    p.add_argument("--parent-id")
    p.add_argument("--parent-path")
    p.set_defaults(func=cmd_create)

    p = sub.add_parser("rename", help="重命名")
    p.add_argument("file_token")
    p.add_argument("new_name")
    p.set_defaults(func=cmd_rename)

    p = sub.add_parser("move", help="批量移动到目录")
    p.add_argument("file_tokens", nargs="+")
    p.add_argument("--parent-id", required=True)
    p.set_defaults(func=cmd_move)

    p = sub.add_parser("delete", help="删除（默认移入回收站）")
    p.add_argument("file_token", nargs="?")
    p.add_argument("--file-tokens", nargs="+", help="批量")
    p.add_argument("--force", action="store_true", help="批量彻底删除")
    p.set_defaults(func=cmd_delete)

    p = sub.add_parser("recycle", help="查询回收站")
    p.add_argument("--count", type=int)
    p.add_argument("--offset", type=int)
    p.set_defaults(func=cmd_recycle)

    p = sub.add_parser("restore", help="从回收站恢复")
    p.add_argument("file_tokens", nargs="+")
    p.set_defaults(func=cmd_restore)

    p = sub.add_parser("content", help="提取文档纯文本（异步）")
    p.add_argument("file_token")
    p.set_defaults(func=cmd_content)

    p = sub.add_parser("task", help="查询异步任务结果")
    p.add_argument("task_id")
    p.set_defaults(func=cmd_task)

    p = sub.add_parser("convert", help="文档格式转换（异步）")
    p.add_argument("file_token")
    p.add_argument("to", choices=["pdf", "docx", "xlsx", "pptx", "txt", "jpg", "png"])
    p.set_defaults(func=cmd_convert)

    return ap


if __name__ == "__main__":
    args = build_parser().parse_args()
    args.func(args)
