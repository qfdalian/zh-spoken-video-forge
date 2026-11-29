# -*- coding: utf-8 -*-
"""agent_service · 工具实现（统一返回体）。

★ 统一返回体（agent 靠它编排下一步，这是"对 agent 友好"的核心）：
    {status, artifacts[], qa{...}, cost{...}, next_actions[], agent_card}
  · status: ok | partial | failed | not_enabled
  · qa: 带阈值判定 + 下一步修复建议 ⇒ agent 可自主闭环重试
  · cost: 带 budget_cap 语义，超限返回可续约错误
  · 失败不扣费（对齐 x402 结算语义）
"""
import os

from . import capacity, compliance, config, cost, criteria, planner

AGENT_CARD_PATH = "/agent-card.json"
SERVICE_NAME = "zh-spoken-video-forge"


def _card():
    return {
        "name": SERVICE_NAME,
        "version": "0.1.0",
        "mode": "read_only_free",
        "agent_card": AGENT_CARD_PATH,
        "capabilities": [
            "estimate_cost", "plan_spec", "validate_plan", "plan_shorts",
            "acceptance_criteria", "production_capacity", "capability_card",
            "compliance_precheck",
        ],
        "write_tools_status": "not_enabled（生产工具在订阅版开放；本版只做只读与估价）",
        "voice_fixed": "Chinese (Mandarin)_Mature_Woman（傲娇御姐，老板拍板）",
    }


def _envelope(status, artifacts=None, qa=None, cost_block=None, next_actions=None):
    return {
        "status": status,
        "artifacts": artifacts or [],
        "qa": qa or {},
        "cost": cost_block or {"usd": 0.0, "budget_cap": None, "billable": False},
        "next_actions": next_actions or [],
        "agent_card": _card(),
    }


# ── 1. estimate_cost ───────────────────────────────────────────
def estimate_cost(route="B_本机AI短剧带货", waste_multiplier=None, human_hours_per_video=None):
    overrides = {}
    if waste_multiplier is not None:
        overrides["waste_multiplier"] = float(waste_multiplier)
    if human_hours_per_video is not None:
        overrides["human_hours_per_video"] = float(human_hours_per_video)
    try:
        est = cost.estimate(route, overrides or None)
        floor = cost.price_floor_cny(overrides or None)
    except Exception as e:
        return _envelope("failed", qa={"error": str(e)},
                         next_actions=[{"tool": "capability_card", "why": "查看本服务能力与状态"}])
    qa = {
        "data_complete": est["data_complete"],
        "pending_measured": est["pending_measured"],
        "price_floor": floor,
        "credibility": "segments[].note 标注各段来源；未实测项 cost=null",
    }
    return _envelope(
        "ok",
        artifacts=[{"kind": "cost_estimate", "route": route, "estimate": est}],
        qa=qa,
        cost_block={"usd": 0.0, "budget_cap": None, "billable": False,
                    "note": "只读免费工具"},
        next_actions=[
            {"tool": "plan_shorts", "why": "拿到脚本与分镜（含密度与事件声自检）"},
            {"tool": "acceptance_criteria", "why": "确认本条要过的量化验收阈值"},
        ],
    )


# ── 2. plan_shorts ─────────────────────────────────────────────
def plan_shorts(topic, duration_sec=10.0, tone="口语、像跟朋友吐槽，带钩子",
                style=planner.DEFAULT_STYLE):
    if not topic or not str(topic).strip():
        return _envelope("failed", qa={"error": "topic 不能为空"},
                         next_actions=[{"tool": "plan_shorts", "why": "补 topic 后重试"}])
    res = planner.plan_shorts(topic=str(topic).strip(),
                              duration_sec=float(duration_sec),
                              tone=tone, style=style)
    if not res.get("ok"):
        status = res.get("status", "failed")
        return _envelope(status,
                         qa={"error": res.get("reason") or res.get("attempts"),
                             "fallback": res.get("fallback")},
                         next_actions=[
                             {"tool": "plan_spec", "why": "取生成规格，自己写台词与分镜（推荐路径）"},
                             {"tool": "validate_plan", "why": "写完用 validate_plan 自检密度与事件声"},
                         ])
    qa = res["qa"]
    status = "ok" if qa["pass"] else "partial"
    next_actions = []
    if not qa["pass"]:
        next_actions.append({
            "tool": "plan_shorts",
            "why": "自检未过：" + "；".join(qa["density"]["violations"] + qa["event_sound"]["violations"]),
        })
    next_actions.append({"tool": "estimate_cost", "why": "确认这条的成本与报价下限"})
    next_actions.append({"tool": "acceptance_criteria", "why": "对齐验收阈值（音轨/口型/视频规格）"})
    return _envelope(
        status,
        artifacts=[{"kind": "short_plan", "plan": res["plan"], "voice": res["voice"],
                    "model": res["model"], "attempts": res["attempts"]}],
        qa=qa,
        cost_block={"usd": 0.0, "budget_cap": None, "billable": False},
        next_actions=next_actions,
    )


# ── 2b. plan_spec（推荐路径：服务出规格，调用方 agent 自己写）────
def plan_spec(topic, duration_sec=10.0, tone="口语、像跟朋友吐槽，带钩子",
              style=planner.DEFAULT_STYLE):
    if not topic or not str(topic).strip():
        return _envelope("failed", qa={"error": "topic 不能为空"},
                         next_actions=[{"tool": "plan_spec", "why": "补 topic 后重试"}])
    spec = planner.plan_spec(topic=str(topic).strip(), duration_sec=float(duration_sec),
                              tone=tone, style=style)
    return _envelope(
        "ok",
        artifacts=[{"kind": "plan_spec", "spec": spec}],
        qa={"rule": "规格里的硬约束 = 验收判据的前置条件；写完必须过 validate_plan"},
        next_actions=[
            {"tool": "validate_plan", "why": "写完台词与分镜后自检（密度 4.0–6.0 字/秒 + 事件声强度）"},
            {"tool": "acceptance_criteria", "why": "对齐全量验收阈值"},
            {"tool": "estimate_cost", "why": "确认成本与报价下限"},
        ],
    )


# ── 2c. validate_plan（裁判：只判不写）────────────────────────
def validate_plan(lines, shots=None, duration_sec=10.0):
    if not lines:
        return _envelope("failed", qa={"error": "lines 不能为空"},
                         next_actions=[{"tool": "plan_spec", "why": "先取规格再写台词"}])
    qa = planner.validate_plan(lines, shots or [], float(duration_sec))
    status = "ok" if qa["pass"] else "partial"
    next_actions = []
    if not qa["pass"]:
        next_actions.append({
            "tool": "validate_plan",
            "why": "改稿后重新自检：" + "；".join(qa["density"]["violations"] + qa["event_sound"]["violations"]),
        })
    next_actions.append({"tool": "estimate_cost", "why": "确认这条的成本与报价下限"})
    return _envelope(
        status,
        artifacts=[{"kind": "plan_validation", "lines": lines, "shot_count": len(shots or [])}],
        qa=qa,
        cost_block={"usd": 0.0, "budget_cap": None, "billable": False},
        next_actions=next_actions,
    )


# ── 2d. compliance_precheck（内容合规预检：能不能发）────────────
def compliance_precheck(script, declarations=None, channel=None, category=None):
    """内容合规预检。与 validate_plan（技术验收）互补：这里管"能不能发"。

    declarations 由调用方显式传入，缺项即视为未声明：
      ai_label / fictional_label / marketing_label（三个标签）
      corner_overlay_sec（片头角标秒数，≥5）
      authorization（形象/声音授权，布尔或文字说明）
    """
    if not script:
        return _envelope("failed", qa={"error": "script 不能为空"},
                         next_actions=[{"tool": "plan_spec", "why": "先取规格再写台词"}])
    qa = compliance.check(script, declarations, channel, category)
    status = "ok" if qa.get("pass") else "partial"
    next_actions = []
    if not qa.get("pass"):
        why = "；".join(
            "%s（%s）：%s" % (v["rule_id"], v["severity"], v["fix"])
            for v in qa.get("violations", [])[:5]
        )
        next_actions.append({
            "tool": "compliance_precheck",
            "why": "按规则改完再查：" + why,
        })
    next_actions.append({"tool": "validate_plan", "why": "技术侧也要过（密度/念得完/事件声）"})
    next_actions.append({"tool": "acceptance_criteria", "why": "对齐全量验收阈值与合规项"})
    return _envelope(
        status,
        artifacts=[{"kind": "compliance_precheck", "result": qa}],
        qa=qa,
        cost_block={"usd": 0.0, "budget_cap": None, "billable": False},
        next_actions=next_actions,
    )


# ── 3. acceptance_criteria ─────────────────────────────────────
def acceptance_criteria():
    return _envelope(
        "ok",
        artifacts=[{"kind": "criteria", "items": criteria.criteria_snapshot(),
                    "compliance_rules": compliance.rules_snapshot()}],
        qa={"rule": "每条判据带阈值、来源与可信度标签"},
        next_actions=[{"tool": "plan_shorts", "why": "按判据反推台词与事件声强度"}],
    )


# ── 4. production_capacity ─────────────────────────────────────
def production_capacity():
    snap = capacity.capacity_snapshot()
    return _envelope(
        "ok",
        artifacts=[{"kind": "capacity", "snapshot": snap}],
        qa={"derivation_check": snap["policy"]["derivation_check"]},
        next_actions=[{"tool": "estimate_cost", "why": "看单条成本与产能的关系"}],
    )


# ── 5. capability_card ─────────────────────────────────────────
def capability_card():
    return _envelope(
        "ok",
        artifacts=[{"kind": "agent_card", "card": _card(),
                    "pricing": config.cfg("pricing"),
                    "read_tools_free": True,
                    "write_tools": ["render_vertical", "produce_vertical_short"]}],
        qa={"note": "写工具在本版未开放：调用会返回 not_enabled，不会静默失败"},
    )


# ── 写工具（本版未开放，诚实返回）──────────────────────────────
def not_enabled(tool_name, reason="只读免费版未开放生产工具"):
    return _envelope(
        "not_enabled",
        qa={"error": reason, "tool": tool_name},
        cost_block={"usd": 0.0, "budget_cap": None, "billable": False},
        next_actions=[
            {"tool": "capability_card", "why": "查看订阅版开放范围与价格"},
            {"tool": "estimate_cost", "why": "先估成本再决定是否订阅"},
        ],
    )


def render_vertical(**_):
    return not_enabled("render_vertical")


def produce_vertical_short(**_):
    return not_enabled("produce_vertical_short")


TOOLS = {
    "estimate_cost": estimate_cost,
    "plan_spec": plan_spec,
    "validate_plan": validate_plan,
    "plan_shorts": plan_shorts,
    "acceptance_criteria": acceptance_criteria,
    "production_capacity": production_capacity,
    "capability_card": capability_card,
    "compliance_precheck": compliance_precheck,
    "render_vertical": render_vertical,
    "produce_vertical_short": produce_vertical_short,
}
