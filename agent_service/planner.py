# -*- coding: utf-8 -*-
"""agent_service · 台词分镜：规格 / 校验 /（可选）本机 LLM 生成。

★ 设计修正（2026-11-28 实施）：MCP 工具内部再调一次 LLM 是坏设计 ——
  ① 双份 LLM 成本与 token 膨胀；② 本机 `config.yaml` 里的 apiKey 是**占位符**（sk-xxx），
  真实凭证由 MCode 运行时注入，独立子进程调 LLM 必然 401（"token is required"）。
  ⇒ 改为**两段式、agent 原生**：
      plan_spec(topic, ...)      → 服务给出「生成规格 + 硬约束 + 判据 + 骨架」
      validate_plan(lines, shots) → 服务跑密度/事件声自检，返回 violations + 修复动作
  调用方 agent 自己写台词（它就是 LLM），服务只做**裁判**。
  ⇒ 免费、零凭证、零额外 LLM 成本，且闭环判据完全在本服务手里。

纪律：
  · 判据跑前定死，不许事后放宽；不达标如实报 fail 并给 next_actions。
  · 老板显式选定的通道失败时不静默降级。
"""
import json
import os
import re
import subprocess
import sys

from . import compat, config

TEMPLATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "templates", "plan_prompt.md")

DEFAULT_STYLE = "3D 仿真人 / 皮克斯风（角色固定形象，正对镜头）"

EVENT_WORDS = ("breaks", "crunch", "snap", "tear", "pop", "rustle", "squeak",
               "clink", "splash", "pour", "chomp", "crunchy", "shatter", "zip")


# ── 规格 ──────────────────────────────────────────────────────
def plan_spec(topic, duration_sec=10.0, tone="口语、像跟朋友吐槽，带钩子",
              style=DEFAULT_STYLE):
    """给调用方 agent 的生成规格（它据此自己写台词与分镜）。"""
    with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
        template = f.read()
    filled = (template.replace("{topic}", topic)
                     .replace("{duration_sec}", str(duration_sec))
                     .replace("{tone}", tone)
                     .replace("{style}", style))
    return {
        "topic": topic,
        "duration_sec": duration_sec,
        "tone": tone,
        "style": style,
        "prompt_template": filled,
        "output_schema": {
            "title": "string",
            "hook": "string",
            "lines": [{"text": "string", "window_start": "number", "window_end": "number"}],
            "shots": [{"index": "number", "window_start": "number", "window_end": "number",
                       "visual_prompt": "string（含【声音事件】【口型纪律】与 768x1344 24fps）",
                       "soundscape": "string（具体名词+动作+触感材质）",
                       "camera": "string"}],
            "cta": "string",
            "compliance_note": "string",
        },
        "hard_constraints": [
            "台词密度 4.0–6.0 字/秒",
            "单句估算时长 ≤ 时间窗（atempo 估算 0.85–1.30）",
            "overall_soundscape 必须写具体名词+动作+触感材质（禁止只写名词）",
            "画面提示词必须含【口型纪律】：只让角色说当前这句，其余只做眼神/眉毛",
            "竖版 768×1344 @ 24fps",
            "音色固定 傲娇御姐 Chinese (Mandarin)_Mature_Woman",
            "合规三类标签 + 片头 5 秒角标（角标在剪辑软件叠，不进生成画面）",
        ],
        "next_step": "写好后用 validate_plan 自检；status=partial 时按 violations 改稿重试",
    }


# ── 校验 ──────────────────────────────────────────────────────
def _load_variants():
    """口径来源：本地有迁移包 ⇒ 用 agent_service/compat.py 真源；否则用内置镜像。

    （本函数保留为薄封装，公开包里自动走 compat 的镜像实现。）
    """
    return compat


def validate_plan(lines, shots=None, duration_sec=10.0):
    """跑密度 + 事件声自检。返回 {pass, density:{rows, violations}, event_sound:{violations}}。"""
    v = _load_variants()
    rows = []
    bad = []
    for i, line in enumerate(lines or [], 1):
        text = (line or {}).get("text", "") if isinstance(line, dict) else str(line)
        start = float((line or {}).get("window_start", 0) or 0) if isinstance(line, dict) else 0.0
        end = float((line or {}).get("window_end", 0) or 0) if isinstance(line, dict) else 0.0
        win = end - start
        if win <= 0:
            win = float(duration_sec)
        chars = v.spoken_len(text)
        density = v.density(text, win)
        est = v.est_dur(text)
        atempo = est / win if win else 0.0
        ok = (4.0 <= density <= 6.0) and (0.85 <= atempo <= 1.30)
        rows.append({
            "line_index": i, "text": text, "spoken_chars": chars,
            "window_s": round(win, 2), "density_chars_per_s": round(density, 2),
            "est_speech_s": round(est, 2), "atempo_estimate": round(atempo, 2),
            "pass": ok,
        })
        if not ok:
            bad.append("第 %d 句密度 %.2f 字/秒 / atempo %.2f 超带（合格 4.0–6.0 / 0.85–1.30）"
                       % (i, density, atempo))

    weak = []
    for s in (shots or []):
        idx = s.get("index") if isinstance(s, dict) else "?"
        ss = "%s %s" % ((s or {}).get("soundscape", "") if isinstance(s, dict) else "",
                        (s or {}).get("visual_prompt", "") if isinstance(s, dict) else "")
        if not re.search(r"\b(%s)\b" % "|".join(EVENT_WORDS), ss, re.I):
            weak.append("镜头 %s 的声音事件缺『具体名词+动作+触感材质』" % idx)
    return {
        "pass": (not bad) and (not weak),
        "density": {"rows": rows, "violations": bad,
                    "rule": "密度 4.0–6.0 字/秒；atempo 估算 0.85–1.30",
                    "credibility": "verified（口径取自 agent_service/compat.py）"},
        "event_sound": {"violations": weak,
                        "rule": "overall_soundscape 必须写具体名词+动作+触感材质",
                        "credibility": "verified（实测：事件强度不足 ⇒ 语音频段仅 2.27%–6.99% 不达标）"},
    }


# ── 可选：本机 LLM 通道（默认关闭）─────────────────────────────
def llm_enabled():
    """本机 LLM 通道是否可用：配置里显式开启 **且** 对应环境变量存在。"""
    if not config.cfg("llm", "enabled", default=False):
        return False
    key_env = config.cfg("llm", "api_key_env")
    return bool(key_env and os.environ.get(key_env))


def _load_template():
    with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
        return f.read()


def _call_llm(prompt):
    launcher, args = config.llm_command(prompt)
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"          # ★ Windows 下否则读 config.yaml 撞 GBK 解码错误
    cmd = [launcher] + args + ["--json",
                               "--timeout", str(config.cfg("llm", "timeout_s", default=300))]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          env=env, timeout=(config.cfg("llm", "timeout_s", default=300) + 60))
    if proc.returncode != 0:
        raise RuntimeError("llm-call 失败（exit=%s）：%s" % (proc.returncode,
                                                 (proc.stderr or "").strip()[:500]))
    payload = json.loads(proc.stdout)
    return payload.get("response", "")


def _extract_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text.strip())
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise RuntimeError("模型输出里找不到 JSON 对象：%s" % text[:300])
    return json.loads(text[start:end + 1])


def plan_shorts(topic, duration_sec=10.0, tone="口语、像跟朋友吐槽，带钩子",
                style=DEFAULT_STYLE, max_attempts=2):
    """本机 LLM 生成（通道默认关闭）。

    通道关闭时返回 {"ok": False, "status": "not_available"}，
    并明确指引改用 plan_spec + validate_plan —— **不静默降级、不假装成功**。
    """
    if not llm_enabled():
        return {
            "ok": False,
            "status": "not_available",
            "reason": "本机 LLM 通道未启用（config.yaml 的 apiKey 是占位符，独立进程无法认证）",
            "fallback": "plan_spec + validate_plan（推荐：调用方 agent 自己写，服务只做裁判）",
            "model": None,
        }
    template = _load_template()
    prompt = (template.replace("{topic}", topic)
                        .replace("{duration_sec}", str(duration_sec))
                        .replace("{tone}", tone)
                        .replace("{style}", style))
    attempts = []
    plan = None
    qa = None
    for attempt in range(1, max_attempts + 1):
        try:
            plan = _extract_json(_call_llm(prompt))
        except Exception as e:
            attempts.append({"attempt": attempt, "error": str(e)})
            break
        qa = validate_plan(plan.get("lines", []), plan.get("shots", []), duration_sec)
        attempts.append({"attempt": attempt, "pass": qa["pass"]})
        if qa["pass"]:
            break
        if attempt < max_attempts:
            prompt = (template.replace("{topic}", topic)
                             .replace("{duration_sec}", str(duration_sec))
                             .replace("{tone}", tone).replace("{style}", style)
                      + "\n\n【上一版自检未通过，请修正后重出】\n"
                      + "\n".join(qa["density"]["violations"] + qa["event_sound"]["violations"]))
    if plan is None:
        return {"ok": False, "status": "failed", "attempts": attempts,
                "model": config.cfg("llm", "model")}
    return {"ok": True, "status": "ok" if qa["pass"] else "partial",
            "plan": plan, "qa": qa, "attempts": attempts,
            "model": config.cfg("llm", "model"),
            "voice": {"voice_id": "Chinese (Mandarin)_Mature_Woman", "label": "傲娇御姐",
                      "credibility": "verified（11-23 老板拍板）"}}
