---
name: zh-spoken-video-forge
description: 中文竖屏短视频（数字人口播 / 剧情短剧）的成本估算、生成规格、台词分镜自检、量化验收判据与内容合规预检。当任务涉及"写一条中文短视频脚本""做竖版口播/剧情分镜""算一条视频的成本/报价""短视频音轨或口型达标标准""这条视频能不能发/合规吗""本机视频产能够不够"时使用。只读免费版，不产出成片。
---

# 中文竖屏短视频工厂（只读免费版）

## 何时用这个技能

- 用户/上游 agent 要「做一条中文竖屏短视频」，需要**生成规格 + 自检过关的台词分镜**。
- 需要**判断一条视频值不值、卖多少钱**（分段成本 + 盈亏平衡播放量）。
- 需要**验收标准**（音轨电平 / 语音频段 / peak / 口型相关性 / 视频规格 / 合规标注）。
- 需要知道**产能**（夜间窗口、每日上限）。

## 怎么用（★ 推荐三步闭环）

```
① plan_spec(topic, duration_sec)   → 拿到生成规格（提示词模板 + 硬约束 + 输出 schema）
② 你（agent）自己写台词与分镜        → 服务不代写：省一份 LLM 成本，也无凭据依赖
③ validate_plan(lines, shots)      → 服务当裁判：密度/念得完/事件声强度
                                      status=ok 才算过；partial 按 violations 改稿重来
```

旁路工具：
- `estimate_cost` —— 先确认这条的量级与报价下限（做之前算，做完再算也行）。
- `acceptance_criteria` —— 对齐全量验收阈值。
- `compliance_precheck` —— 内容合规预检（**能不能发**）：AI/虚构演绎/营销信息三标签、片头 5 秒角标、
  形象与声音授权，加上虚假人设、绝对化用语、医疗功效、收益承诺等文案风险（12 条规则）。
- `production_capacity` —— 排期：夜间窗口、日上限。
- `plan_shorts` —— 本机 LLM 通道（**默认未启用**）；未启用时返回 `status=not_available`，
  明确指引改走 ①③，**不静默降级**。

## 工具

| 工具 | 输入 | 输出要点 |
|---|---|---|
| `plan_spec` | `topic`（必填）、`duration_sec?`、`tone?`、`style?` | `artifacts[0].spec{prompt_template, output_schema, hard_constraints, next_step}` |
| `validate_plan` | `lines[{text, window_start, window_end}]`、`shots[{index, soundscape, visual_prompt}]?` | `qa.density.rows[]`、`qa.density.violations[]`、`qa.event_sound.violations[]` |
| `estimate_cost` | `route?`、`waste_multiplier?`、`human_hours_per_video?` | `artifacts[0].estimate{segments[], total_cost_per_video, breakeven_views, data_complete}` |
| `plan_shorts` | `topic`、`duration_sec?` | 通道未启用 ⇒ `status=not_available` |
| `acceptance_criteria` | — | `artifacts[0].items[]`（14 条，含 `threshold`/`rule`/`credibility`/`source`）＋ `compliance_rules[]`（12 条） |
| `compliance_precheck` | `script`（必填）、`declarations?`（`ai_label`/`fictional_label`/`marketing_label`/`corner_overlay_sec`/`authorization`）、`channel?`、`category?` | `qa.pass`、`qa.violations[]`（含 `rule_id`/`severity`/`basis`/`credibility`/`fix`）、`qa.blockers` |
| `production_capacity` | — | `artifacts[0].snapshot{policy, in_production_window, queue}` |
| `capability_card` | — | 能力与定价边界 |

## 硬约束（生成时必须满足，否则是废片）

1. **台词密度 4.0–6.0 字/秒**，且单句估算时长 ≤ 时间窗（atempo 估算 0.85–1.30）。
2. **`overall_soundscape` 必须写「具体名词 + 动作 + 触感材质」**，例如
   `the crisp chip breaks with a loud crunchy snap`；只写名词（`wrapper sound`）⇒
   实测语音频段只有 2.27%–6.99%，达不到 10% 判据。
3. **画面提示词必须带【口型纪律】**：只让角色说当前这句，其余时间只做眼神/眉毛，收尾不留大段静默。
4. **竖版 768×1344 @ 24fps**；H3 帧数约束 `n % 17 == 5`，15s 档 = 362 帧 = 15.083333s。
5. **音色固定**：傲娇御姐 `Chinese (Mandarin)_Mature_Woman`（不可静默替换）。
6. **合规**：发布页三类标签（AI 生成 / 虚构演绎 / 营销信息）+ 片头 5 秒角标（角标在剪辑软件叠，不进生成画面）；
   数字人**不得演虚构人设**（不得用贫困/重病式苦情叙事当带货话术），发布前用 `compliance_precheck` 过一遍。

## 边界

- 本版**只读**：生产工具 `render_vertical` / `produce_vertical_short` 返回 `status=not_enabled`，不会静默失败。
- 产能窗口 = 每日 00:00–10:00，日上限 6 条。
- 成本口径：本机 GPU；未实测项显示 `cost=null` 且 `pending_measured` 非空（**不要**当已知值用）。
- 定价：只读免费；生产版按人工工时倒推报价（**具体金额不在公开面披露**）。
- 结算：Stripe 订阅为主，x402 按次付费为增量。

## 统一返回体

```json
{"status":"ok|partial|failed|not_available|not_enabled","artifacts":[],"qa":{},
 "cost":{"usd":0.0,"budget_cap":null,"billable":false},
 "next_actions":[{"tool":"...","why":"..."}],"agent_card":{...}}
```
