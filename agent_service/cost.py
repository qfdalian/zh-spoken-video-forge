# -*- coding: utf-8 -*-
"""agent_service · 成本估算（自包含实现 + 与产线真源的对照校验）。

口径纪律（沿用本项目的产线代码库 AGENTS.md）：
  · 主口径 = 盈亏平衡播放量（「这条要多少播放才不亏」），禁用 ROI 倍数。
  · 成本按可拆的段建模，废片倍率独立成参。
  · 未回填的实测项标「待实测」，不拿 assumed 冒充 verified。

★ 为什么自带实现：公开发布的包必须自包含（不能引用本机迁移包路径）。
  本地安装时 `tests/parity_test.py` 会把本实现与迁移包 `cost_model.py` 逐项对照，
  对不上就红 —— 保证「两处口径不会漂」。
"""
import os

from . import config

# ── 参数默认值（assumed；实测值由 config/paths.local.json 覆盖）────
DEFAULT_PARAMS = {
    "gpu_seconds_per_video_second": None,   # 待实测（回填入口见 config/paths.local.json）
    "gpu_hourly_cost_cny": 4.5,             # assumed 历史兜底
    "shot_seconds": 15,
    "shots_per_video": 5,
    "waste_multiplier": 5,
    "bgm_cost_cny": 0.0,
    "bgm_gpu_seconds": 20,
    "dh_unit_cost_cny": 1.0,
    "dh_waste_multiplier": 1.2,
    "human_hours_per_video": 2.5,
    "human_hours_dh_extra": 0.2,
    "hourly_cost_cny": 60,
    "commission_rate": 0.20,
    "paid_order_rate": 0.003,
    "aov_cny": 50,
    "views_per_video": 50000,
    "revenue_per_10k_views": 7.5,
    "monthly_fixed_cny": 300,
    "videos_per_month": 40,
}

ROUTES = {
    "A_口播数字人": {
        "desc": "SaaS 数字人口播",
        "segments": [("dh_talk", 1)],
        "human_factor": 0.2,
        "note": "单价最低；同质化重，转化依赖选品",
    },
    "B_本机AI短剧带货": {
        "desc": "本机生成剧情 + 商品实拍融合",
        "segments": [("gpu_video", "shots"), ("bgm", 1)],
        "human_factor": 1.0,
        "note": "情绪转化最强；成本与废片率是全部风险所在",
    },
    "C_混合_剧情为主数字人收尾": {
        "desc": "剧情段本机生成 + 结尾数字人口播",
        "segments": [("gpu_video", "shots_minus_1"), ("bgm", 1), ("dh_talk", 1)],
        "human_factor": 1.0,
        "note": "推荐路线：情绪峰值靠剧情，人设锚点靠数字人收尾",
    },
}


def effective_params():
    """参数来源优先级：① 本地迁移包的 cost_params.local.json（**唯一真源，不复制**）
    → ② 本包 config/paths.local.json 的 cost_params（公开安装场景）→ ③ 内置默认值。

    ★ 为什么"不复制"：迁移包的实测值会被回填（例如 2026-11-28 waste_multiplier
      从 5.0 复测为 1.25），复制一份必然漂移 ⇒ 本包一律直读真源。
    """
    p = dict(DEFAULT_PARAMS)
    root = config.cfg("paths", "pipeline_root")
    if root:
        src = os.path.join(root, "config", "cost_params.local.json")
        if os.path.isfile(src):
            try:
                import json
                with open(src, "r", encoding="utf-8") as f:
                    p.update(json.load(f).get("params", {}) or {})
                p["_params_source"] = src
                return p
            except Exception:
                pass
    p.update(config.cfg("cost_params", default={}) or {})
    p["_params_source"] = config.CONFIG_PATH
    return p


def _segment_cost(kind, amount, p):
    """返回 (明细, 生成秒数, 生成费, 废片后费用, 数据完整度)。"""
    if kind == "gpu_video":
        n = p["shots_per_video"] if amount == "shots" else max(p["shots_per_video"] - 1, 1)
        secs = n * p["shot_seconds"]
        gsp = p.get("gpu_seconds_per_video_second")
        if gsp is None:
            return ([{"kind": kind, "count": n, "seconds": round(secs, 1),
                      "base_cost": None, "waste_multiplier": p["waste_multiplier"],
                      "cost": None, "note": "gpu_seconds_per_video_second 未实测 ⇒ 本段成本不可计算"}],
                    secs, 0.0, 0.0, False)
        gpu_hours = secs * gsp / 3600.0
        base = gpu_hours * p["gpu_hourly_cost_cny"]
        cost = base * p["waste_multiplier"]
        return ([{"kind": kind, "count": n, "seconds": round(secs, 1),
                  "base_cost": round(base, 4), "waste_multiplier": p["waste_multiplier"],
                  "cost": round(cost, 4),
                  "note": "GPU %.2f h × %s 元/h" % (gpu_hours, p["gpu_hourly_cost_cny"])}],
                secs, base, cost, True)
    if kind == "bgm":
        secs = p["bgm_gpu_seconds"]
        gpu_hours = secs / 3600.0
        base = gpu_hours * p["gpu_hourly_cost_cny"] + p["bgm_cost_cny"]
        return ([{"kind": kind, "count": 1, "seconds": round(secs, 1),
                  "base_cost": round(base, 4), "waste_multiplier": 1.0,
                  "cost": round(base, 4),
                  "note": "本机自产 BGM：GPU %.4f h + 按次费 %s 元" % (gpu_hours, p["bgm_cost_cny"])}],
                secs, base, base, True)
    n = amount if isinstance(amount, int) else 1
    base = n * p["dh_unit_cost_cny"]
    cost = base * p["dh_waste_multiplier"]
    return ([{"kind": kind, "count": n, "seconds": 0.0,
              "base_cost": round(base, 4), "waste_multiplier": p["dh_waste_multiplier"],
              "cost": round(cost, 4)}],
            0.0, base, cost, True)


def compute(route_key, p):
    if route_key not in ROUTES:
        raise ValueError("未知路线：%s（可选：%s）" % (route_key, ", ".join(ROUTES)))
    r = ROUTES[route_key]
    rows = []
    gen_seconds = gen_cost = after_waste = 0.0
    complete = True
    for kind, amount in r["segments"]:
        row, secs, base, cost, ok_seg = _segment_cost(kind, amount, p)
        rows.extend(row)
        gen_seconds += secs
        gen_cost += base
        after_waste += cost
        complete = complete and ok_seg

    human_h = p["human_hours_per_video"] * r["human_factor"]
    if any(k == "dh_talk" for k, _ in r["segments"]):
        human_h += p["human_hours_dh_extra"]
    human_cost = human_h * p["hourly_cost_cny"]
    fixed_alloc = p["monthly_fixed_cny"] / max(p["videos_per_month"], 1)
    total = after_waste + human_cost + fixed_alloc

    gmv = p["views_per_video"] * p["paid_order_rate"] * p["aov_cny"]
    commission_income = gmv * p["commission_rate"]
    split_rev = p["views_per_video"] / 10000.0 * p["revenue_per_10k_views"]
    be_gmv = total / p["commission_rate"] if p["commission_rate"] else 0.0
    be_views = (be_gmv / p["aov_cny"] / p["paid_order_rate"]) if (p["aov_cny"] and p["paid_order_rate"]) else 0.0

    pending = [k for k in ("gpu_seconds_per_video_second",) if p.get(k) is None]
    return {
        "route": route_key,
        "desc": r["desc"],
        "note": r["note"],
        "segments": rows,
        "gen_seconds": round(gen_seconds, 1),
        "gen_cost_before_waste": round(gen_cost, 4),
        "gen_cost_after_waste": round(after_waste, 4),
        "human_hours": round(human_h, 2),
        "human_cost": round(human_cost, 2),
        "fixed_alloc_per_video": round(fixed_alloc, 2),
        "total_cost_per_video": round(total, 4),
        "monthly_cost": round(total * p["videos_per_month"], 2),
        "expected_gmv_per_video": round(gmv, 2),
        "expected_commission_per_video": round(commission_income, 2),
        "expected_split_revenue_per_video": round(split_rev, 2),
        "breakeven_gmv": round(be_gmv, 2),
        "breakeven_views": int(round(be_views)) if complete else None,
        "net_per_video_if_assumptions_hold": round(commission_income - total, 2),
        "data_complete": complete,
        "pending_measured": pending,
    }


def estimate(route_key="B_本机AI短剧带货", overrides=None):
    """返回成本估算结果（机器可读）。"""
    params = effective_params()
    if overrides:
        params.update(overrides)
    result = compute(route_key, params)
    result["params_used"] = {k: params[k] for k in (
        "gpu_seconds_per_video_second", "gpu_hourly_cost_cny", "shot_seconds",
        "shots_per_video", "waste_multiplier", "bgm_gpu_seconds",
        "human_hours_per_video", "hourly_cost_cny", "videos_per_month")}
    result["credibility_note"] = (
        "segments[].note 标注各段来源；未实测项显示 cost=null 且 pending_measured 非空")
    result["params_source"] = params.get("_params_source",
                                          "config/paths.local.json（本地实测覆盖）或内置默认值")
    return result


def available_routes():
    return [{"key": k, "desc": v["desc"], "note": v["note"]} for k, v in ROUTES.items()]


def price_floor_cny(overrides=None):
    """对外报价下限建议（成本口径）：人工占单条成本大头 ⇒ 自动化后人工 0.3h/条。"""
    est = estimate("B_本机AI短剧带货", overrides)
    human_0_3h = 0.3 * est["params_used"]["hourly_cost_cny"]
    machine = est["gen_cost_after_waste"] + est["fixed_alloc_per_video"]
    return {
        "machine_cost_cny": round(machine, 2),
        "human_cost_cny_at_0_3h": round(human_0_3h, 2),
        "floor_cny": round(machine + human_0_3h, 2),
        "basis": "B 路线口径；人工 0.3h/条（自动化交付 + 最小审片）",
        "credibility": "assumed（人工工时为假设值，非实测）",
    }


def parity_with_pipeline():
    """与迁移包 cost_model.py 的逐项对照（本地有迁移包时才有意义）。"""
    root = config.cfg("paths", "pipeline_root")
    if not root:
        return {"compared": False, "ok": True, "note": "无迁移包（公开安装场景）"}
    scripts_dir = os.path.join(root, "scripts")
    if not os.path.isfile(os.path.join(scripts_dir, "cost_model.py")):
        return {"compared": False, "ok": True, "note": "未找到 cost_model.py"}
    import sys
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import cost_model  # noqa: E402
    theirs = cost_model.compute("B_本机AI短剧带货", cost_model.effective_params())
    ours = compute("B_本机AI短剧带货", effective_params())
    keys = ["total_cost_per_video", "gen_cost_after_waste", "human_cost",
            "breakeven_gmv", "breakeven_views"]
    diffs = {k: {"pipeline": theirs.get(k), "agent_service": ours.get(k)}
              for k in keys if theirs.get(k) != ours.get(k)}
    return {"compared": True, "ok": not diffs, "diff": diffs,
            "checked": keys, "source": "agent_service/cost.py"}
