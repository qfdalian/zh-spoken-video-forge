# -*- coding: utf-8 -*-
"""agent_service · MCP 协议层自检（stdio 真实起服 → 列工具 → 调一个工具）。

跑法：py -3 tests/mcp_client_test.py
"""
import asyncio
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

EXPECTED = {"estimate_cost", "plan_spec", "validate_plan", "plan_shorts",
            "acceptance_criteria", "production_capacity", "capability_card",
            "compliance_precheck", "render_vertical", "produce_vertical_short"}


async def main():
    params = StdioServerParameters(
        command="py", args=["-3", os.path.join(ROOT, "mcp", "server.py")],
        env={**os.environ, "PYTHONUTF8": "1"})
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            print("server:", init.serverInfo.name, init.serverInfo.version)
            tools = await session.list_tools()
            names = {t.name for t in tools.tools}
            print("tools(%d): %s" % (len(names), ", ".join(sorted(names))))
            missing = EXPECTED - names
            print("✓ 工具齐全" if not missing else "✗ 缺工具：%s" % missing)
            res = await session.call_tool("estimate_cost", {"route": "B_本机AI短剧带货"})
            payload = res.structuredContent or {}
            print("estimate_cost status:", (payload.get("status") or res.content[0].text[:120]))
            res2 = await session.call_tool("production_capacity", {})
            p2 = res2.structuredContent or {}
            print("production_capacity status:", p2.get("status"),
                  "| content0:", res2.content[0].text[:200].replace("\n", " "))
            res3 = await session.call_tool("compliance_precheck", {
                "script": [{"text": "我妈重病住院，家里实在贫困，帮扶一下吧。"}],
                "declarations": {"ai_label": True}})
            p3 = res3.structuredContent or {}
            print("compliance_precheck status:", p3.get("status"),
                  "| blockers:", (p3.get("qa") or {}).get("blocker_rule_ids"))
            return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
