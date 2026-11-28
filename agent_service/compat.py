# -*- coding: utf-8 -*-
"""agent_service · 口径兼容层（中文口播密度/停顿口径）。

★ 为什么要这一层：
  本地安装时，密度/停顿口径以迁移包 `agent_service/compat.py` 为唯一真源；
  但公开发布的包必须**自包含**（不能引用任何本机绝对路径）。
  ⇒ 规则：本地有迁移包 ⇒ 用真源；没有 ⇒ 用本文件内的**镜像口径**（常量与真源一致）。

  镜像来源：agent_service/compat.py（2026-11-27 版）—— NORMAL_SPEED=5.5、PAUSE 表、密度带 4.0–6.0。
  改口径时**两边都要改**，并跑 `tests/parity_test.py` 校验（真源 vs 镜像）。
"""
import os
import re
import sys

from . import config

# ── 镜像口径常量（与 agent_service/compat.py 逐字一致）────────────────
NORMAL_SPEED = 5.5
PAUSE = {"，": 0.2, "、": 0.2, "；": 0.2, "：": 0.2,
         "。": 0.3, "？": 0.3, "！": 0.3, "…": 0.3, "—": 0.4}
DENSITY_MIN, DENSITY_MAX = 4.0, 6.0
ATEMPO_MIN, ATEMPO_MAX = 0.85, 1.30
_PUNCT = r"[，、；：。？！…—\s「」『』《》（）()]"

_PIPELINE = None
_PIPELINE_TRIED = False


# ── 镜像实现 ──────────────────────────────────────────────────
def _mirror_spoken_len(s):
    s = re.sub(r"[0-9]+", lambda m: "0" * len(m.group()), s)
    s = re.sub(r"[A-Za-z]+", lambda m: "0" * len(m.group()), s)
    return len(re.sub(_PUNCT, "", s))


def _mirror_pause_sum(s):
    return sum(PAUSE.get(c, 0.0) for c in s)


def _mirror_est_dur(s):
    return _mirror_spoken_len(s) / NORMAL_SPEED + _mirror_pause_sum(s)


def _mirror_density(s, window):
    return _mirror_spoken_len(s) / float(window)


# ── 真源加载 ──────────────────────────────────────────────────
def _pipeline_variants():
    global _PIPELINE, _PIPELINE_TRIED
    if _PIPELINE_TRIED:
        return _PIPELINE
    _PIPELINE_TRIED = True
    root = config.cfg("paths", "pipeline_root")
    if not root:
        return None
    scripts_dir = os.path.join(root, "scripts")
    if not os.path.isfile(os.path.join(scripts_dir, "variants.py")):
        return None
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    try:
        import variants  # noqa: E402
        _PIPELINE = variants
    except Exception:
        _PIPELINE = None
    return _PIPELINE


def _delegate(name, *args):
    v = _pipeline_variants()
    if v is None:
        return None
    fn = getattr(v, name, None)
    return fn(*args) if fn else None


# ── 对外口径函数（真源优先，缺失则镜像）──────────────────────
def spoken_len(s):
    r = _delegate("spoken_len", s)
    return r if r is not None else _mirror_spoken_len(s)


def pause_sum(s):
    r = _delegate("pause_sum", s)
    return r if r is not None else _mirror_pause_sum(s)


def est_dur(s):
    r = _delegate("est_dur", s)
    return r if r is not None else _mirror_est_dur(s)


def density(s, window):
    r = _delegate("density", s, window)
    return r if r is not None else _mirror_density(s, window)


def density_band():
    return (DENSITY_MIN, DENSITY_MAX)


def atempo_band():
    return (ATEMPO_MIN, ATEMPO_MAX)


def source():
    v = _pipeline_variants()
    if v is not None:
        return "pipeline:agent_service/compat.py（产线真源）"
    return "builtin:agent_service/compat.py（内置镜像口径）"


def selfcheck():
    """口径自检：镜像实现与真源（如有）逐项一致。"""
    v = _pipeline_variants()
    if v is None:
        return {"source": source(), "compared": False, "ok": True,
                "note": "无迁移包（公开安装场景），使用内置镜像口径"}
    samples = ["我妈问我中午吃什么，我没敢答。", "abc 123 数字", "一句没有标点",
               "这个包装袋撕开的时候发出很响的脆声", ""]
    checks = {
        "spoken_len": all(_mirror_spoken_len(t) == v.spoken_len(t) for t in samples),
        "pause_sum": all(abs(_mirror_pause_sum(t) - v.pause_sum(t)) < 1e-9 for t in samples),
        "est_dur": all(abs(_mirror_est_dur(t) - v.est_dur(t)) < 1e-9 for t in samples),
        "density": all(abs(_mirror_density(t, 2.0) - v.density(t, 2.0)) < 1e-9 for t in samples),
        "normal_speed": NORMAL_SPEED == v.NORMAL_SPEED,
        "pause_table": PAUSE == v.PAUSE,
    }
    return {"source": source(), "compared": True, "ok": all(checks.values()),
            "checks": checks}
