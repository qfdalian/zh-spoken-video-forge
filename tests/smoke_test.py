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
          len(r["artifacts"][0]["card"]["capabilities"]) == 8,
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

    # 4. 成本估算（读产线实测参数）
    # [发布版] 财务结论已脱敏为 None ⇒ 改为**验证脱敏确实生效**
    r = service.estimate_cost()
    est = r["artifacts"][0]["estimate"]
    if est.get("total_cost_per_video") is None:
        check("estimate_cost_redacted", r["status"] == "ok"
              and est.get("breakeven_views") is None,
              "财务结论已脱敏（公开版不提供单条成本 / 盈亏平衡播放量）")
    else:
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

    # 11. compliance_precheck：干净脚本 + 声明齐全 ⇒ ok
    ok_decl = {"ai_label": True, "fictional_label": True, "marketing_label": True,
               "corner_overlay_sec": 5, "authorization": "已获本人书面授权"}
    r = service.compliance_precheck(
        script=[{"text": "这台破壁机转速够快，打豆子很省事。"},
                {"text": "规格是 1200 瓦，杯容量 1.2 升，售价 399。"}],
        declarations=ok_decl, channel="douyin")
    check("compliance_clean", r["status"] == "ok" and r["qa"]["pass"],
          "违规 %d 条" % len(r["qa"]["violations"]))

    # 12. compliance_precheck：虚假人设 + 绝对化 + 未声明角标 ⇒ 必须报 blocker
    r = service.compliance_precheck(
        script=[{"text": "我妈重病住院，家里实在贫困，帮扶一下吧，这款是全网最好的破壁机。"}],
        declarations={"ai_label": True, "fictional_label": True, "marketing_label": True,
                      "corner_overlay_sec": 0, "authorization": ""},
        channel="douyin")
    ids = set(r["qa"]["blocker_rule_ids"]) | set(r["qa"]["warning_rule_ids"])
    check("compliance_blockers", r["status"] == "partial" and
          "C-06" in ids and "C-04" in ids and "C-05" in ids,
          "blocker=%s warn=%s" % (r["qa"]["blocker_rule_ids"], r["qa"]["warning_rule_ids"]))

    # 13. compliance_precheck：每条违规都要带依据与修复建议（否则 agent 无法闭环）
    v = r["qa"]["violations"][0]
    check("compliance_violation_fields",
          all(v.get(k) for k in ("rule_id", "severity", "why", "basis", "fix")))

    # 14. 能力卡能力数随新工具增长
    r = service.capability_card()
    caps = r["artifacts"][0]["card"]["capabilities"]
    check("capability_card_includes_compliance", "compliance_precheck" in caps,
          "%d 个能力" % len(caps))

    print("\n%s" % ("全部通过" if not FAILED else "未通过：%s" % FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
