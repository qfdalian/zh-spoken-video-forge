# 上架手册 · 发布到各个 agent 目录 / 市场

本包是**免费只读版**，目标不是立刻赚钱，而是**让 agent 能发现并调用** ⇒
先铺免费曝光层，再开订阅层。本文件列出每个渠道的**确切命令**与**阻塞点**。

> 状态标记：✅ 已完成 / 🔑 需要你的账号 / 🧱 需要交互登录 / ⏳ 待做

---

## 0. 已完成

| 渠道 | 状态 | 备注 |
|---|---|---|
| **GitHub 公开仓库** | ✅ | `https://github.com/qfdalian/zh-spoken-video-forge`（PUBLIC，topics: mcp / model-context-protocol / agent / agent-skills / short-video / chinese / tts / video-generation） |
| 仓库内发现文件 | ✅ | `discovery/{llms.txt, llms-full.txt, agent-card.json, openapi.json}` + `SKILL.md` + `server.json` |
| 仓库内自检 | ✅ | `tests/smoke_test.py`（工具层）、`tests/parity_test.py`（口径对照）、`tests/mcp_client_test.py`（真实 MCP 会话） |

---

## 1. 官方 MCP Registry（**最重要的一条** ⇒ agent 自动发现）

Registry 只存元数据，**不托管代码**；要上架必须让 registry 能验证你的制品。
本包是 **stdio / Python** ⇒ 走 **PyPI** 或 **npm** 均可。

### 1.1 先发包（npm 路线，CLI 最顺）

```bash
npm publish --access public          # 需要 npm 账号（🔑）
```

- `package.json` 已带好 `mcpName: io.github.qfdalian/zh-spoken-video-forge`，
  必须与 `server.json` 的 `name` **逐字一致**（registry 会抓包核对）。
- `bin` 指向 `mcp/server.py`，**需要在 `mcp/server.py` 顶部加 shebang**（见 §1.4）。

### 1.2 装官方 CLI 并登录

```bash
npm i -g mcp-publisher               # 或 brew install mcp-publisher
mcp-publisher login github --registry=https://registry.modelcontextprotocol.io   # 🧱 设备流，需浏览器确认
```

GitHub 登录 ⇒ 命名空间自动获得 `io.github.<你的账号>/<server>`。

### 1.3 校验并发布

```bash
mcp-publisher validate server.json
mcp-publisher publish server.json
```

### 1.4 发布前必须处理的两件事

1. **shebang**：`mcp/server.py` 首行加 `#!/usr/bin/env python3`（否则 npm 的 bin 不可执行）。
2. **依赖**：registry 校验时会真的去装包 ⇒ `package.json` 的 `dependencies` 需含 `mcp`（PyPI 路线则写 `requirements.txt`）。

### 1.5 回读验证（**别只看 CLI 退出码**）

```bash
curl --fail --silent --show-error --max-time 60 \
 'https://registry.modelcontextprotocol.io/v0.1/servers/io.github.qfdalian%2Fzh-spoken-video-forge/versions/0.1.0'
```

- 发布后的版本**不可修改** ⇒ 改任何元数据都要发新版本号。
- 首次回读可能要 30–60 秒（索引有延迟）；**超时只重读，不要重复 publish**。

---

## 2. Smithery（免费曝光 + 一键安装）

```bash
npx @smithery/cli publish            # 🧱 首次需 smithery login（浏览器）
```

Smithery 会读仓库里的 `server.json` 与 `package.json`，并提供 `smithery install <pkg>` 一键安装。
Smithery **不向开发者付费**，作用是"让 agent 更容易发现"。

## 3. Glama

- 用 GitHub 账号登录后提交仓库 URL（OAuth）⇒ 上架后可用 `glama.ai/mcp/servers/...` 访问。
- 不付费，作用是曝光与安全扫描徽章。

## 4. PulseMCP

- 提交表单：<https://www.pulsemcp.com/submit>（附仓库 URL + 一句话描述 + `server.json`）。
- 不付费，作用是**在 AI 搜索引擎里能被搜到**（它的站被大量 agent / 检索工具抓取）。

## 5. mcp.so

- 提交表单：<https://mcp.so/submit>。体量最大的目录之一，纯曝光。

## 6. Anthropic Skills Marketplace（人买，但能带流量）

- 提交要求：公开 GitHub 仓库 + 清单文件；付费技能需人工审核，平台抽成 **15%**。
- 本包目前是**免费**（只读工具），先上架免费版换量；订阅版再考虑定价上架。

## 7. Agensi（SKILL.md 专门市场，可卖钱）

- 上架 `SKILL.md` 作为一次性技能（$9–15 区间），创作者分成 **70%**。
- 定位：**冷启动现金流 + 引流**，不是 agent 友好主渠道。

## 8. 国内渠道

- MiniMax Code 插件市场 / `MiniMax-Code-MiniApps` 开源仓库 PR。
  ⚠️ **未找到公开的开发者分成规则** ⇒ 按「纯曝光渠道」对待，不计入收入模型。

---

## 9. 传播文案（换量用）

**中文（朋友圈 / 群 / 星球）**

> 给 AI agent 用的中文竖屏短视频能力包：先算成本、再出生成规格、最后判卷。
> 台词密度 4.0–6.0 字/秒、声音事件必须写「名词+动作+触感材质」、竖版 768×1344 的验收阈值，
> 全部写进了工具描述里，agent 调一次就知道能不能交。
> 免费、只读、不吃 GPU、不用密钥。
> `npx -y zh-spoken-video-forge` 或直接看 README 的 MCP 配置片段。

**English (X / Reddit / HN)**

> I packaged our Chinese vertical short-video pipeline into an MCP skill for agents:
> cost estimate, plan spec, and an acceptance-criteria judge (line density, speech-band ratio, true peak).
> The service doesn't write the script — the calling agent does; the service keeps the bar.
> Read-only, free, no GPU, no API key. Repo: github.com/qfdalian/zh-spoken-video-forge

---

## 10. 上架后的观测指标（换量的判定标准）

| 指标 | 怎么取 | 判定 |
|---|---|---|
| 被 agent 调用量 | 本地 MCP 服务端计数（调用后落盘计数） | 7 天内 > 20 次 ⇒ 有人在用 |
| 目录曝光 | 各目录的 star / install / view | 14 天内有任何自然增长 ⇒ 值得继续铺 |
| 评价 | Smithery / Glama / PulseMCP 的评分与评论 | ≥ 4.0 才考虑开订阅版 |

★ **调用量为 0 的原因通常不是"没需求"，而是"agent 找不到它"** ⇒
先加目录（§2–§5），再考虑涨价。

---

## 11. 订阅版开通清单（等免费版有量之后）

1. `render_vertical` / `produce_vertical_short` 接真实产线（ComfyUI / TTS / mux / 口型校验）。
2. `qa` 字段接**真实实测值**（电平 / 语音频段 / peak / 口型 r），不是估算。
3. Stripe 订阅 + license key 鉴权（`budget_cap` 语义与之对齐）。
4. 定价用**成本倒推**：本线单条成本里人工是主要成本项 ⇒ 报价按"人工降到 0.3h/条"算，不是按 GPU 成本算。（具体金额属内部口径，不在公开仓库披露）
5. x402 按次付费作为增量轨（agent 自主付费、无需账号）。
