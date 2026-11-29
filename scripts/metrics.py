# -*- coding: utf-8 -*-
"""zh-spoken-video-forge · 换量观测（metrics）

★ 为什么需要它：上架只是开始，**"有没有人真的在用"必须能被数据回答**，
否则过两周只剩一个 GitHub 仓库和一堆转发。⇒ 本脚本把各渠道的可抓指标统一到一个快照里：
  ① npm 下载量（= 安装数，最接近"被 agent 装走"的量）
  ② GitHub stars / forks / clones / commits
  ③ 官方 MCP Registry 收录情况
  ④ Smithery / PulseMCP / mcp.so 收录情况
快照落盘到 work/metrics/YYYY_MM_DD.json，并与上一次快照对比出增量。

跑法：
    py -3 scripts/metrics.py                 # 采一次快照并打印
    py -3 scripts/metrics.py --report        # 只读历史快照，打印 7 天/14 天判定
（联网抓取失败一律记为 null，不臆造数值。）

判定标准（与 PUBLISH.md 一致）：
  · 7 天内被调用/安装 > 20 次 ⇒ 有人在用
  · 14 天内目录站有自然增长 ⇒ 值得铺满目录 + 开订阅版
"""
import datetime
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "work", "metrics")
NPM_PKG = "zh-spoken-video-forge"
GH_OWNER = "qfdalian"
GH_REPO = "zh-spoken-video-forge"
GITEE_OWNER = "qfdalian"
GITEE_REPO = "share"
REGISTRY_NAME = "io.github.qfdalian/zh-spoken-video-forge"

UA = "zh-spoken-video-forge-metrics/0.1 (+https://github.com/qfdalian/zh-spoken-video-forge)"
_CTX = ssl.create_default_context()


def fetch(url, timeout=20):
    """返回解析后的 JSON；失败返回 None（不臆造）。"""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                   "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
            raw = r.read().decode("utf-8", "replace")
        return json.loads(raw)
    except Exception as e:
        return {"_error": str(e)[:200]}


def fetch_text(url, timeout=20):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
            return r.read().decode("utf-8", "replace")
    except Exception as e:
        return ""


# ── 各渠道指标 ────────────────────────────────────────────────
def npm_metrics():
    week = fetch("https://api.npmjs.org/downloads/point/last-week/%s" % NPM_PKG)
    month = fetch("https://api.npmjs.org/downloads/point/last-month/%s" % NPM_PKG)
    pkg = fetch("https://registry.npmjs.org/%s" % NPM_PKG)
    latest = None
    if isinstance(pkg, dict) and pkg.get("dist-tags"):
        latest = pkg["dist-tags"].get("latest")
    return {
        "downloads_last_week": week.get("downloads") if isinstance(week, dict) else None,
        "downloads_last_month": month.get("downloads") if isinstance(month, dict) else None,
        "published_version": latest,
        "published": bool(latest),
    }


def gh_api(path):
    """优先用已登录的 gh CLI（匿名 API 共享 IP 容易撞限流），失败再退匿名。"""
    import subprocess
    try:
        p = subprocess.run(["gh", "api", path], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=30)
        if p.returncode == 0 and p.stdout.strip():
            return json.loads(p.stdout)
    except Exception:
        pass
    return fetch("https://api.github.com/" + path)


def github_metrics():
    repo = gh_api("repos/%s/%s" % (GH_OWNER, GH_REPO))
    if not isinstance(repo, dict) or "stargazers_count" not in repo:
        return {"error": repo}
    out = {
        "stars": repo.get("stargazers_count"),
        "forks": repo.get("forks_count"),
        "watchers": repo.get("subscribers_count"),
        "open_issues": repo.get("open_issues_count"),
        "size_kb": repo.get("size"),
        "pushed_at": repo.get("pushed_at"),
        "license": (repo.get("license") or {}).get("spdx_id"),
    }
    # 近 14 天克隆数（匿名可用；gh 登录态也可用 traffic API）
    clones = gh_api("repos/%s/%s/traffic/clones" % (GH_OWNER, GH_REPO))
    if isinstance(clones, dict) and "clones" in clones:
        out["clones_per_day"] = clones["clones"]
    views = gh_api("repos/%s/%s/traffic/views" % (GH_OWNER, GH_REPO))
    if isinstance(views, dict) and "views" in views:
        out["views_per_day"] = views["views"]
    return out


def registry_metrics():
    """官方 MCP Registry 是否已收录我们（search + 精确版本读回）。"""
    q = REGISTRY_NAME.replace("/", "%2F")
    s = fetch("https://registry.modelcontextprotocol.io/v0.1/servers?search=%s&limit=10" % q)
    listed = False
    if isinstance(s, dict) and isinstance(s.get("servers"), list):
        for item in s["servers"]:
            name = (item.get("server") or {}).get("name")
            if name == REGISTRY_NAME:
                listed = True
    exact = fetch("https://registry.modelcontextprotocol.io/v0.1/servers/%s/versions/0.1.0"
                  % REGISTRY_NAME.replace("/", "%2F"))
    version_status = None
    if isinstance(exact, dict):
        version_status = (exact.get("server") or {}).get("_meta", {}) \
            .get("io.modelcontextprotocol.registry/official", {}).get("status")
    return {"listed": listed, "version_0_1_0_status": version_status}


def directory_metrics():
    """目录站收录检测：只做「有没有出现我们的条目」，且**不能被搜索词回显骗了**。

    ★ 教训：mcp.so 的搜索页会把查询词原样回显在 HTML 里 ⇒ 只判断"名字出现过"
      会得到假阳性。⇒ 改为要求命中**条目链接形态**（如 /server/zh-spoken-video-forge）
      或出现次数 > 1；页面取不到时记 unreachable（不记"未收录"）。
    """
    out = {}
    probes = {
        "smithery": ("https://registry.smithery.ai/servers?q=%s" % NPM_PKG,
                     ["/server/zh-spoken-video-forge", "zh-spoken-video-forge"]),
        "pulsemcp": ("https://www.pulsemcp.com/servers?q=%s" % NPM_PKG,
                     ["/servers/zh-spoken-video-forge", "zh-spoken-video-forge"]),
        "mcp_so": ("https://mcp.so/search?q=%s" % NPM_PKG,
                   ["/server/zh-spoken-video-forge", "/zh-spoken-video-forge"]),
    }
    for name, (url, patterns) in probes.items():
        html = fetch_text(url)
        if not html:
            out[name] = {"status": "unreachable", "listed": None,
                         "note": "页面取不到（网络/超时），不等于未收录"}
            continue
        hits = html.count("zh-spoken-video-forge")
        # ★ 必须命中**条目链接**才算收录；仅搜索词回显不算
        entry_link = re.search(r'href="[^"]*/servers?/zh-spoken-video-forge', html) is not None
        empty_result = ("0 results" in html) or ("No servers match" in html) \
            or ('total:0' in html) or ('"total":0' in html)
        listed = bool(entry_link) and not empty_result
        out[name] = {
            "status": "ok",
            "listed": listed,
            "entry_link_found": entry_link,
            "name_occurrences": hits,
            "fetched_bytes": len(html),
            "note": ("站点明确返回 0 结果" if empty_result else
                     ("已命中条目链接" if listed else "仅搜索词回显，未收录")),
        }
    return out


def gitee_metrics():
    """Gitee 仓库观测（国内主渠道）。公开仓库无需 token 即可读元数据。"""
    j = fetch("https://gitee.com/api/v5/repos/%s/%s" % (GITEE_OWNER, GITEE_REPO))
    if not isinstance(j, dict) or "full_name" not in j:
        return {"reachable": False}
    return {
        "reachable": True,
        "repo": j.get("full_name"),
        "public": j.get("public"),
        "stars": j.get("stargazers_count"),
        "forks": j.get("forks_count"),
        "watchers": j.get("watchers_count"),
        "updated_at": j.get("updated_at"),
    }


def collect():
    return {
        "ts": datetime.datetime.now().isoformat(timespec="seconds"),
        "npm": npm_metrics(),
        "github": github_metrics(),
        "gitee": gitee_metrics(),
        "registry": registry_metrics(),
        "directories": directory_metrics(),
    }


def save(snap):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, "%s.json" % datetime.date.today().strftime("%Y_%m_%d"))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=2)
    return path


def history():
    if not os.path.isdir(OUT_DIR):
        return []
    out = []
    for fn in sorted(os.listdir(OUT_DIR)):
        if fn.endswith(".json"):
            with open(os.path.join(OUT_DIR, fn), "r", encoding="utf-8") as f:
                try:
                    out.append((fn[:-5], json.load(f)))
                except Exception:
                    pass
    return out


def delta(cur, old):
    """两快照间的增量（只对数值字段做差）。"""
    diffs = {}

    def walk(a, b, prefix=""):
        if isinstance(a, dict) and isinstance(b, dict):
            for k in a:
                walk(a[k], b.get(k), prefix + "/" + k)
        elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
            diffs[prefix] = round(a - b, 4)
    walk(cur, old)
    return diffs


def report():
    h = history()
    print("快照数：%d" % len(h))
    for name, snap in h[-5:]:
        g = snap.get("github", {})
        n = snap.get("npm", {})
        r = snap.get("registry", {})
        d = snap.get("directories", {})
        ge = snap.get("gitee", {})
        print("%s | npm 周下载 %s | gh stars %s | gh clones %s | gitee stars %s | gitee watchers %s | registry %s | 目录 %s" % (
            name, n.get("downloads_last_week"), g.get("stars"),
            (g.get("clones_per_day") or {}).get("total") if isinstance(g.get("clones_per_day"), dict) else None,
            ge.get("stars"), ge.get("watchers"),
            r.get("listed"),
            {k: v.get("listed") for k, v in d.items()}))
    if len(h) >= 2:
        cur, old = h[-1][1], h[-2][1]
        print("\n与上一次快照的增量：%s" % json.dumps(delta(cur, old), ensure_ascii=False))
    print("\n判定标准：7 天调用/安装 > 20 ⇒ 有人在用；14 天目录站有自然增长 ⇒ 值得铺满目录 + 开订阅版。")
    print("（远端 agent 的真实调用次数本机不可直接观测 ⇒ 以 npm 下载 + GitHub clones + 目录收录 作为代理指标。）")


def main():
    if "--report" in sys.argv:
        report()
        return 0
    snap = collect()
    path = save(snap)
    print("快照已存：%s\n" % path)
    print(json.dumps(snap, ensure_ascii=False, indent=2))
    print()
    report()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
