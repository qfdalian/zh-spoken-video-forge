# -*- coding: utf-8 -*-
"""agent_service · 内容合规预检（compliance_precheck 的规则与实现）。

定位：与 ``validate_plan``（技术验收：密度 / 念得完 / 事件声）**不重叠**。
validate_plan 管"这条片子技术上合不合格"，compliance_precheck 管"这条片子**能不能发**"。

三类检查：
  A. 声明类（调用方必须显式传入，缺项即视为未做）：
     AI 生成 / 虚构演绎 / 营销信息 三标签 + 片头 5 秒角标 + 形象与声音授权。
  B. 文案扫描类（对台词正文做规则匹配）：
     虚假人设（"帮扶/贫困/重病"式人设）、绝对化用语、医疗功效宣称、
     收益承诺、榜单与背书暗示、无来源数据。
  C. 结构类（台词级）：台词是否自称"真人亲述"式第一人称体验（与数字人身份冲突）。

★ 纪律：
  · 每条规则带 id / 严重度 / 依据 / 修复建议 ⇒ agent 拿到就能改。
  · **规则型检查不是法律意见**，返回体显式声明。
  · 依据来源标可信度：anchored=官方公告当日读数；assumed=通行规则/经验判断（未直读原文）。
"""
import re

# ── 规则表 ───────────────────────────────────────────────────────
# severity: blocker（平台侧高概率拒审/限流/关号）｜ warn（风险提示，需人工确认）
RULES = [
    {
        "id": "C-01",
        "category": "ai_disclosure",
        "severity": "blocker",
        "desc": "AI 生成内容必须挂「AI 生成」标签",
        "basis": "《生成式人工智能服务管理暂行办法》要求标识 AI 生成内容；平台侧普遍要求显式标签",
        "credibility": "assumed",
        "check": "declaration",
        "field": "ai_label",
        "fix": "发布页勾选「AI 生成」标签；标签要落在观众看得见的位置",
    },
    {
        "id": "C-02",
        "category": "ai_disclosure",
        "severity": "blocker",
        "desc": "数字人/虚拟演绎必须挂「虚构演绎」标签",
        "basis": "平台对虚拟人演绎内容的标识要求",
        "credibility": "assumed",
        "check": "declaration",
        "field": "fictional_label",
        "fix": "发布页勾选「虚构演绎」标签",
    },
    {
        "id": "C-03",
        "category": "marketing_disclosure",
        "severity": "blocker",
        "desc": "带货/营销内容必须挂「营销信息」标签",
        "basis": "平台对商业推广内容的标识要求",
        "credibility": "assumed",
        "check": "declaration",
        "field": "marketing_label",
        "fix": "发布页勾选「营销信息」标签",
    },
    {
        "id": "C-04",
        "category": "ai_disclosure",
        "severity": "blocker",
        "desc": "片头必须有 5 秒角标",
        "basis": "本线合规清单：角标在剪辑软件叠，不进生成画面",
        "credibility": "anchored",
        "check": "declaration",
        "field": "corner_overlay_sec",
        "min_value": 5.0,
        "fix": "在剪辑阶段叠 5 秒角标（不要指望生成画面里带）",
    },
    {
        "id": "C-05",
        "category": "authorization",
        "severity": "blocker",
        "desc": "形象与声音须有本人或合法书面授权",
        "basis": "视频号等平台对疑似 AI 出镜内容要求身份验证",
        "credibility": "assumed",
        "check": "declaration",
        "field": "authorization",
        "fix": "取得本人或合法书面授权并留档；无可用授权则不要做出口播带货",
    },
    {
        "id": "C-06",
        "category": "fake_persona",
        "severity": "blocker",
        "desc": "不得用虚构人设（编造贫困/疾病/身世）做带货",
        "basis": "微信 2026-11-21 清朗公告、抖音 2026-10-23 同策：处置为内容清理 + 直接关闭账号",
        "credibility": "anchored",
        "check": "pattern",
        "patterns": [
            r"帮扶", r"贫困", r"低保", r"残疾", r"重病", r"绝症", r"孤儿", r"单亲妈妈",
            r"我家很穷", r"走投无路", r"救命钱", r"筹钱", r"治不起", r"看不起病",
            r"卖身还债", r"相依为命",
        ],
        "fix": "删掉人设与苦情叙事；把卖点换成产品事实（规格、场景、价格）",
    },
    {
        "id": "C-07",
        "category": "absolute_claim",
        "severity": "warn",
        "desc": "绝对化用语（广告法风险）",
        "basis": "《广告法》禁止「国家级/最高级/最佳」等绝对化表述",
        "credibility": "assumed",
        "check": "pattern",
        "patterns": [
            r"最好", r"最佳", r"最优", r"最强", r"第一(?:品牌|名|的)", r"独家", r"唯一",
            r"国家级", r"世界级", r"100%", r"百分百", r"彻底", r"根治", r"永久", r"绝对",
            r"全网最低", r"销量第一",
        ],
        "fix": "换成可核事实（销量口径、检测报告、时间范围），或直接删掉",
    },
    {
        "id": "C-08",
        "category": "medical_claim",
        "severity": "blocker",
        "desc": "医疗/功效宣称（食品化妆品不得宣称疗效）",
        "basis": "广告法关于保健食品与普通商品不得涉及疾病治疗的规定",
        "credibility": "assumed",
        "check": "pattern",
        "patterns": [
            r"治疗", r"治愈", r"根治", r"抗癌", r"降血压", r"降血糖", r"消炎",
            r"药到病除", r"祛痘印", r"修复受损细胞",
        ],
        "fix": "删掉疗效表述；改成使用感受与适用场景（不涉及疾病）",
    },
    {
        "id": "C-09",
        "category": "income_promise",
        "severity": "blocker",
        "desc": "收益/回报承诺（投资类内容红线）",
        "basis": "金融类内容不得承诺收益；投资荐类表述风险极高",
        "credibility": "assumed",
        "check": "pattern",
        "patterns": [
            r"稳赚", r"包赚", r"零风险", r"无风险", r"保本", r"躺赚", r"一定能",
            r"月入过万", r"轻松赚钱", r"内部消息",
        ],
        "fix": "删掉收益承诺；如有真实交易记录需注明风险与个体差异",
    },
    {
        "id": "C-10",
        "category": "endorsement",
        "severity": "warn",
        "desc": "官方/权威背书暗示（无授权不得使用）",
        "basis": "虚假宣传认定要点之一",
        "credibility": "assumed",
        "check": "pattern",
        "patterns": [
            r"央视(?:推荐|报道|播出)", r"专家推荐", r"权威认证", r"国家(?:级|认证)",
            r"院士(?:推荐|团队)",
        ],
        "fix": "无授权就删；有授权就把授权主体与时间写清",
    },
    {
        "id": "C-11",
        "category": "unverified_data",
        "severity": "warn",
        "desc": "效果类数字未标注来源",
        "basis": "效果宣称须可证；本条为提示性规则",
        "credibility": "assumed",
        "check": "pattern",
        "patterns": [
            r"(?:提升|提高|改善|降低|减少|翻倍|多\d+倍)[^。！？!?\n]{0,12}\d+(?:\.\d+)?%",
            r"\d+(?:\.\d+)?%\s*(?:以上|提升|改善)",
        ],
        "fix": "补来源（测试条件、样本、时间范围）或改成非量化表述",
    },
    {
        "id": "C-12",
        "category": "identity_conflict",
        "severity": "warn",
        "desc": "数字人自称第一人称亲历（与虚拟演绎身份冲突）",
        "basis": "虚拟人设内容若以真人亲历口吻叙述，易被认定为虚构演绎未标识",
        "credibility": "assumed",
        "check": "pattern",
        "patterns": [
            r"我(?:用了|买过|吃了|试了)(?:快|整整|有)?\d+",
            r"我(?:家|奶奶|婆婆|妈妈)的?.*(?:病|老|穷)",
            r"我的(?:亲身|真实)(?:经历|体验)",
        ],
        "fix": "改成明确的口播口吻（「我们试了」「这位用户反馈」），避免冒充真人自述",
    },
]

# 需要调用方显式声明的字段：(规则 id, 字段名, 最小值；None = 只需为真/非空)
DECLARATION_FIELDS = [
    ("C-01", "ai_label", None),
    ("C-02", "fictional_label", None),
    ("C-03", "marketing_label", None),
    ("C-04", "corner_overlay_sec", 5.0),
    ("C-05", "authorization", None),
]


def _lines_of(script):
    if script is None:
        return []
    if isinstance(script, str):
        return [l for l in script.replace("\r\n", "\n").split("\n")]
    out = []
    for item in script:
        if isinstance(item, dict):
            out.append(str(item.get("text", "")))
        else:
            out.append(str(item))
    return out


def _rule_by_id(rid):
    for r in RULES:
        if r["id"] == rid:
            return r
    return None


def check(script, declarations=None, channel=None, category=None):
    """跑一遍合规预检。返回 qa 片段（不含 envelope）。"""
    decl = declarations or {}
    lines = _lines_of(script)
    if not any(l.strip() for l in lines):
        return {
            "pass": False,
            "error": "script 为空",
            "violations": [],
            "blockers": 0,
            "warnings": 0,
            "credibility": "rule_based（正则 + 声明清单），非法律意见",
        }

    violations = []

    # A. 声明类
    for rid, field, min_val in DECLARATION_FIELDS:
        rule = _rule_by_id(rid)
        val = decl.get(field)
        ok = False
        if min_val is not None:
            try:
                ok = float(val) >= float(min_val)
            except (TypeError, ValueError):
                ok = False
        else:
            if isinstance(val, str):
                ok = bool(val.strip())
            else:
                ok = bool(val)
        if not ok:
            violations.append({
                "rule_id": rid,
                "category": rule["category"],
                "severity": rule["severity"],
                "excerpt": field,
                "line": None,
                "why": rule["desc"],
                "basis": rule["basis"],
                "credibility": rule["credibility"],
                "fix": rule["fix"],
            })

    # B. 文案扫描类
    for rule in RULES:
        if rule.get("check") != "pattern":
            continue
        pats = rule["patterns"]
        for idx, line in enumerate(lines):
            if not line.strip():
                continue
            for p in pats:
                m = re.search(p, line)
                if m:
                    start = max(0, m.start() - 8)
                    end = min(len(line), m.end() + 8)
                    violations.append({
                        "rule_id": rule["id"],
                        "category": rule["category"],
                        "severity": rule["severity"],
                        "excerpt": line[start:end].strip(),
                        "line": idx + 1,
                        "matched": m.group(0),
                        "why": rule["desc"],
                        "basis": rule["basis"],
                        "credibility": rule["credibility"],
                        "fix": rule["fix"],
                    })
                    break  # 每行每规则只报一次

    blockers = [v for v in violations if v["severity"] == "blocker"]
    warnings = [v for v in violations if v["severity"] == "warn"]
    return {
        "pass": not violations,
        "violations": violations,
        "blockers": len(blockers),
        "warnings": len(warnings),
        "blocker_rule_ids": sorted({v["rule_id"] for v in blockers}),
        "warning_rule_ids": sorted({v["rule_id"] for v in warnings}),
        "checks_done": {
            "declarations": [f for _, f, _ in DECLARATION_FIELDS],
            "text_rules": [r["id"] for r in RULES if r.get("check") == "pattern"],
            "lines_scanned": len(lines),
        },
        "channel": channel,
        "category": category,
        "credibility": "rule_based（正则 + 声明清单），非法律意见；规则依据见每条 basis",
        "rule_catalog": [
            {"id": r["id"], "category": r["category"], "severity": r["severity"],
             "desc": r["desc"], "basis": r["basis"], "credibility": r["credibility"]}
            for r in RULES
        ],
    }


def rules_snapshot():
    """给 acceptance_criteria / capability_card 用的规则表快照。"""
    return [
        {"id": r["id"], "category": r["category"], "severity": r["severity"],
         "desc": r["desc"], "basis": r["basis"], "credibility": r["credibility"],
         "check": r["check"], "fix": r["fix"]}
        for r in RULES
    ]
