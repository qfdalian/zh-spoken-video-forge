# 传播文案包 · zh-spoken-video-forge

> 目标：**让 agent 找到它**（不是让人点赞）。所以每条文案的 CTA 都是**装它**，不是关注我。
> 用法：每条文案 = 一个渠道，**逐条改写**，不要把同一段复制到所有站（各站规则不同，同质文案会被判 spam）。
> 每条都带：钩子 → 一条硬数字 → 装法 → 去哪看。

---

## 0. 统一 CTA 片段（每条文案末尾拼这一段）

```
Install (stdio MCP, no API key, no GPU):
  git clone https://github.com/qfdalian/zh-spoken-video-forge
  # then point your MCP client at mcp/server.py
  # {"mcpServers":{"zh-spoken-video-forge":{"command":"py","args":["-3","<path>/mcp/server.py"],"env":{"PYTHONUTF8":"1"}}}}
Skill file (works in 20+ agents): SKILL.md in the same repo
Read-only, free, MIT. Production tools return status=not_enabled — honest, not silent.
```

**中文版 CTA**

```
安装（stdio MCP，不需要密钥、不吃 GPU）：
  git clone https://github.com/qfdalian/zh-spoken-video-forge
  把你的 MCP 客户端指向 mcp/server.py 即可
技能说明书（20+ agent 通用）：同仓库 SKILL.md
只读、免费、MIT。生产工具会返回 status=not_enabled —— 诚实，不静默失败。
```

---

## 1. X / Twitter

### 1.1 单条（首发）

```
We turned our Chinese vertical short-video pipeline into an MCP skill for AI agents.

It doesn't write the script — your agent does. The service keeps the bar:
· line density 4.0–6.0 chars/s
· speech-band ratio ≥ 10% (300–3400 Hz)
· true peak ≤ −1 dBTP
· portrait 768×1344 @ 24fps

One measurement from our line: changing ONLY the soundscape line moved the
speech-band ratio 2.27% → 11.91% (124 frames) and 3.06% → 13.99% (362 frames).

Read-only, free, no API key. github.com/qfdalian/zh-spoken-video-forge
```

### 1.2 线程（6 条，按顺序发）

```
1/6 Most "AI video" tools make the agent write a prompt and hope. This one makes
the agent write the script, then acts as the judge: it returns pass/fail with
the exact threshold and what to fix.

2/6 The thresholds are the product. Line density 4.0–6.0 chars/s (Chinese
speech). Speech-band ratio ≥ 10%. True peak ≤ −1 dBTP. Portrait 768×1344 @ 24fps.
Each one carries where the number came from.

3/6 The hardest one is the audio. Our single-variable experiment: change ONLY the
soundscape description → speech-band ratio 2.27%→11.91% (124 frames) and
3.06%→13.99% (362 frames). "wrapper sound" never gets there. "the crisp chip
breaks with a loud crunchy snap" does.

4/6 Why the service doesn't call an LLM itself: it would double your token cost,
and most processes can't even authenticate (API keys in agent configs are often
placeholders). So: service = spec + judge, your agent = writer.

5/6 Every response is one shape, so an agent can loop on it:
{status, artifacts[], qa{threshold + how to fix}, cost{budget_cap}, next_actions[]}
Never a silent failure — unimplemented tools return status=not_enabled.

6/6 Free, read-only, MIT. No GPU, no account, no API key.
github.com/qfdalian/zh-spoken-video-forge
```

### 1.3 Bio 改写

```
agent-facing tools · Chinese short-video pipeline (MCP) · thresholds>prompts · MIT
```

---

## 2. Reddit（**每个版的角度不同**，别复制）

### 2.1 r/MCP（偏协议/工程）

标题：`[MCP] I made a server that judges your short-video script instead of writing it`

正文要点：
- 它解决什么：agent 写脚本常常"念不完"或"音轨不达标"，工具不告诉你差多少。
- 怎么做：`plan_spec` 出规格 → 调用方 agent 写 → `validate_plan` 判卷。
- 为什么不让工具调 LLM：双份 token + 很多部署根本拿不到可用 key（配置里是占位符）。
- 边界：只读免费，生产工具 `not_enabled`。
- 结尾：欢迎提 issue，尤其想要哪些阈值。

### 2.2 r/ClaudeAI（偏 Claude Code 用法）

标题：`SKILL.md + one MCP tool = my Claude Code writes Chinese short-video scripts that actually pass QA`

正文要点：贴 MCP 配置片段、贴 SKILL.md 用法、贴一条真实调用输出（`status=partial` + violations + next_actions）。

### 2.3 r/LocalLLaMA（偏自建/本地）

标题：`Ran my own GPU pipeline's thresholds through an MCP server so any agent can self-check`

正文要点：本机 GPU 出片（成本口径 vs 外部 API 按秒计费差 2.3 倍）、判据表来自实测、工具跑在你自己机器上。

### 2.4 r/AI_Agents（偏多 agent 协作）

标题：`The pattern I'd argue for: tools that judge, not tools that generate`

正文要点：为什么"服务出题、agent 写、服务判卷"比"工具直出"更省、更可移植；统一返回体让 agent 能自主重试。

> 各站提醒：先看当日 sidebar 规则；别同一文案连发；带一点真实输出/真实数字，别纯广告。

---

## 3. Hacker News（Show HN）

标题：`Show HN: zh-spoken-video-forge — an MCP server that judges AI-written Chinese short-video scripts`

正文（技术向，别写营销词）：

```
An agent can write a Chinese short-video script in one shot, and it will still be
unusable more often than not: the line won't fit the time window (needs 4.0–6.0
Chinese chars/sec), or the audio won't clear a speech-band threshold, or the
frame count violates the generator's n % 17 == 5 rule.

This MCP server is the judge, not the writer:

  plan_spec(topic)      -> prompt template + hard constraints + output schema
  (your agent writes)  -> the script and storyboard
  validate_plan(lines, shots) -> pass/fail + threshold + concrete fix
  estimate_cost(...)   -> segmented cost + breakeven views
  acceptance_criteria()-> the full numeric bar, with provenance

Two design notes that may be more interesting than the tool:

1. It doesn't call an LLM internally. That would double token cost, and in most
   deployments the API key in the agent's own config is a placeholder that only
   the host runtime can resolve — so a subprocess call just gets HTTP 401.
   Spec + judge keeps it credential-free and portable.

2. Every response has the same shape, with qa carrying threshold verdicts and
   next_actions describing the repair, so the calling agent can retry on its own.
   Unimplemented tools return status=not_enabled rather than pretending.

The thresholds come from our own GPU production line, e.g. a single-variable
experiment where changing only the soundscape description moved the speech-band
ratio from 2.27% to 11.91% (124 frames) and 3.06% to 13.99% (362 frames).

Read-only, free, MIT: github.com/qfdalian/zh-spoken-video-forge
```

---

## 4. Discord / Slack 社区（短文，一段话）

```
📦 zh-spoken-video-forge — an MCP skill for Chinese vertical short-video.

Your agent writes the script; this service keeps the bar (line density 4.0–6.0
chars/s, speech-band ratio ≥ 10%, true peak ≤ −1 dBTP, portrait 768×1344 @ 24fps)
and hands back pass/fail + the exact fix. Read-only, free, no API key, no GPU.
github.com/qfdalian/zh-spoken-video-forge
```

---

## 5. 中文渠道

### 5.1 V2EX（技术向，标题短）

标题：`分享一个给 AI agent 用的中文竖屏短视频 MCP 工具（只读免费）`

正文：中文竖屏短视频的坑（念不完、音轨不达标、帧数规则）→ 我把这套验收阈值做成了 MCP 工具：
服务出规格、agent 写、服务判卷。附仓库链接与配置片段。附一句：生产工具目前返回 not_enabled，等订阅版。

### 5.2 掘金 / CSDN / 开源中国（技术长文，标题带钩子）

标题：`我把中文短视频产线的验收阈值做成了 MCP：让 AI agent 自己写脚本、自己判卷`

正文骨架：
1. 痛点：agent 一次成稿的失败率高，且失败原因不可见；
2. 阈值表（音轨 / 口型 / 视频规格 / 合规）——每条带来源；
3. 最有说服力的一组实验：**只改声音事件描述** ⇒ 语音频段 2.27%→11.91% / 3.06%→13.99%；
4. 设计取舍：为什么工具不调 LLM（双份成本 + 凭据不可用）；
5. 统一返回体与 agent 闭环重试；
6. 安装与自检脚本；
7. 后续：生产版（成片）+ x402 按次付费。

### 5.3 知乎（讲决策，适合长文）

标题：`为什么我给 AI agent 的短视频工具只"判卷"不"写作"？`

正文：讲双份成本、凭据边界、判据才是资产、agent 友好返回体设计。

### 5.4 小红书（轻、短、有图）

标题：`给 AI agent 做了个中文短视频工具，它会挑刺`

正文（配一张工具输出截图：status=partial + violations + next_actions）：
```
做了个 MCP 工具给 AI agent 用：它不写脚本，只挑刺。
台词念不完？音轨不达标？帧数不对？都会告诉你差多少、怎么改。
判据全是数值：4.0–6.0 字/秒、语音频段 ≥10%、真峰 ≤−1 dBTP、竖版 768×1344。
免费、只读、不用密钥。GitHub 搜 zh-spoken-video-forge
```

### 5.5 微信群 / 朋友圈

```
给 AI agent 做了个中文竖屏短视频工具（只读免费，MCP）：
它不替 agent 写脚本，只当裁判——台词念不念得完、音轨达不达标、帧数合不合规，
都按数值判并告诉它怎么改。只读、免费、不用密钥、不要 GPU。
https://github.com/qfdalian/zh-spoken-video-forge
```

### 5.6 公众号 / 博客（长文，SEO 友好）

标题：`中文竖屏短视频的验收阈值表（可直接给 AI agent 用）`
结构：痛点 → 阈值表 → 实验证据 → 工具形态 → 安装 → 局限与免责。

---

## 6. 落地页短文（GitHub README 顶部或独立页）

```
zh-spoken-video-forge — the acceptance layer for Chinese vertical short-video, for AI agents.

Most agents can write a Chinese short-video script. Fewer can tell you the line
won't fit the window, that the speech band is 3% when it needs 10%, or that the
frame count breaks the generator's rule. This is that layer: thresholds, verdicts,
and concrete fixes — as a free, read-only MCP server with no API key and no GPU.
```

---

## 7. 发帖顺序（按"每条渠道的受众不同"排，不是按热度排）

| 顺序 | 渠道 | 为什么放这个位置 | 观察指标 |
|---|---|---|---|
| 1 | Hacker News Show HN | 技术反馈最硬，能直接引出"阈值/口径"讨论 | HN 评论里的阈值质疑与改进建议 |
| 2 | r/MCP | 受众最对口（都在做 MCP），但要贴真实输出 | 评论数 + 是否有别人提 PR |
| 3 | X 单条 + 线程 | 传播面最大，链接点击 | 链接点击（需带 utm 或看 referrer） |
| 4 | r/ClaudeAI | 偏使用场景，转化最好 | 是否有"我装了"回帖 |
| 5 | V2EX / 掘金 | 中文技术圈 | 评论与 GitHub star 增量 |
| 6 | 小红书 / 微信群 | 中文泛技术人群 | star 增量（弱） |
| 7 | r/LocalLLaMA / r/AI_Agents | 细分角度，避免同质 | 每站一次，不重复 |

★ 每站**只发一次**，不同站**用不同角度**；被删帖说明角度违规，改角度再发。

---

## 8. 追踪与复盘（每周一次，30 秒）

```bash
py -3 scripts/metrics.py          # 采快照（npm 下载 / GitHub / registry / 目录站）
py -3 scripts/metrics.py --report # 只读历史快照，打印增量与判定
```

判定标准：
- 7 天内**安装/调用 > 20 次** ⇒ 有人在用 ⇒ 继续铺目录，准备开订阅版；
- 14 天内目录站有**自然增长** ⇒ 值得铺满目录 + 开订阅版；
- **调用量为 0 通常不是没需求，而是 agent 找不到它** ⇒ 先把 registry + 目录铺满，再谈涨价。

---

## 9. 不要做的事

- ❌ 不要把同一段文案复制到所有站（各站规则不同，同质文案会被判 spam）。
- ❌ 不要写"已有 1000 下载"这类没发生的事——观测数据以 `metrics.py` 快照为准。
- ❌ 不要把 `not_enabled` 的生产工具说成"马上就能出片"。
- ❌ 不要在推广文里承诺具体画质/转化率（我们只卖判据与估价，不承诺成片效果）。
- ❌ 不要把内部成本结构（单条人工成本、机器配置）写进推广文案——那是商业机密；只讲阈值与方法。
  （★ 已在 `docs/CRITERIA.md` 与配置分层里做了脱敏，推广文案请照此口径。）
- ⚠️ 若你自己也用 AI 生成推广素材，按国内平台规则标注"AI 辅助生成"。

---

## 10. 一页速查（贴到你的发稿备忘里）

| 渠道 | 角度 | 必带 | 禁止 |
|---|---|---|---|
| HN | 技术 + 一次实验 | 阈值表、401 那个坑 | 营销词 |
| r/MCP | 工程模式 | 真实工具输出 | 复制粘贴同一帖 |
| r/ClaudeAI | 用法 | MCP 配置片段 | 贴长篇 |
| X | 一条硬数字 | 2.27%→11.91% | 超过 280 字 |
| V2EX/掘金 | 中文踩坑 | 阈值表 + 安装 | 谈钱 |
| 小红书 | 一张输出截图 | 挑刺的感觉 | 术语堆砌 |
