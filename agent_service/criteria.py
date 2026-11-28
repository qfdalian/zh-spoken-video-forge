# -*- coding: utf-8 -*-
"""agent_service · 验收判据表（agent 判"这条能不能交"的全量阈值）。

★ 每条判据都带来源文件与可信度标签（铁律 8：事实与推断分开写）。
★ 判据是量化阈值 ⇒ 生成端（提示词模板）必须同时约束达到该阈值所需的强度，
  否则会持续产出不达标品。
"""

CRITERIA = {
    "audio": {
        "level_mean_db_min": {
            "value": -30.0,
            "unit": "dB",
            "rule": "raw mean ≥ -30 dB",
            "credibility": "verified",
            "source": "docs/CRITERIA.md",
            "note": "★ 电平达标 ≠ 音轨可用，两条判据独立，不许互相冒充",
        },
        "speech_band_ratio_min": {
            "value": 0.10,
            "unit": "ratio",
            "rule": "300–3400Hz 频段能量占比 ≥ 10%",
            "credibility": "verified",
            "source": "docs/CRITERIA.md",
            "note": "★ 实测根因 = overall_soundscape 事件强度不足（非首帧）：124 帧 2.27%→11.91%、362 帧 3.06%→13.99%（只改声音事件一句）",
        },
        "peak_dbtp_max": {
            "value": -1.0,
            "unit": "dBTP",
            "rule": "真峰 ≤ -1 dBTP",
            "credibility": "verified",
            "source": "docs/CRITERIA.md",
            "note": "强事件声易让 peak 触顶 −0.0 dB ⇒ 需留 1 dB 余量",
        },
        "event_sound_writing_rule": {
            "value": "具体名词 + 动作 + 触感材质",
            "rule": "例：the crisp chip breaks with a loud crunchy snap（禁止只写 wrapper sound）",
            "credibility": "verified",
            "source": "docs/CRITERIA.md",
        },
    },
    "lipsync": {
        "metric": {
            "value": "envelope_correlation_v4",
            "rule": "音频 RMS 包络 × 嘴部活动度包络 的 Pearson 相关",
            "credibility": "verified",
            "source": "agent_service/criteria.py",
            "note": "★ 前两版阈值分类法已证伪（暗像素占比 / Otsu），不要复活",
        },
        "hard_floor": {
            "value": 0.41,
            "rule": "已知硬伤基线（本地开源栈实测上限 r=0.41）",
            "credibility": "verified",
            "source": "docs/CRITERIA.md",
            "note": "合格线建议 ≥ 2×基线 = 0.82（待横对照校准）",
        },
        "comparison_rule": {
            "value": "horizontal_only",
            "rule": "绝对值随画风漂移 ⇒ 只能横对照同一输入，禁止用绝对值下结论",
            "credibility": "verified",
            "source": "docs/CRITERIA.md",
        },
    },
    "video": {
        "portrait": {
            "value": "768x1344",
            "rule": "竖版 768p（H3 本机实测档）",
            "credibility": "verified",
            "source": "docs/CRITERIA.md",
        },
        "fps": {"value": 24, "credibility": "verified", "source": "config/paths.local.json"},
        "frames_rule": {
            "value": "n % 17 == 5",
            "rule": "H3 帧数约束（非 4n+1）；15s 档 = 362 帧",
            "credibility": "verified",
            "source": "docs/CRITERIA.md",
        },
        "duration_15s": {
            "value": 15.083333,
            "rule": "362 帧 / 24fps = 15.083333 s",
            "credibility": "verified",
            "source": "同上",
        },
        "gpu_seconds_per_video_second": {
            "value": 71.93,
            "unit": "GPU-s / 成片秒",
            "rule": "I2V 768×1344 / 15s 档实测区间 70.38–71.93，主口径取保守上限 71.93",
            "credibility": "verified",
            "source": "docs/CRITERIA.md",
            "note": "★ 耗时随长度超线性（帧数 ×2.92 ⇒ exec ×6.12）⇒ 不可按帧数线性外推",
        },
    },
    "delivery": {
        "duration_s": {"value": 10.0, "rule": "成片 10.000s / 768×1360 / h264+aac / 非静音 / 首帧锚定",
                       "credibility": "verified", "source": "scripts/mux_verify.py"},
        "compliance": {
            "value": ["含有AI生成内容", "含有虚构演绎内容", "含有营销信息"],
            "rule": "发布页三类标签 + 片头 5 秒显式角标（角标在剪映叠，不进生成画面）",
            "credibility": "verified",
            "source": "docs/CRITERIA.md",
        },
    },
}


def criteria_snapshot():
    """给 agent 的扁平判据清单（含阈值与来源），便于自行判断与闭环重试。"""
    out = []
    for group, items in CRITERIA.items():
        for key, spec in items.items():
            out.append({
                "group": group,
                "key": key,
                "threshold": spec.get("value"),
                "rule": spec.get("rule"),
                "credibility": spec.get("credibility", "verified"),
                "source": spec.get("source"),
                "note": spec.get("note"),
            })
    return out
