#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""agent_service · MCP 服务器（stdio / HTTP 双形态）。

只读免费版 v0.1：
  · 暴露 5 个只读工具（估价 / 策划 / 判据 / 产能 / 能力卡）
  · 2 个生产工具在本版返回 not_enabled（诚实，不静默失败）

跑法：
    py -3 mcp/server.py              # stdio（Claude Code / Cursor / Codex CLI 等）
    py -3 mcp/server.py --http 8848  # streamable-http（自控部署，本机默认不开公网）

设计纪律：
  · 每个工具描述都写清「输入示例 + 输出 schema + 边界」—— agent 靠这个判断要不要买。
  · 所有返回体走 service._envelope 的统一结构。
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent_service import service  # noqa: E402

try:
    from mcp.server.fastmcp import FastMCP
except Exception as e:  # pragma: no cover
    print("缺少 mcp SDK：pip install mcp  （%s）" % e, file=sys.stderr)
    raise

mcp = FastMCP("zh-spoken-video-forge")


@mcp.tool(
    name="estimate_cost",
    description=("估算一条中文竖屏短视频的**分段成本**与**盈亏平衡播放量**（本机 GPU 口径）。\n"
                 "输入示例：{\"route\": \"B_本机AI短剧带货\", \"waste_multiplier\": 1.82}\n"
                 "输出：{status, artifacts[0].estimate{segments[], total_cost_per_video, "
                 "breakeven_views, data_complete}, qa.price_floor, cost, next_actions}\n"
                 "边界：本工具只读、免费、不产生任何 GPU 占用；未实测项 cost=null 且 "
                 "pending_measured 非空（不会用假设值冒充实测）。"),
)
def estimate_cost(route: str = "B_本机AI短剧带货",
                  waste_multiplier: float = None,
                  human_hours_per_video: float = None) -> dict:
    return service.estimate_cost(route=route,
                                 waste_multiplier=waste_multiplier,
                                 human_hours_per_video=human_hours_per_video)


@mcp.tool(
    name="plan_spec",
    description=("★ **推荐入口**：返回中文竖屏短视频的**生成规格**——提示词模板 + 硬约束 + "
                 "输出 schema + 验收判据，由你（调用方 agent）据此自己写台词与分镜；"
                 "写完用 validate_plan 自检。\n"
                 "输入示例：{\"topic\": \"宿舍里囤的零食，先说结论\", \"duration_sec\": 10}\n"
                 "输出：{status, artifacts[0].spec{prompt_template, output_schema, hard_constraints, next_step}}\n"
                 "边界：只读、免费、无 LLM 调用（你自己就是 LLM）；服务只负责「出题」与「判卷」，"
                 "不代写 ⇒ 没有双份 token 成本，也没有凭据依赖。"),
)
def plan_spec(topic: str,
              duration_sec: float = 10.0,
              tone: str = "口语、像跟朋友吐槽，带钩子",
              style: str = service.planner.DEFAULT_STYLE) -> dict:
    return service.plan_spec(topic=topic, duration_sec=duration_sec, tone=tone, style=style)


@mcp.tool(
    name="validate_plan",
    description=("★ **裁判工具**：对你写好的台词与分镜跑自检——台词密度 4.0–6.0 字/秒、"
                 "单句念得完（atempo 估算 0.85–1.30）、声音事件是否写了具体动作。\n"
                 "输入示例：{\"lines\": [{\"text\": \"我妈问我中午吃什么，我没敢答。\", "
                 "\"window_start\": 0.10, \"window_end\": 2.85}], "
                 "\"shots\": [{\"index\": 1, \"soundscape\": \"the crisp chip breaks with a loud crunchy snap\", "
                 "\"visual_prompt\": \"...\"}]}\n"
                 "输出：{status（ok=全过 / partial=有违规）, qa.density.rows[], "
                 "qa.density.violations[], qa.event_sound.violations[], next_actions}\n"
                 "边界：只读、免费、只判不写。★ 判据跑前定死，不许事后放宽；"
                 "status=partial 时按 violations 改稿后重新自检。"),
)
def validate_plan(lines: list, shots: list = None, duration_sec: float = 10.0) -> dict:
    return service.validate_plan(lines=lines, shots=shots or [], duration_sec=duration_sec)


@mcp.tool(
    name="plan_shorts",
    description=("生成中文竖屏短视频的台词 + 分镜 + 画面提示词（**需要本机 LLM 通道已启用**；"
                 "默认未启用 ⇒ 返回 status=not_available 并指引改用 plan_spec + validate_plan）。\n"
                 "输入示例：{\"topic\": \"宿舍零食测评\", \"duration_sec\": 10}\n"
                 "输出：{status, artifacts[0].plan{lines[], shots[], cta}, qa.density.rows[]}\n"
                 "边界：★ 台词密度与声音事件强度**跑前定死**（密度 4.0–6.0 字/秒；"
                 "overall_soundscape 必须写『名词+动作+触感材质』），不达标返回 status=partial "
                 "并给出 next_actions。模型通道固定，失败不静默降级。"),
)
def plan_shorts(topic: str,
                duration_sec: float = 10.0,
                tone: str = "口语、像跟朋友吐槽，带钩子",
                style: str = service.planner.DEFAULT_STYLE) -> dict:
    return service.plan_shorts(topic=topic, duration_sec=duration_sec, tone=tone, style=style)


@mcp.tool(
    name="acceptance_criteria",
    description=("返回本服务全部**量化验收判据**（音轨电平/语音频段/peak、口型 v4 相关性、"
                 "视频规格与帧数规则、时长与合规标注）。\n"
                 "输入示例：{}\n"
                 "输出：{status, artifacts[0].items[{group, key, threshold, rule, credibility, source}]}\n"
                 "边界：只读、免费。判据是量化阈值 ⇒ 生成模板已同步约束达标强度。"),
)
def acceptance_criteria() -> dict:
    return service.acceptance_criteria()


@mcp.tool(
    name="production_capacity",
    description=("返回**产能与生产窗口**（每日 00:00–10:00 夜间批跑）与每日成片上限。\n"
                 "输入示例：{}\n"
                 "输出：{status, artifacts[0].snapshot{policy{daily_video_cap, derivation_check}, "
                 "in_production_window, queue}}\n"
                 "边界：只读、免费。★ 只读版未接真实队列 ⇒ queue.depth 为占位值 0。"),
)
def production_capacity() -> dict:
    return service.production_capacity()


@mcp.tool(
    name="capability_card",
    description=("返回本服务的能力清单、定价结构与读写边界（agent 自我介绍用）。\n"
                 "输入示例：{}\n"
                 "输出：{status, artifacts[0].card{name, version, mode, capabilities}}\n"
                 "边界：只读、免费。生产工具（render_vertical / produce_vertical_short）"
                 "在本版返回 status=not_enabled。"),
)
def capability_card() -> dict:
    return service.capability_card()


@mcp.tool(
    name="render_vertical",
    description=("【本版未开放】按计划渲染竖版成片（底图视频 + 口型 + 混流）。"
                 "调用返回 status=not_enabled 与订阅指引，不产生任何 GPU 占用。"),
)
def render_vertical(plan_ref: str = "") -> dict:
    return service.render_vertical(plan_ref=plan_ref)


@mcp.tool(
    name="produce_vertical_short",
    description=("【本版未开放】端到端成片（脚本 → 配音 → 渲染 → 质检）。"
                 "调用返回 status=not_enabled 与订阅指引，不产生任何 GPU 占用。"),
)
def produce_vertical_short(topic: str = "", duration_sec: float = 10.0) -> dict:
    return service.produce_vertical_short(topic=topic, duration_sec=duration_sec)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--http", type=int, default=0, help="以 streamable-http 起服并监听该端口")
    args = ap.parse_args()
    if args.http:
        mcp.settings.port = args.http
        mcp.run(transport="streamable-http")
    else:
        mcp.run()   # stdio


if __name__ == "__main__":
    main()
