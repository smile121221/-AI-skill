#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""求职进化论AI - PDF 成长档案生成模块（V5 专业自适应 + V8 真实岗位接入）

用法:
  python generate_pdf.py <archive.json> [--out 输出目录]

V5 升级:
  - 默认现代商务简约风（藏蓝/白/浅灰），辅助色随专业类自适应
  - 按专业/职业方向自动切换能力维度体系与章节措辞：
    计算机类·理工实验类·经管类·教育类·设计类·医学类·通用类（配置见 references/major-profiles.md）
  - 专业图表：动态维度雷达图 + 维度进度条（仅用档案真实分数，缺失标"待测评"）
  - A4 / 手机 / 电脑通用；封面/目录/页码/分页；中文 CJK 排版

V8 升级:
  - 第5章按数据来源分组展示：real_search（真实检索）/ user_jd / general_reference / simulation
  - 真实检索岗位渲染详情卡：企业/地点/薪资/学历与经验要求/可点击链接/检索时间/JD摘要/维度明细
  - 兼容旧五维档案（skill/practice/general/hard_req/readiness）与新六维（专业/技能/学历/项目/实习/经验），
    scores 键名自适应；缺失字段一律显示"未知"，不编造

行为:
  - 读取成长档案 JSON（Schema v1.0/v1.1/v1.2），不修改档案数据
  - 自动创建输出目录（默认: 档案同目录/PDF成长档案/）
  - 文件名: 求职进化论AI_个人职业成长档案_日期时间.pdf；同分钟重复生成自动加序号
  - 每次生成保留旧版本，不覆盖历史报告

依赖: pip install reportlab
"""
import argparse
import json
import os
import sys
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.graphics.shapes import Drawing, Polygon, Line, String, Circle, Rect
from reportlab.graphics import renderPDF
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, PageBreak, KeepTogether)

# ---------------- 字体注册（多级兜底，保证中文显示） ----------------
F_MAIN, F_BOLD = "MSYaHei", "MSYaHeiBold"


def register_fonts():
    candidates = [
        ("MSYaHei", r"C:\Windows\Fonts\msyh.ttc", 0),
        ("MSYaHeiBold", r"C:\Windows\Fonts\msyhbd.ttc", 0),
        ("SimHei", r"C:\Windows\Fonts\simhei.ttf", None),
        ("SimSun", r"C:\Windows\Fonts\simsun.ttc", 0),
    ]
    global F_MAIN, F_BOLD
    ok = {}
    for name, path, idx in candidates:
        if name in ok or not os.path.exists(path):
            continue
        try:
            if idx is None:
                pdfmetrics.registerFont(TTFont(name, path))
            else:
                pdfmetrics.registerFont(TTFont(name, path, subfontIndex=idx))
            ok[name] = path
        except Exception:
            continue
    if "MSYaHei" in ok:
        F_MAIN = "MSYaHei"
        F_BOLD = "MSYaHeiBold" if "MSYaHeiBold" in ok else F_MAIN
    elif "SimHei" in ok:
        F_MAIN = F_BOLD = "SimHei"
    elif "SimSun" in ok:
        F_MAIN = F_BOLD = "SimSun"
    else:
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        F_MAIN = F_BOLD = "STSong-Light"
    return ok


# ---------------- 主色调（藏蓝/白/浅灰） ----------------
NAVY = colors.HexColor("#1B2A5E")
NAVY_LIGHT = colors.HexColor("#2E4494")
GREY_BG = colors.HexColor("#F2F4F8")
GREY_LINE = colors.HexColor("#D7DCE5")
TEXT_DARK = colors.HexColor("#1F2430")
TEXT_MUTED = colors.HexColor("#6B7280")

# ---------------- 专业能力维度配置（单一来源同步自 references/major-profiles.md） ----------------
MAJOR_PROFILES = [
    {"key": "computer", "label": "计算机类",
     "keywords": ["计算机", "软件", "人工智能", "数据科学", "网络工程", "信息安全", "物联网", "大数据", "智能科学"],
     "roles": ["开发", "前端", "后端", "算法", "测试", "运维", "数据"],
     "accent": colors.HexColor("#0E7490"),
     "tagline": "技术与项目导向 · 突出技术能力与项目经验",
     "dims": ["技术能力", "项目经验", "工程规范", "沟通协作", "问题排查", "学习迭代"],
     "dim_desc": "技术能力=编程语言/框架/工具链 · 项目经验=完整度与可演示产出 · 工程规范=代码质量/文档 · 问题排查=定位与解决",
     "career_hint": "技术栈补齐、项目作品集、工程化实践",
     "plan_topics": ["按目标岗位补齐核心技术栈（语言/框架/数据库）",
                     "把已有项目升级为可演示的完整闭环并整理到 GitHub/作品页",
                     "积累工程化习惯：版本管理、文档、代码规范"]},
    {"key": "science_lab", "label": "理工实验类",
     "keywords": ["物理", "化学", "生物", "材料", "环境", "地质", "化工", "能源", "食品", "测控", "应用化学"],
     "roles": ["实验", "研发", "质检", "工艺"],
     "accent": colors.HexColor("#155E75"),
     "tagline": "实验与实践导向 · 突出实验技能、实践经历与专业能力",
     "dims": ["实验技能", "实践经历", "专业理论", "数据处理", "严谨规范", "学习钻研"],
     "dim_desc": "实验技能=仪器操作/实验设计 · 实践经历=实验/实训/项目 · 数据处理=结果分析与工具 · 严谨规范=记录/安全/复现",
     "career_hint": "实验项目积累、数据处理工具、规范与安全意识",
     "plan_topics": ["系统整理参与过的实验/实训项目，量化个人贡献",
                     "补齐数据处理工具（如 Origin/SPSS/Python）",
                     "养成规范记录与可复现的实验习惯"]},
    {"key": "business", "label": "经管类",
     "keywords": ["金融", "会计", "经济", "工商管理", "市场营销", "国际经济", "人力资源", "财务管理", "审计", "电子商务"],
     "roles": ["分析", "运营", "市场", "管培", "咨询", "银行"],
     "accent": colors.HexColor("#B45309"),
     "tagline": "数据与商业导向 · 突出数据分析、管理能力与职业素养",
     "dims": ["数据分析", "管理能力", "职业素养", "沟通表达", "商业洞察", "学习适应"],
     "dim_desc": "数据分析=Excel/统计/工具运用 · 管理能力=组织协调执行 · 职业素养=责任心与职业化 · 商业洞察=行业与业务理解",
     "career_hint": "数据工具与证书、商业案例与竞赛、职业化细节",
     "plan_topics": ["掌握至少一门数据工具（Excel 进阶/SQL/Python）并完成一份真实数据分析",
                     "参加商业案例竞赛或社团管理项目，积累可讲述的管理经历",
                     "打磨职业化细节：简历、邮件礼仪、汇报结构化表达"]},
    {"key": "education", "label": "教育类",
     "keywords": ["师范", "教育", "学前教育", "小学教育", "体育教育", "汉语国际", "学科教学"],
     "roles": ["教师", "支教", "教研"],
     "accent": colors.HexColor("#C2571B"),
     "tagline": "教学与育人导向 · 突出教学能力、教育实践与表达能力",
     "dims": ["教学能力", "教育实践", "表达能力", "学科功底", "组织管理", "育人素养"],
     "dim_desc": "教学能力=讲授/课程设计 · 教育实践=实习支教家教 · 表达能力=口头/板书/课件 · 育人素养=耐心责任与学生视角",
     "career_hint": "试讲练课、教育实习积累、普通话与教师资格证",
     "plan_topics": ["每两周完成一次完整试讲并录像复盘",
                     "累计真实教学/辅导时长，整理学生反馈案例",
                     "准备教师资格证与普通话等级考试"]},
    {"key": "design", "label": "设计类",
     "keywords": ["设计", "视觉传达", "工业设计", "环境设计", "动画", "数字媒体", "美术", "服装", "产品设计"],
     "roles": ["设计师", "UI", "插画", "品牌"],
     "accent": colors.HexColor("#9333EA"),
     "tagline": "作品与创意导向 · 突出作品集、创意能力与设计实践",
     "dims": ["创意能力", "作品集质量", "设计实践", "软件技能", "审美表达", "沟通协作"],
     "dim_desc": "创意能力=构思与原创性 · 作品集质量=完整度/完成度 · 设计实践=真实项目/比赛 · 审美表达=版式/色彩/呈现",
     "career_hint": "作品集整理、比赛与真实委托、软件进阶",
     "plan_topics": ["精选 5-8 个作品重新打磨并整理成在线作品集",
                     "参加一项设计比赛或接一个真实委托",
                     "深耕主力软件并学习一项新工具"]},
    {"key": "medical", "label": "医学类",
     "keywords": ["临床医学", "护理", "口腔", "中医", "药学", "医学影像", "康复", "预防医学"],
     "roles": ["医生", "护士", "药师", "康复"],
     "accent": colors.HexColor("#0F766E"),
     "tagline": "临床与规范导向 · 突出专业技能、实践经验与理论功底",
     "dims": ["专业技能", "实践经验", "理论功底", "严谨规范", "沟通关怀", "学习钻研"],
     "dim_desc": "专业技能=操作与规程 · 实践经验=见习实习 · 沟通关怀=医患沟通 · 严谨规范=安全查对意识",
     "career_hint": "临床技能训练、执业资格考试准备、规范意识",
     "plan_topics": ["强化核心操作技能并按规程练习",
                     "认真积累见习/实习病例与带教反馈",
                     "对照执业考试大纲系统复习"]},
]

GENERAL_PROFILE = {"key": "general", "label": "通用类",
                   "accent": colors.HexColor("#3B5BDB"),
                   "tagline": "跨方向通用 · 专业知识、岗位技能与实践并重",
                   "dims": ["专业知识", "岗位技能", "项目实践", "沟通表达", "逻辑思维", "学习适应"],
                   "dim_desc": "与成长档案 v1.0/v1.1 初始维度一致",
                   "career_hint": "先明确方向，再针对性补强",
                   "plan_topics": ["通过画像与岗位匹配明确主攻方向",
                                   "完成一个可展示的完整项目",
                                   "建立简历与面试的基础准备"]}


def detect_profile(archive):
    """按 专业 > 意向职业 > 兴趣 顺序匹配专业类；未命中用通用类。"""
    u = archive.get("user", {}) or {}
    hay = [u.get("major") or "", " ".join(archive.get("target_roles") or []),
           " ".join(u.get("interests") or [])]
    for prof in MAJOR_PROFILES:
        for field, keys in (("major", prof["keywords"]), ("roles", prof["roles"])):
            text = hay[0] if field == "major" else " ".join(hay[1:])
            if any(k in text for k in keys):
                return prof
    return GENERAL_PROFILE


# ---------------- 样式（CJK 换行） ----------------
def make_styles():
    s = {}
    s["h1"] = ParagraphStyle("h1", fontName=F_BOLD, fontSize=15, leading=21,
                             textColor=NAVY, spaceBefore=6, spaceAfter=8)
    s["h2"] = ParagraphStyle("h2", fontName=F_BOLD, fontSize=11.5, leading=16,
                             textColor=NAVY_LIGHT, spaceBefore=6, spaceAfter=4)
    s["body"] = ParagraphStyle("body", fontName=F_MAIN, fontSize=10, leading=15.5,
                               textColor=TEXT_DARK, wordWrap="CJK", spaceAfter=4)
    s["muted"] = ParagraphStyle("muted", fontName=F_MAIN, fontSize=9, leading=13.5,
                                textColor=TEXT_MUTED, wordWrap="CJK", spaceAfter=3)
    s["cell"] = ParagraphStyle("cell", fontName=F_MAIN, fontSize=9, leading=13,
                               textColor=TEXT_DARK, wordWrap="CJK")
    s["cellHead"] = ParagraphStyle("cellHead", fontName=F_BOLD, fontSize=9.5, leading=13,
                                   textColor=colors.white, wordWrap="CJK")
    return s


def base_table_style(accent):
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), accent),
        ("GRID", (0, 0), (-1, -1), 0.5, GREY_LINE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GREY_BG]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ])


def table(headers, rows, col_widths_mm, accent, styles):
    head = [Paragraph(h, styles["cellHead"]) for h in headers]
    body = [[Paragraph(str(c), styles["cell"]) for c in row] for row in rows]
    t = Table([head] + body, colWidths=[w * mm for w in col_widths_mm], repeatRows=1)
    t.setStyle(base_table_style(accent))
    return t


def accent_rule(accent):
    t = Table([[""]], colWidths=[(PAGE_W - 2 * MARGIN)], rowHeights=[2.2])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), accent)]))
    return t


# ---------------- 图表（动态维度，仅真实数据） ----------------
def radar_drawing(dims, scores, pending, size=200):
    """动态 N 维雷达图；无分数维度轴端标'待测评'，不编造分数。"""
    import math
    n = max(len(dims), 3)
    cx, cy = size / 2.0, size / 2.0
    R = size / 2.0 - 36
    d = Drawing(size, size)
    for ring in (1.0, 0.75, 0.5, 0.25):
        pts = []
        for i in range(n):
            ang = math.pi / 2 - i * 2 * math.pi / n
            pts += [cx + R * ring * math.cos(ang), cy + R * ring * math.sin(ang)]
        d.add(Polygon(pts, strokeWidth=0.6, strokeColor=GREY_LINE, fillColor=None, closed=True))
    for i in range(n):
        ang = math.pi / 2 - i * 2 * math.pi / n
        d.add(Line(cx, cy, cx + R * math.cos(ang), cy + R * math.sin(ang),
                   strokeWidth=0.6, strokeColor=GREY_LINE))
    data_pts = []
    for i, dim in enumerate(dims):
        ang = math.pi / 2 - i * 2 * math.pi / n
        lx = cx + (R + 15) * math.cos(ang)
        ly = cy + (R + 15) * math.sin(ang)
        val = (scores or {}).get(dim)
        labeled = False
        if isinstance(val, (int, float)) and dim not in (pending or []):
            r = R * (max(0, min(val, 5)) / 5.0)
            data_pts += [cx + r * math.cos(ang), cy + r * math.sin(ang)]
            d.add(String(lx, ly, "%s %g" % (dim, val), fontName=F_MAIN, fontSize=8.5,
                         fillColor=TEXT_DARK, textAnchor="middle"))
            labeled = True
        if not labeled:
            d.add(Circle(cx + R * math.cos(ang), cy + R * math.sin(ang), 1.6,
                         fillColor=colors.HexColor("#B9C0CC"), strokeColor=None))
            d.add(String(lx, ly, "%s 待测评" % dim, fontName=F_MAIN, fontSize=8,
                         fillColor=TEXT_MUTED, textAnchor="middle"))
    if len(data_pts) >= 2 * n:
        d.add(Polygon(data_pts, strokeWidth=1.4, strokeColor=NAVY,
                      fillColor=colors.HexColor("#1B2A5E18"), closed=True))
    elif data_pts:
        for i in range(0, len(data_pts), 2):
            d.add(Circle(data_pts[i], data_pts[i + 1], 2.4, fillColor=NAVY, strokeColor=None))
    return d


def progress_bars_drawing(dims, scores, pending, accent, w=300):
    """维度进度条图：每维一行（名称 + 分值条 + 分数），手机阅读友好。"""
    rows_n = len(dims)
    h = 22 * rows_n + 14
    d = Drawing(w, h)
    name_w, bar_max = 78.0, w - 160.0
    y = h - 18
    for dim in dims:
        d.add(String(0, y + 2.5, dim, fontName=F_MAIN, fontSize=9, fillColor=TEXT_DARK))
        d.add(Rect(name_w, y, bar_max, 11, fillColor=GREY_BG,
                   strokeColor=GREY_LINE, rx=2, ry=2))
        val = (scores or {}).get(dim)
        if isinstance(val, (int, float)) and dim not in (pending or []):
            d.add(Rect(name_w, y, bar_max * max(0, min(val, 5)) / 5.0, 11,
                       fillColor=accent, strokeColor=None, rx=2, ry=2))
            d.add(String(name_w + bar_max + 6, y + 2.5, "%g / 5" % val,
                         fontName=F_BOLD, fontSize=9, fillColor=TEXT_DARK))
        else:
            d.add(String(name_w + 6, y + 2.5, "待测评", fontName=F_MAIN, fontSize=9,
                         fillColor=TEXT_MUTED))
        y -= 22
    return d


SOURCE_LABEL = {"real_search": "真实检索", "user_jd": "用户JD",
                "general_reference": "通用参考", "simulation": "模拟测试"}
WEIGHTS_6D = {"专业": "20%", "技能": "30%", "学历": "10%", "项目": "20%", "实习": "10%", "经验": "10%"}
WEIGHTS_5D = {"skill": "30%", "practice": "25%", "general": "20%", "hard_req": "15%", "readiness": "10%"}


def score_detail_txt(jm):
    """维度明细串：scores 键名自适应（六维中文/五维英文），带权重标注，保证可复算展示。"""
    sc = jm.get("scores") or {}
    if not sc:
        return "暂无维度明细"
    weights = WEIGHTS_5D if any(k in WEIGHTS_5D for k in sc) else WEIGHTS_6D
    parts = []
    for k, v in sc.items():
        vtxt = ("%g" % v) if isinstance(v, (int, float)) else esc(v)
        wtxt = weights.get(str(k))
        parts.append("%s %s%s" % (esc(k), vtxt, "（×%s）" % wtxt if wtxt else ""))
    return " · ".join(parts)


def link_para(jm, styles):
    """来源+检索时间+可点击链接行；链接缺失时如实显示'未提供'，不伪造 URL。"""
    sm = jm.get("search_meta") or {}
    sn = esc(sm.get("source_name")) or "未知来源"
    at = esc(sm.get("retrieved_at")) or "未知时间"
    url = str(jm.get("job_url") or "").strip()
    if url and url.lower() not in ("未知", "none", "null"):
        u = esc(url)
        shown = u if len(u) <= 56 else u[:53] + "..."
        link = '<link href="%s" color="#2E4494"><u>%s</u></link>' % (u, shown)
        return Paragraph("来源：%s（检索 %s）｜链接：%s" % (sn, at, link), styles["cell"])
    return Paragraph("来源：%s（检索 %s）｜链接：未提供（请自行核实后再投递）" % (sn, at), styles["cell"])


def job_card(jm, accent, styles):
    """单个岗位详情卡（V8）。仅渲染档案真实字段，缺失一律显示'未知'，不编造。"""
    w = PAGE_W - 2 * MARGIN
    ent = esc(jm.get("enterprise")) or "未知企业"
    role = esc(jm.get("role")) or "未知岗位"
    src = SOURCE_LABEL.get(jm.get("source"), "档案记录")
    total = jm.get("total")
    total_txt = ("%g 分 · %s 级" % (total, jm.get("level", "-"))) if isinstance(total, (int, float)) else "暂无匹配度"
    title = Paragraph("<b>【%s】%s · %s</b>　—　总分 %s" % (src, ent, role, total_txt), styles["cell"])
    info = "地点：%s ｜ 薪资：%s ｜ 学历要求：%s ｜ 经验要求：%s" % (
        esc(jm.get("location")) or "未知", esc(jm.get("salary")) or "未知",
        esc(jm.get("edu_req")) or "未知", esc(jm.get("exp_req")) or "未知")
    adv = jm.get("advantages") or []
    gaps = jm.get("gaps") or []
    rows = [
        [title, ""],
        [Paragraph("基本信息", styles["cell"]), Paragraph(info, styles["cell"])],
        [Paragraph("来源与链接", styles["cell"]), link_para(jm, styles)],
        [Paragraph("岗位要求摘要", styles["cell"]),
         Paragraph(esc(jm.get("jd_digest")) or "未知（来源未提供摘要）", styles["cell"])],
        [Paragraph("维度明细", styles["cell"]), Paragraph(score_detail_txt(jm), styles["cell"])],
        [Paragraph("用户优势", styles["cell"]),
         Paragraph("• " + "<br/>• ".join(esc(x) for x in adv) if adv else "暂无记录", styles["cell"])],
        [Paragraph("能力差距", styles["cell"]),
         Paragraph("• " + "<br/>• ".join(esc(x) for x in gaps) if gaps else "暂无记录", styles["cell"])],
        [Paragraph("提升建议", styles["cell"]),
         Paragraph(esc(jm.get("advice")) or "暂无记录", styles["cell"])],
    ]
    t = Table(rows, colWidths=[24 * mm, w - 24 * mm])
    t.setStyle(TableStyle([
        ("SPAN", (0, 0), (1, 0)),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E9EDF6")),
        ("BACKGROUND", (0, 1), (0, -1), GREY_BG),
        ("GRID", (0, 0), (-1, -1), 0.5, GREY_LINE),
        ("LINEBEFORE", (0, 0), (0, -1), 2.2, accent),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    return KeepTogether(t)


def match_bars_drawing(job_matches, accent, w=300):
    n = max(len(job_matches), 1)
    h = 26 * n + 20
    d = Drawing(w, h)
    left, bar_max = 148.0, w - 178.0
    d.add(String(left + bar_max + 6, h - 14, "匹配度(满分100)", fontName=F_MAIN,
                 fontSize=8.5, fillColor=TEXT_MUTED))
    y = h - 26
    for jm in job_matches:
        prefix = {"real_search": "【真实】", "user_jd": "【JD】",
                  "general_reference": "【通用】", "simulation": "【模拟】"}.get(jm.get("source"), "")
        role = (prefix + str(jm.get("role") or "未命名岗位"))[:14]
        total = jm.get("total")
        d.add(String(left - 6, y + 3, role, fontName=F_MAIN, fontSize=9,
                     fillColor=TEXT_DARK, textAnchor="end"))
        if isinstance(total, (int, float)):
            bw = bar_max * max(0, min(total, 100)) / 100.0
            d.add(Rect(left, y, bw, 12, fillColor=accent, strokeColor=None, rx=2, ry=2))
            d.add(String(left + bar_max + 6, y + 3, "%s (%s级)" % (total, jm.get("level", "-")),
                         fontName=F_BOLD, fontSize=9, fillColor=TEXT_DARK))
        else:
            d.add(String(left + 2, y + 3, "暂无匹配度数据", fontName=F_MAIN, fontSize=9,
                         fillColor=TEXT_MUTED))
        y -= 26
    return d


# ---------------- 页面装饰 ----------------
PAGE_W, PAGE_H = A4
MARGIN = 18 * mm


def page_decor(cv, doc):
    cv.saveState()
    cv.setStrokeColor(GREY_LINE)
    cv.setLineWidth(0.7)
    cv.line(MARGIN, PAGE_H - 12 * mm, PAGE_W - MARGIN, PAGE_H - 12 * mm)
    cv.setFont(F_MAIN, 7.5)
    cv.setFillColor(TEXT_MUTED)
    cv.drawString(MARGIN, PAGE_H - 10.5 * mm, "求职进化论AI · 个人职业成长档案")
    cv.drawRightString(PAGE_W - MARGIN, PAGE_H - 10.5 * mm, "机密 · 仅限本人使用")
    if doc.page > 1:
        cv.setFont(F_MAIN, 8.5)
        cv.drawRightString(PAGE_W - MARGIN, 11 * mm, "第 %d 页" % doc.page)
    else:
        # 封面年轻化几何装饰：右下错位圆组（不影响信息区）
        cv.setFillColor(colors.HexColor("#1B2A5E14"))
        cv.circle(PAGE_W - 30 * mm, 42 * mm, 22 * mm, stroke=0, fill=1)
        cv.setFillColor(colors.HexColor(accent_hex_tint(doc)))
        cv.circle(PAGE_W - 44 * mm, 34 * mm, 15 * mm, stroke=0, fill=1)
        cv.setFillColor(colors.HexColor("#0E749014"))
        cv.circle(PAGE_W - 22 * mm, 30 * mm, 9 * mm, stroke=0, fill=1)
    cv.restoreState()


_ACCENT_HOLDER = {"hex": "#3B5BDB"}


def accent_hex_tint(doc):
    return _ACCENT_HOLDER["hex"]


def set_accent_holder(accent):
    _ACCENT_HOLDER["hex"] = "#%02X%02X%02X" % (
        int(accent.red * 255), int(accent.green * 255), int(accent.blue * 255)) + "18"


# ---------------- 通用小件 ----------------
def esc(x):
    return str(x if x is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def section_block(story, num, title, styles, accent, subtitle=None):
    story.append(Paragraph("%d. %s" % (num, title), styles["h1"]))
    story.append(accent_rule(accent))
    if subtitle:
        story.append(Paragraph(subtitle, styles["muted"]))


def info_box(text, accent, styles):
    t = Table([[Paragraph(text, styles["cell"])]], colWidths=[PAGE_W - 2 * MARGIN])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), GREY_BG),
        ("LINEBEFORE", (0, 0), (0, -1), 2.5, accent),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return t


def fmt_score(v, pending, dim):
    if isinstance(v, (int, float)) and dim not in (pending or []):
        return "%g / 5" % v
    return "待测评"


# ---------------- 章节 ----------------
def ch_title_page(a, prof, story, styles, meta):
    accent = prof["accent"]
    set_accent_holder(accent)
    story.append(Spacer(1, 26 * mm))
    band = Table([[""]], colWidths=[PAGE_W - 2 * MARGIN], rowHeights=[4])
    band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), accent)]))
    story.append(band)
    story.append(Spacer(1, 9 * mm))
    story.append(Paragraph("个人职业成长档案", ParagraphStyle(
        "coverT", fontName=F_BOLD, fontSize=30, leading=42, textColor=NAVY, alignment=1)))
    story.append(Paragraph("求职进化论 AI · 就业能力诊断与智能成长训练",
                           ParagraphStyle("coverS", fontName=F_MAIN, fontSize=12,
                                          leading=20, textColor=TEXT_MUTED, alignment=1)))
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("%s · %s" % (prof["label"], prof["tagline"]),
                           ParagraphStyle("coverTag", fontName=F_BOLD, fontSize=11.5,
                                          leading=18, textColor=accent, alignment=1)))
    story.append(Spacer(1, 14 * mm))
    u = a.get("user", {}) or {}
    info_rows = [
        ["姓名", u.get("name") or "未提供", "学校/专业", "%s %s" % (u.get("school") or "未提供", u.get("major") or "未提供")],
        ["学历/年级", "%s %s" % (u.get("degree") or "未提供", u.get("grade") or "未提供"),
         "意向城市", u.get("city") or "未提供"],
        ["意向职业", "、".join(a.get("target_roles") or []) or "探索中", "生成时间", meta["now_str"]],
    ]
    t = Table([[Paragraph("%s" % c, styles["cell"]) for c in row] for row in info_rows],
              colWidths=[26 * mm, 56 * mm, 26 * mm, 62 * mm])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, GREY_LINE),
        ("BACKGROUND", (0, 0), (0, -1), GREY_BG), ("BACKGROUND", (2, 0), (2, -1), GREY_BG),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(t)
    story.append(Spacer(1, 11 * mm))
    story.append(Paragraph("本档案由求职进化论AI基于用户提供的真实信息自动生成；能力维度体系按「%s」自动适配；"
                           "缺失项标注“待补充/待测评”，不包含虚构经历与编造分数。" % prof["label"], styles["muted"]))
    story.append(PageBreak())


def ch_toc(story, styles):
    story.append(Paragraph("目录", styles["h1"]))
    toc = ["个人基本信息", "AI职业画像", "个人优势与不足", "职业方向推荐",
           "岗位智能匹配", "就业能力诊断", "个性化成长计划", "AI模拟面试记录",
           "阶段性成长评估", "综合职业成长报告"]
    for i, name in enumerate(toc, 1):
        story.append(Paragraph("%d. %s" % (i, name), styles["body"]))
    story.append(PageBreak())


def build_chapters(a, prof, story, styles):
    accent = prof["accent"]
    dims = prof["dims"]
    user = a.get("user", {}) or {}
    profile = a.get("profile", {}) or {}
    assessments = a.get("assessments") or []
    latest_as = assessments[-1] if assessments else None

    # 1 基本信息
    section_block(story, 1, "个人基本信息", styles, accent)
    rows = [["姓名", user.get("name") or "未提供"], ["学校", user.get("school") or "未提供"],
            ["专业", user.get("major") or "未提供"],
            ["学历/年级", "%s / %s" % (user.get("degree") or "未提供", user.get("grade") or "未提供")],
            ["兴趣方向", "、".join(user.get("interests") or []) or "未提供"],
            ["获奖证书", "、".join(user.get("certs") or []) or "未提供"],
            ["意向职业", "、".join(a.get("target_roles") or []) or "未提供"],
            ["意向城市", user.get("city") or "未提供"],
            ["自我评价", user.get("self_eval") or "未提供"],
            ["档案更新时间", user.get("updated_at") or "-"]]
    story.append(table(["项目", "内容"], rows, [32, 118], accent, styles))

    # 2 职业画像（含专业发展定位）
    story.append(PageBreak())
    section_block(story, 2, "AI职业画像", styles, accent,
                  subtitle="维度体系：%s · %s" % (prof["label"], prof["tagline"]))
    story.append(Paragraph(esc(profile.get("basic")) or "暂无画像摘要。", styles["body"]))
    story.append(info_box("◆ 专业发展定位（%s）：%s 建议重点关注：%s。"
                          % (prof["label"], prof["tagline"].split("·")[-1].strip() + "。", prof["career_hint"]),
                          accent, styles))
    story.append(Paragraph("专业技能（含证据等级标注）", styles["h2"]))
    skills = profile.get("professional_skills") or []
    if skills:
        story.append(table(["#", "技能与佐证情况"], [[i + 1, s] for i, s in enumerate(skills)],
                           [10, 140], accent, styles))
    else:
        story.append(Paragraph("暂无记录。", styles["muted"]))
    story.append(Paragraph("项目与实践经历", styles["h2"]))
    practice = profile.get("practice") or []
    if practice:
        rows = []
        for i, p in enumerate(practice, 1):
            if isinstance(p, dict):
                rows.append([i, p.get("project") or "-", p.get("role") or "-", p.get("result") or "-"])
            else:
                rows.append([i, str(p), "-", "-"])
        story.append(table(["#", "项目/经历", "承担角色", "结果/程度"], rows, [10, 52, 40, 48], accent, styles))
    else:
        story.append(Paragraph("暂无记录。", styles["muted"]))

    # 3 优势与不足
    story.append(PageBreak())
    section_block(story, 3, "个人优势与不足", styles, accent)
    story.append(Paragraph("当前优势", styles["h2"]))
    for s in (profile.get("strengths") or []):
        story.append(Paragraph("• %s" % esc(s), styles["body"]))
    if not profile.get("strengths"):
        story.append(Paragraph("暂无记录。", styles["muted"]))
    story.append(Paragraph("待提升领域", styles["h2"]))
    for w in (profile.get("weaknesses") or []):
        story.append(Paragraph("• %s" % esc(w), styles["body"]))
    if not profile.get("weaknesses"):
        story.append(Paragraph("暂无记录。", styles["muted"]))

    # 4 方向推荐
    story.append(PageBreak())
    section_block(story, 4, "职业方向推荐", styles, accent,
                  subtitle="推荐口径：%s" % prof["career_hint"])
    recs = profile.get("direction_recommendations") or []
    if recs:
        rows = []
        for r in recs:
            if isinstance(r, dict):
                roles = r.get("roles")
                rows.append([r.get("rank") or "-", r.get("direction") or "-",
                             "、".join(roles) if isinstance(roles, list) else str(roles or "-"),
                             r.get("gap") or "-"])
            else:
                rows.append(["-", str(r), "-", "-"])
        story.append(table(["优先级", "方向", "典型岗位", "主要差距"], rows, [18, 34, 48, 50], accent, styles))
    else:
        story.append(Paragraph("暂无记录。", styles["muted"]))

    # 5 岗位匹配（V8：按数据来源分组；真实检索岗位含企业/薪资/链接/检索时间）
    story.append(PageBreak())
    section_block(story, 5, "岗位智能匹配", styles, accent,
                  subtitle="按数据来源分组展示；招聘信息有时效性，请通过链接核实后投递")
    jms = a.get("job_matches") or []
    if jms:
        story.append(info_box(
            "◆ 数据来源：real_search=联网真实检索（附来源/链接/检索时间）｜user_jd=用户提供 JD｜"
            "general_reference=AI 通用参考（非实时）｜simulation=模拟测试数据（仅功能演示）。"
            "检索结果中无法确认的字段一律显示“未知”，不作推断填充。", accent, styles))
        story.append(Spacer(1, 3 * mm))
        known = ("real_search", "user_jd", "general_reference", "simulation")

        def src_of(j):
            s = j.get("source")
            if s in known:
                return s
            return "user_jd" if not s else "other"

        group_defs = [("real_search", "① 真实检索岗位（联网搜索结果，时效信息）"),
                      ("user_jd", "② 用户提供 JD 的匹配分析"),
                      ("general_reference", "③ 通用参考岗位（非实时，投递前请用真实 JD 复核）"),
                      ("simulation", "④ 模拟测试数据（仅用于功能演示，非真实岗位）"),
                      ("other", "⑤ 其他来源记录")]
        for src, label in group_defs:
            g_jms = [j for j in jms if src_of(j) == src]
            if not g_jms:
                continue
            story.append(Paragraph("%s（%d 条）" % (label, len(g_jms)), styles["h2"]))
            for jm in g_jms:
                story.append(job_card(jm, accent, styles))
                story.append(Spacer(1, 3 * mm))
        story.append(Paragraph("匹配度对比图（各岗位真实总分，标签含来源标记）", styles["h2"]))
        story.append(match_bars_drawing(jms, accent))
    else:
        story.append(Paragraph("暂无岗位匹配记录（可在对话中说“帮我分析适合的岗位”生成）。", styles["muted"]))

    # 6 能力诊断（动态维度体系）
    story.append(PageBreak())
    section_block(story, 6, "就业能力诊断", styles, accent,
                  subtitle="维度体系按「%s」自适应：%s" % (prof["label"], prof["dim_desc"]))
    if assessments:
        for a_i in assessments:
            tag = "初始基线（非实测）" if a_i.get("type") == "baseline" else "实测诊断"
            pending = a_i.get("pending") or []
            a_dims = [d for d in (a_i.get("scores") or {}).keys()] or dims
            system_note = "" if set(a_dims) == set(dims) else "（本条基于通用维度体系）"
            story.append(Paragraph("%s · %s · %s（%s）%s" % (a_i.get("id") or "-", a_i.get("date") or "-",
                                                             a_i.get("role") or "-", tag, system_note), styles["h2"]))
            rows = [[d, fmt_score((a_i.get("scores") or {}).get(d), pending, d),
                     "待实测校准" if (d in pending or not isinstance((a_i.get("scores") or {}).get(d), (int, float)))
                     else ("、".join((a_i.get("evidence_digest") or [])[:2]) or "-")]
                    for d in a_dims]
            rows.append(["加权总分", a_i.get("weighted_total", "-"),
                         "按已测维度归一化" if pending else ""])
            rd = a_i.get("readiness")
            rows.append(["求职准备度", rd if rd is not None else "待测评", "单列评估，不计入能力总分"])
            story.append(table(["维度", "得分(1-5)", "证据/备注"], rows, [36, 28, 86], accent, styles))
            story.append(Spacer(1, 3 * mm))
            story.append(Paragraph("能力雷达图（仅绘制已有分数的维度）", styles["h2"]))
            story.append(radar_drawing(a_dims, a_i.get("scores") or {}, pending))
            story.append(Spacer(1, 2 * mm))
            story.append(Paragraph("维度进度条（分值 / 5）", styles["h2"]))
            story.append(progress_bars_drawing(a_dims, a_i.get("scores") or {}, pending, accent))
            story.append(Spacer(1, 3 * mm))
    else:
        story.append(Paragraph("暂无测评记录（可在对话中说“帮我诊断就业能力”实测）。", styles["muted"]))

    # 7 成长计划（含专业建议重点）
    story.append(PageBreak())
    section_block(story, 7, "个性化成长计划", styles, accent)
    story.append(info_box("◆ %s 发展建议重点：%s。" % (prof["label"], "；".join(prof["plan_topics"])), accent, styles))
    plans = a.get("growth_plans") or []
    if plans:
        for p in plans:
            label = {"7d": "短期（7天）", "30d": "中期（30天）", "90d": "长期（90天）"}.get(p.get("type"), p.get("type") or "-")
            tasks = p.get("tasks") or []
            done = sum(1 for t in tasks if t.get("status") == "done")
            rate = p.get("completion_rate")
            story.append(Paragraph("%s · 目标：%s · 进度 %s%%（%d/%d 完成）" % (
                label, esc(p.get("goal") or "-"), rate if rate is not None else 0, done, len(tasks)), styles["h2"]))
            if tasks:
                rows = [[t.get("name") or "-", {"todo": "待开始", "doing": "进行中", "done": "已完成",
                         "skipped": "已跳过"}.get(t.get("status"), t.get("status") or "-"),
                         t.get("due") or "-"] for t in tasks]
                story.append(table(["任务", "状态", "截止"], rows, [92, 22, 36], accent, styles))
            story.append(Spacer(1, 3 * mm))
    else:
        story.append(Paragraph("暂无成长计划。", styles["muted"]))

    # 8 面试记录
    story.append(PageBreak())
    section_block(story, 8, "AI模拟面试记录", styles, accent)
    ivs = a.get("interviews") or []
    if ivs:
        rows = []
        for iv in ivs:
            sc = iv.get("avg_scores", {}) or {}
            rows.append([iv.get("id") or "-", iv.get("date") or "-", iv.get("role") or "-",
                         iv.get("questions_count", "-"),
                         "逻辑%s / 专业%s / 表达%s / 完整%s" % (sc.get("逻辑", "-"), sc.get("专业度", "-"),
                                                        sc.get("表达", "-"), sc.get("完整性", "-")),
                         "；".join(iv.get("weaknesses") or []) or "-"])
        story.append(table(["ID", "日期", "岗位", "题数", "四维均分", "薄弱项"], rows,
                           [12, 20, 30, 10, 46, 32], accent, styles))
    else:
        story.append(Paragraph("暂无模拟面试记录。", styles["muted"]))
    qbs = a.get("question_banks") or []
    story.append(Paragraph("岗位专项题库", styles["h2"]))
    if qbs:
        for qb in qbs:
            qs = qb.get("questions") or []
            story.append(Paragraph("%s · %s · 共 %d 题" % (qb.get("id") or "-", qb.get("role") or "-", len(qs)),
                                   styles["body"]))
            if qs:
                rows = [[q.get("category") or "-", q.get("question") or "-", q.get("points") or "-"] for q in qs]
                story.append(table(["类别", "题目", "考察点"], rows, [22, 86, 42], accent, styles))
    else:
        story.append(Paragraph("暂无题库。", styles["muted"]))

    # 9 阶段评估
    story.append(PageBreak())
    section_block(story, 9, "阶段性成长评估", styles, accent)
    srs = a.get("stage_reports") or []
    if srs:
        rows = [[sr.get("date") or "-", sr.get("period") or "-", sr.get("summary") or "-"] for sr in srs]
        story.append(table(["日期", "阶段", "摘要"], rows, [22, 26, 102], accent, styles))
    else:
        story.append(Paragraph("暂无阶段报告。", styles["muted"]))

    # 10 综合报告
    story.append(PageBreak())
    section_block(story, 10, "综合职业成长报告", styles, accent)
    plans = a.get("growth_plans") or []
    n_plan, n_iv, n_jm, n_asm = len(plans), len(ivs), len(jms), len(assessments)
    latest_total = latest_as.get("weighted_total") if latest_as else None
    latest_type = "初始基线（非实测）" if (latest_as or {}).get("type") == "baseline" else "实测"
    best_jm = max([j for j in jms if isinstance(j.get("total"), (int, float))],
                  key=lambda j: j["total"], default=None)
    main_role = (a.get("target_roles") or ["未设定"])[0]
    lines = [
        "1. 专业定位：你被适配为「%s」，%s。当前主攻方向为「%s」。" % (
            prof["label"], prof["tagline"], esc(main_role)),
        "2. 数据积累：档案已有岗位匹配评估 %d 份、能力测评 %d 份（最近一次为%s）、成长计划 %d 份、模拟面试 %d 场。" % (
            n_jm, n_asm, latest_type, n_plan, n_iv),
    ]
    if best_jm:
        ent = esc(best_jm.get("enterprise")) or ""
        role_txt = ("%s · %s" % (ent, esc(best_jm.get("role") or "-"))) if ent else esc(best_jm.get("role") or "-")
        src_txt = SOURCE_LABEL.get(best_jm.get("source"), "档案记录")
        lines.append("3. 岗位匹配：匹配度最高的岗位为「%s」（%s分，%s级，来源：%s）。" % (
            role_txt, best_jm.get("total"), best_jm.get("level"), src_txt))
    if isinstance(latest_total, (int, float)):
        pending_txt = ("、".join((latest_as.get("pending") or [])) if (latest_as.get("pending") or []) else "全部维度均已评分")
        lines.append("4. 能力水平：最近一次%s加权总分 %s / 5；待补全维度：%s。" % (latest_type, latest_total, pending_txt))
    todo_count = sum(1 for p in plans for t in (p.get("tasks") or []) if t.get("status") in ("todo", "doing"))
    lines.append("5. 待办与建议：共 %d 项任务待开始或进行中；%s类发展应重点关注：%s。完成情况可随时打卡，档案与 PDF 将同步更新。" % (
        todo_count, prof["label"], "；".join(prof["plan_topics"][:2])))
    for line in lines:
        story.append(Paragraph(line, styles["body"]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("本报告所有分数与结论均取自成长档案真实记录，未进行任何编造；"
                           "缺失项以“待测评/暂无记录”呈现。", styles["muted"]))


def normalize_archive(data):
    """防御性归一化：字段类型损坏时降级为空值并告警，避免构建崩溃（不改变正常档案）。"""
    warns = []
    if not isinstance(data, dict):
        return ["顶层非对象，已重置为空档案"], {"user": {}, "profile": {}}
    if not isinstance(data.get("user"), dict):
        data["user"] = {}; warns.append("user→{}")
    if not isinstance(data.get("profile"), dict):
        data["profile"] = {}; warns.append("profile→{}")
    if not isinstance(data.get("target_roles"), list):
        data["target_roles"] = []; warns.append("target_roles→[]")
    for k in ("job_matches", "assessments", "growth_plans", "question_banks",
              "interviews", "resume_reviews", "stage_reports"):
        if not isinstance(data.get(k), list):
            data[k] = []; warns.append("%s→[]" % k)
        else:
            data[k] = [x for x in data[k] if isinstance(x, dict)]
    for a_i in data.get("assessments", []):
        if not isinstance(a_i.get("scores"), dict):
            a_i["scores"] = {}; warns.append("assessments[].scores→{}")
        if not isinstance(a_i.get("pending"), list):
            a_i["pending"] = []; warns.append("assessments[].pending→[]")
    for qb in data.get("question_banks", []):
        if not isinstance(qb.get("questions"), list):
            qb["questions"] = []; warns.append("question_banks[].questions→[]")
    for gp in data.get("growth_plans", []):
        if not isinstance(gp.get("tasks"), list):
            gp["tasks"] = []; warns.append("growth_plans[].tasks→[]")
    for iv in data.get("interviews", []):
        if not isinstance(iv.get("avg_scores"), dict):
            iv["avg_scores"] = {}; warns.append("interviews[].avg_scores→{}")
        if not isinstance(iv.get("weaknesses"), list):
            iv["weaknesses"] = []; warns.append("interviews[].weaknesses→[]")
    for jm in data.get("job_matches", []):
        if not isinstance(jm.get("scores"), dict):
            jm["scores"] = {}; warns.append("job_matches[].scores→{}")
        if not isinstance(jm.get("search_meta"), dict):
            jm["search_meta"] = {}; warns.append("job_matches[].search_meta→{}")
        for lk in ("advantages", "gaps"):
            if not isinstance(jm.get(lk), list):
                jm[lk] = []; warns.append("job_matches[].%s→[]" % lk)
    return warns, data


# ---------------- 主流程 ----------------
def next_output_path(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    now = datetime.now()
    base = "求职进化论AI_个人职业成长档案_%s" % now.strftime("%Y%m%d_%H%M")
    path = os.path.join(out_dir, base + ".pdf")
    seq = 2
    while os.path.exists(path):
        path = os.path.join(out_dir, "%s_v%d.pdf" % (base, seq))
        seq += 1
    return path


def main(argv):
    parser = argparse.ArgumentParser(description="求职进化论AI PDF 成长档案生成（专业自适应）")
    parser.add_argument("archive", help="成长档案 JSON 路径")
    parser.add_argument("--out", default=None, help="输出目录（默认: 档案同目录/PDF成长档案）")
    parser.add_argument("--force-profile", default=None,
                        help="强制指定专业类（computer/science_lab/business/education/design/medical/general），用于测试")
    args = parser.parse_args(argv)

    try:
        with open(args.archive, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
    except Exception as e:
        print("[FAIL] 档案读取失败: %s" % e)
        return 1

    warns, data = normalize_archive(data)
    for w in warns:
        print("[WARN] 档案字段类型异常已降级: %s（建议运行 archive_tool.py validate 排查）" % w)

    if args.force_profile:
        prof = next((p for p in MAJOR_PROFILES if p["key"] == args.force_profile), GENERAL_PROFILE)
    else:
        prof = detect_profile(data)

    out_dir = args.out or os.path.join(os.path.dirname(os.path.abspath(args.archive)), "PDF成长档案")
    fonts_ok = register_fonts()
    styles = make_styles()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    story = []
    ch_title_page(data, prof, story, styles, {"now_str": now_str})
    ch_toc(story, styles)
    build_chapters(data, prof, story, styles)

    out_path = next_output_path(out_dir)
    doc = SimpleDocTemplate(out_path, pagesize=A4,
                            leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=17 * mm, bottomMargin=16 * mm,
                            title="求职进化论AI 个人职业成长档案",
                            author="求职进化论AI")
    try:
        doc.build(story, onFirstPage=page_decor, onLaterPages=page_decor)
    except Exception as e:
        print("[FAIL] PDF 构建失败: %s" % e)
        return 1

    print("[OK] PDF 已生成: %s" % out_path)
    accent_hex = "#%02X%02X%02X" % (int(prof["accent"].red * 255), int(prof["accent"].green * 255), int(prof["accent"].blue * 255))
    print("[OK] 专业适配: %s（%s）| 辅助色: %s" % (prof["label"], prof["tagline"], accent_hex))
    print("[OK] 维度体系: %s" % "、".join(prof["dims"]))
    print("[OK] 字体: %s | 文件大小: %.1f KB | 历史版本未覆盖" % (F_MAIN, os.path.getsize(out_path) / 1024.0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
