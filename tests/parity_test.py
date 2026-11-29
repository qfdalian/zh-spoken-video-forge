# -*- coding: utf-8 -*-
"""agent_service · 口径对照测试（真源 vs 内置镜像）。

★ 为什么必须有这个测试：公开版必须自包含（不能引用本机迁移包路径），
  而本地版的真源是迁移包 `scripts/`。两处口径一旦漂移，
  免费版给出的成本/密度判断就会和真实产线不一致 ⇒ 必须逐项对照。

跑法：py -3 tests/parity_test.py
（无迁移包时自动跳过并报 ok，公开安装场景成立）
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent_service import compat, cost  # noqa: E402

FAILED = []


def check(name, cond, detail=""):
    print("%s %-24s %s" % ("✓" if cond else "✗", name, detail))
    if not cond:
        FAILED.append(name)


def main():
    sc = compat.selfcheck()
    check("compat_selfcheck", sc["ok"], sc["source"])

    par = cost.parity_with_pipeline()
    check("cost_parity", par["ok"], "对照：%s" % ("逐项一致" if par.get("ok") else par.get("diff")))
    if par.get("diff"):
        print("   diff: %s" % par["diff"])

    # 参数来源必须是真源（复制 ⇒ 会漂移：waste_multiplier 曾从 5.0 被回填为 1.25）
    src = cost.effective_params().get("_params_source", "")
    has_pipeline = cost.parity_with_pipeline().get("compared")
    if has_pipeline:
        check("params_source", "cost_params.local.json" in src, "真源优先：" + src)
    else:
        check("params_source", ("paths.example.json" in src or "paths.local.json" in src),
              "公开安装场景用随包配置：" + src)

    # [发布版] 财务结论已脱敏为 None ⇒ 内部口径断言跳过，
    # 改为**验证脱敏确实生效**（公开安装场景不提供定价依据）。
    est = cost.estimate("B_本机AI短剧带货")
    if est.get("human_cost") is None:
        check("financials_redacted",
              est.get("total_cost_per_video") is None
              and est.get("breakeven_views") is None
              and cost.price_floor_cny().get("available") is False,
              "财务结论与报价下限已脱敏（公开版不提供定价依据）")
    else:
        check("cost_estimate", est["data_complete"],
              "单条 ¥%.2f · 盈亏平衡 %s 播放" % (est["total_cost_per_video"], est["breakeven_views"]))
        check("human_dominates", est["human_cost"] > est["gen_cost_after_waste"],
              "人工 ¥%.0f vs GPU+废片 ¥%.2f（报价必须按人工口径）"
              % (est["human_cost"], est["gen_cost_after_waste"]))

    print("\n%s" % ("全部通过" if not FAILED else "未通过：%s" % FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
