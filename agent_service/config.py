# -*- coding: utf-8 -*-
"""agent_service · 配置加载（路径唯一来源 = config/paths.local.json）。

纪律（沿用本项目的产线代码库 AGENTS.md）：
  · 不在代码里写死绝对路径，路径一律走本模块。
  · 实测项留空不许自动填；派生数字带可信度标签。
"""
import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # agent_service/
CONFIG_FILE = os.path.join(BASE_DIR, "config", "paths.local.json")
# 公开安装场景没有 paths.local.json ⇒ 回退到随包发布的示例配置
CONFIG_FILE_FALLBACK = os.path.join(BASE_DIR, "config", "paths.example.json")


def _load_config_file():
    path = CONFIG_FILE if os.path.isfile(CONFIG_FILE) else CONFIG_FILE_FALLBACK
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f), path


CFG, CONFIG_PATH = _load_config_file()


def cfg(*keys, default=None):
    """cfg("paths", "pipeline_root") -> 值。"""
    node = CFG
    for k in keys:
        if not isinstance(node, dict) or k not in node:
            return default
        node = node[k]
    return node


def pipeline_root():
    return cfg("paths", "pipeline_root")


def pipeline_scripts_dir():
    return os.path.join(pipeline_root(), "scripts")


def llm_command(prompt, system=None):
    """返回 (launcher, [args...])：调用 builtin llm-call 脚本。

    ★ Windows 注意：必须带 PYTHONUTF8=1，否则 llm_call.py 读 config.yaml
      会撞 GBK 解码错误（详见本机 FAQ）。
    """
    launcher = cfg("paths", "python_launcher", default="py")
    args = list(cfg("paths", "python_args", default=["-3"]))
    args.append(cfg("paths", "llm_call_script"))
    args += ["--model", cfg("llm", "model"), "--prompt", prompt]
    if system:
        args += ["--system", system]
    args += ["--max-tokens", str(cfg("llm", "max_tokens", default=3000)),
             "--temperature", str(cfg("llm", "temperature", default=0.3))]
    return launcher, args


CREDIBILITY = {
    "verified": "本机实测 / 厂商官方一手",
    "anchored": "行业媒体口径（方向可信，个案有水分）",
    "assumed": "待实测 / 待核验",
}
