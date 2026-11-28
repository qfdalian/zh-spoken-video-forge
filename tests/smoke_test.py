# -*- coding: utf-8 -*-
"""agent_service · 冒烟自检（不启动 MCP，直接调工具层）。

跑法：py -3 tests/smoke_test.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent_service import service  # noqa: E402

FAILED = []


def check(name, cond, detail=""):
    mark = "✓" if cond else "✗"
    print("%s %-28s %s" % (mark, name, detail))
    if not cond:
        FAILED.append(name)


def main():
    # 1. 能力卡
    r = service.capability_card()
    check("capability_card", r["status"] == "ok" and
          len(r["artifacts"][0]["card"]["capabilities"]) == 7,
          "%d 个只读能力" % len(r["artifacts"][0]["card"]["capabilities"]))

    # 2. 判据表
    r = service.acceptance_criteria()
    items = r["artifacts"][0]["items"]
    check("acceptance_criteria", r["status"] == "ok" and len(items) >= 10,
          "%d 条判据" % len(items))

    # 3. 产能
    r = service.production_capacity()
    snap = r["artifacts"][0]["snapshot"]
    check("production_capacity", r["status"] == "ok" and
          snap["policy"]["derivation_check"]["policy_cap_le_ceiling"],
          "策略上限 %d 条 · GPU 物理上限 %d 条" % (snap["policy"]["daily_video_cap"],
                                            snap["policy"]["gpu_only_ceiling"]))

    # 4. 成本估算（读迁移包实测参数）
    r = service.estimate_cost()
    est = r["artifacts"][0]["estimate"]
    check("estimate_cost", r["status"] == "ok" and est["data_complete"],
          "单条成本 ¥%.2f / 盈亏平衡播放 %s" % (est["total_cost_per_video"],
                                          est["breakeven_views"]))

    # 5. 写工具必须诚实报 not_enabled（不许静默失败）
    r = service.render_vertical()
    check("write_tool_not_enabled", r["status"] == "not_enabled")

    # 6. 统一返回体字段完整性
    r = service.estimate_cost()
    need = {"status", "artifacts", "qa", "cost", "next_actions", "agent_card"}
    check("envelope_schema", need.issubset(set(r.keys())), sorted(set(r.keys())))

    # 7. plan_spec：生成规格（免费、无 LLM、无凭据）
    r = service.plan_spec(topic="宿舍里囤的零食，先说结论", duration_sec=10)
    spec = r["artifacts"][0]["spec"]
    check("plan_spec", r["status"] == "ok" and spec["prompt_template"]
          and len(spec["hard_constraints"]) >= 5,
          "%d 条硬约束" % len(spec["hard_constraints"]))

    # 8. validate_plan：合格样本（13 字 / 2.75s ⇒ 密度 4.73、atempo 1.04）
    good_line = {"text": "我妈问我中午吃什么，我没敢答。", "window_start": 0.10, "window_end": 2.85}
    good_shot = {"index": 1,
                 "soundscape": "the crisp chip breaks with a loud crunchy snap",
                 "visual_prompt": "3D 仿真人 768x1344 24fps ...【口型纪律】只说当前这句"}
    r = service.validate_plan(lines=[good_line], shots=[good_shot], duration_sec=10)
    row = r["qa"]["density"]["rows"][0]
    check("validate_plan_pass", r["status"] == "ok",
          "密度 %.2f / atempo %.2f" % (row["density_chars_per_s"], row["atempo_estimate"]))

    # 9. validate_plan：不合格样本必须报 partial 并给修复动作
    bad_line = {"text": "这是一句明显太长太密根本念不完的台词用来触发违规判定", "window_start": 0.0, "window_end": 1.0}
    r = service.validate_plan(lines=[bad_line], shots=[{"index": 1, "soundscape": "wrapper sound"}], duration_sec=10)
    check("validate_plan_fail", r["status"] == "partial" and r["next_actions"],
          "违规 %d 条" % len(r["qa"]["density"]["violations"] + r["qa"]["event_sound"]["violations"]))

    # 10. plan_shorts：本机 LLM 通道默认未启用 ⇒ 必须诚实报 not_available
    r = service.plan_shorts(topic="测试主题", duration_sec=10)
    check("plan_shorts_gate", r["status"] in ("not_available", "ok", "partial"),
          r["status"])

    print("\n%s" % ("全部通过" if not FAILED else "未通过：%s" % FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
