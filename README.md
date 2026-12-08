# zh-spoken-video-forge

**Chinese vertical short-video toolchain for AI agents** — 中文竖屏短视频工厂（给 AI agent 用的能力包）。

Give an agent the three things it usually lacks: **what it will cost**, **how to write a script that
actually works**, and **the numeric acceptance bar** the finished video must clear.

> Current version: **read-only, free, no GPU, no API key, no account.** Production tools
> (`render_vertical` / `produce_vertical_short`) return `status=not_enabled` — honest, never silent.

## 中文速览

给 AI agent 用的中文竖屏短视频能力包：先算**成本**、再出**生成规格**、最后**判卷**。

- ★ 推荐三步闭环：`plan_spec`（出规格）→ **调用方 agent 自己写**台词分镜 → `validate_plan`（服务当裁判）
- 服务**不代写**：MCP 工具内部再调一次 LLM 会双份烧 token，且独立进程常常没有可用凭据
- 统一返回体 `{status, artifacts[], qa{}, cost{}, next_actions[], agent_card}`，
  `qa` 带**阈值判定 + 下一步修复建议** ⇒ agent 能自主闭环重试
- 硬约束跑前定死，不许事后放宽：台词密度 4.0–6.0 字/秒、声音事件必须写「名词+动作+触感材质」

## Install

```json
{
  "mcpServers": {
    "zh-spoken-video-forge": {
      "command": "py",
      "args": ["-3", "<abs-path>/mcp/server.py"],
      "env": {"PYTHONUTF8": "1"}
    }
  }
}
```

Or run it directly: `py -3 mcp/server.py` (stdio) / `py -3 mcp/server.py --http 8848` (local http).

Requires Python 3.10+ and `pip install -r requirements.txt` (the `mcp` SDK).

Skill file for 20+ agents: [`SKILL.md`](SKILL.md) — copy it into your agent's skills directory
(Claude Code / Cursor / Codex CLI / Gemini CLI / GitHub Copilot / MiniMax Code …).

## Tools

| Tool | Purpose |
|---|---|
| `plan_spec` | ★ recommended entry: prompt template + hard constraints + output schema for the calling agent to write against |
| `validate_plan` | ★ judge: line density (4.0–6.0 chars/s), speakability, sound-event strength |
| `estimate_cost` | segmented cost + breakeven views (self-contained cost model) |
| `plan_shorts` | direct LLM generation — **channel disabled by default** (returns `not_available`) |
| `acceptance_criteria` | the full numeric acceptance bar (audio / lip-sync / video spec / delivery / compliance) |
| `compliance_precheck` | can-this-ship check: AI / fictional / marketing labels, 5 s on-screen label, authorization, plus text risks (fake persona, absolute claims, income promises) |
| `production_capacity` | production window & daily cap, with a derivation self-check |
| `capability_card` | capabilities, pricing shape, read/write boundary |
| `render_vertical`, `produce_vertical_short` | **not enabled in this version** (`status=not_enabled`) |

## Acceptance criteria (the part that matters)

| Group | Criterion | Threshold |
|---|---|---|
| Audio | level | raw mean ≥ −30 dB |
| Audio | speech band | 300–3400 Hz energy ratio ≥ 10% |
| Audio | true peak | ≤ −1 dBTP |
| Audio | event-sound writing | concrete noun + action + tactile material (nouns alone fail) |
| Lip-sync | envelope correlation (v4) | hard floor 0.41; compare **horizontally only** (absolute values drift with style) |
| Video | portrait spec | 768×1344 @ 24 fps |
| Video | frame rule | `n % 17 == 5`; the 15 s tier = 362 frames = 15.083333 s |
| Delivery | master | 10.000 s / 768×1360 / h264+aac / not silent / first frame anchored |
| Compliance | labels | AI-generated + fictional performance + marketing, plus a 5 s on-screen label |

Details and measurement provenance: [`docs/CRITERIA.md`](docs/CRITERIA.md).

## Configuration

Copy the shipped example and edit it:

```bash
cp config/paths.example.json config/paths.local.json
```

- `cost_params` — **backfill your own measured values** (the shipped ones are the author's line numbers).
- `capacity` — your production window and daily cap.
- `pricing` — your own price shape.
- `llm.enabled` — leave `false` unless you have a key in the env var named by `llm.api_key_env`.

## Tests

```bash
py -3 tests/smoke_test.py       # tool layer
py -3 tests/parity_test.py      # cost model self-consistency (口径对照)
py -3 tests/mcp_client_test.py  # real MCP stdio session: list + call tools
```

## Paid endpoint (x402) — the same bar, judged against *your* script

The MCP package above stays free and read-only. There is one pay-per-call endpoint that runs the
same numeric acceptance bar against a concrete script and returns pass/fail plus what to change.

| | |
|---|---|
| Endpoint | `POST https://agent.avatime.cn/v1/orders` |
| Price | $0.01 USDC per call, Circle USDC on Base mainnet |
| Signup | none — no account, no API key; the 402 challenge carries the payment terms |
| Payload | `{"sku":"judge_1","payload":{"lines":[{"text":"...","window_start":0,"window_end":2}]}}` |
| Free first | `GET /v1/acceptance_criteria` (the full criteria table), `GET /v1/pricing` |
| Machine-readable | `/openapi.json`, `/.well-known/x402` |

### Three tiers, one criteria set

| Endpoint | Price | What you get |
|---|---|---|
| `POST /v1/orders` | $0.01 | verdict (pass/fail) + one line per violation + compliance summary |
| `POST /v1/judge_plus` | $0.50 | the same verdict **plus executable edits**: how many characters to cut, how many seconds to extend, a rewrite template for weak sound events, rule id and fix for compliance hits |
| `POST /v1/release_pack` | $2.00 | pre-publish pre-flight: every acceptance criterion item by item (pass / fail / needs-artifact **with the measurement method**), delivery spec sheet, compliance label checklist, all remaining fixes |
| `POST /v1/judge_batch` | $0.50 | up to **50 scripts per call**: one verdict line each plus issue-type totals - the shape a content agent needs for a quality gate |
| `POST /v1/release_pack_multi` | $10.00 | up to **5 videos per call**, each with the full pre-publish checklist, delivery spec and compliance labels |

All three use the same thresholds as the free MCP package (`compat` density/timing, `compliance`
rules, `criteria` table) — the free layer and the paid layer never disagree. Anything that needs
the rendered file is reported as `needs_artifact` with how to measure it; nothing is claimed as
checked before it was checked.

Batch calls are priced per script with **no bulk discount** - one call, one settlement. The point of the batch endpoints is that a buyer can wire the gate into a pipeline: one request covers up to 50 scripts, so the buyer can actually check everything, and our settlement round-trips drop by the same factor.

Flow: call it without payment → get HTTP 402 + the x402 payment requirements → sign the EIP-3009
authorization with the buyer's wallet → retry with the `PAYMENT-SIGNATURE` header. The service
never holds keys; the buyer wallet does the paying.

Listed on [x402scan](https://www.x402scan.com), [402 Index](https://402index.io),
[x402dash](https://x402dash.com) and [Agent402](https://agent402.tools).

## License

MIT — see [LICENSE](LICENSE).
