# -*- coding: utf-8 -*-
"""agent_service · 产能与队列（只读）。

★ 老板 2026-11-28 拍板：生产窗口 = 每天 00:00–10:00（本机夜间批跑，白天不占机器）。
★ 产能上限由实测 exec 时长推导，不手抄：cap = 窗口秒数 ÷ (exec × 废片倍率) 向下取整。
"""
import datetime

from . import config, cost


def _cap_from_window(hours, exec_seconds, waste):
    window_seconds = hours * 3600.0
    return int(window_seconds // max(exec_seconds * waste, 1.0))


def capacity_snapshot(now=None):
    now = now or datetime.datetime.now()
    win = config.cfg("capacity", "night_window")
    exec_s = config.cfg("capacity", "exec_seconds_per_attempt_15s")
    policy_cap = config.cfg("capacity", "daily_video_cap")
    # ★ 废片倍率取**成本模型真源**的当前值（会被实测回填），不在这里复制一份
    live_waste = cost.effective_params().get("waste_multiplier")
    derived = _cap_from_window(win["hours"], exec_s, live_waste)
    in_window = win["start_hour"] <= now.hour < win["end_hour"]
    return {
        "policy": {
            "production_window": "每日 %02d:00–%02d:00（本地时间）" % (win["start_hour"], win["end_hour"]),
            "daily_video_cap": policy_cap,
            "daily_video_cap_nature": "策略上限（人工审片/交付节奏），不是 GPU 物理上限",
            "gpu_only_ceiling": derived,
            "gpu_only_ceiling_formula": "%ds ÷ (%ss × 废片 %s) = %d 条" % (
                win["hours"] * 3600, exec_s, live_waste, derived),
            "daily_video_cap_derivation": config.cfg("capacity", "daily_video_cap_derivation"),
            "derivation_check": {
                "window_hours": win["hours"],
                "exec_seconds_per_attempt_15s": exec_s,
                "waste_multiplier": live_waste,
                "waste_source": "成本模型真源（config/cost_params.local.json）",
                "gpu_only_ceiling": derived,
                "policy_cap_le_ceiling": policy_cap <= derived,
            },
            "source": "config/paths.local.json · capacity（老板 2026-11-28 拍板 + 实测 exec 回填）",
        },
        "now": now.isoformat(timespec="seconds"),
        "in_production_window": in_window,
        "queue": {
            "depth": 0,
            "status": "idle" if not in_window else "accepting",
            "note": "只读版未接生产队列 ⇒ 队列读数为占位；生产版上线后由 worker 写入真实值",
        },
        "unit_economics": {
            "gpu_seconds_per_attempt_15s": exec_s,
            "gpu_seconds_per_video_second": cost.effective_params().get(
                "gpu_seconds_per_video_second"),
            "credibility": "verified（H3 I2V 768×1344 / 362 帧实测）",
        },
    }
