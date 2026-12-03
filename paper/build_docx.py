# -*- coding: utf-8 -*-
"""把 paper/paper.md 组装成课程论文 docx（宋体小四、1.5 倍行距、A4 2.5cm、图表按序编号）。

图暂以「缺口」占位：插入一个虚线框 + 图题，待补图时直接替换框内内容。
用法: python paper/build_docx.py <out.docx>
"""
import os
import re
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Cm, Pt, RGBColor

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paper.md")
REPO_URL = "https://github.com/Xerry073/nyc-rain-commute-viz"
STUDENT_ID = "24300240172"
STUDENT_NAME = "陈熙睿"

FIG_AFTER = {
    "3.2": [(1, "数据处理流程")],
    "3.5": [(2, "日客流的月份—星期结构"), (3, "日客流序列与 29 个标注异常日"), (4, "日级变量的 Spearman 秩相关")],
    "4.2": [(5, "压力地图的通勤流模式（08:00）"), (6, "站点 × 小时矩阵"), (7, "30 分钟可达性条形图")],
    "4.3": [(8, "站点对比：两条曲线与一张指标表"), (9, "路线规划：两站之间的逐段行程")],
    "4.4": [(10, "系统架构（L0–L6 七层）")],
    "4.5": [(11, "智能体四阶段时序")],
    "5.1": [(12, "工作日早高峰的系统整页（左：压力地图；右：全局快照、分析模块与智能体）")],
    "5.2": [(13, "系统整页：全网日内曲线的四组序列叠加在压力地图上"), (14, "同一份数据的四套口径")],
    "5.3": [(15, "跨模式雨时响应（地铁 vs 单车）")],
    "5.4": [(16, "周六与周一目的地份额散点")],
    "5.5": [(17, "系统整页：脆弱性分型的四象限（右栏）与地图选中态")],
    "5.6": [(18, "站级雨敏的空间分布")],
    "5.7": [(19, "同一会话的四种视角（乘客 / 运营 / 规划 / 研究者）")],
}

APPX = [
    ("A1", "数据面板：口径与清洗明细", "apx_panel.png"),
    ("A2", "统计诊断：六组系数的区间并置", "apx_ci.png"),
    ("A3", "OD 通勤流：走廊排名", "apx_od.png"),
    ("A4", "脆弱性模式：压力地图按脆弱性着色", "apx_vuln.png"),
    ("A5", "雨敏度模式：压力地图按站级雨敏着色", "apx_rainmode.png"),
    ("A6", "站点选中：86 St 的详情卡", "apx_station.png"),
    ("A7", "全屏压力地图：隐藏侧栏后的单视图", "apx_fullscreen.png"),
    ("A8", "暗色模式：同一视图的夜间主题", "apx_dark.png"),
    ("A9", "路径候选：同一起点的多个终点", "apx_route_opts.png"),
    ("A10", "研究者视角：带口径与显著性的回答", "apx_agent_research.png"),
]

SONG = "宋体"
HEI = "黑体"
TIMES = "Times New Roman"


def set_run_font(run, east=SONG, latin=TIMES, size=12, bold=False, color=None):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = latin
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), latin)
    rfonts.set(qn("w:hAnsi"), latin)
    rfonts.set(qn("w:eastAsia"), east)
    if color is not None:
        run.font.color.rgb = color


def add_runs(par, text, east=SONG, latin=TIMES, size=12, bold=False, color=None):
    """把 **粗体** 拆成 run。"""
    parts = re.split(r"(\*\*.+?\*\*)", text)
    for part in parts:
        if not part:
            continue
        b = bold
        t = part
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            t = part[2:-2]
            b = True
        run = par.add_run(t)
        set_run_font(run, east=east, latin=latin, size=size, bold=b, color=color)


def add_link(par, url, text=None, size=12):
    part = par.part
    r_id = part.relate_to(url, RT.HYPERLINK, is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), r_id)
    r = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rFonts = OxmlElement("w:rFonts")
    rFonts.set(qn("w:ascii"), TIMES)
    rFonts.set(qn("w:hAnsi"), TIMES)
    rFonts.set(qn("w:eastAsia"), SONG)
    rPr.append(rFonts)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(size * 2)))
    rPr.append(sz)
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    rPr.append(color)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rPr.append(u)
    r.append(rPr)
    t = OxmlElement("w:t")
    t.text = text or url
    r.append(t)
    h.append(r)
    par._p.append(h)


def clean(text):
    text = re.sub(r"〔[^〕]*〕", "", text)
    text = text.replace("★", "")
    text = text.replace("`", "")
    text = re.sub(r"图\s*(\d+)\s*）", r"图 \1）", text)
    return text.strip()


def body_par(doc, text, size=12, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=0, space_after=0):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.alignment = align
    if indent:
        pf.first_line_indent = Pt(size * 2)
    if re.match(r"^表\s*\d+", text):
        pf.keep_with_next = True
        pf.first_line_indent = Pt(0)
        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf.space_before = Pt(6)
        pf.space_after = Pt(3)
    add_runs(p, text, size=size)
    return p


def heading(doc, text, level):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    if level == 1:
        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf.space_before = Pt(6)
        pf.space_after = Pt(12)
        size = 18
    elif level == 2:
        pf.space_before = Pt(12)
        pf.space_after = Pt(6)
        pf.keep_with_next = True
        if re.match(r"^第\s*\d+\s*章", text) or (text.startswith("附录") and not text.startswith("附录 B")):
            pf.page_break_before = True
        size = 14
    else:
        pf.space_before = Pt(9)
        pf.space_after = Pt(3)
        pf.keep_with_next = True
        size = 12
    add_runs(p, text, east=HEI, latin=TIMES, size=size, bold=True)
    return p


IMAGES = {
    5: "ui_flow.png", 6: "ui_matrix.png", 7: "ui_access.png", 8: "ui_link.png",
    9: "ui_route.png", 10: "fig01_arch.png", 11: "fig06_agent.png",
    12: "ui_full_map.png", 13: "ui_full_curve.png", 14: "fig09_ladder.png",
    15: "fig10_crossmode.png", 16: "fig11_share.png", 17: "ui_full_quad.png",
    18: "fig13_rainsens.png", 19: "fig19_roles.png",
    20: "fig14_agent.png",
    1: "fig02_pipeline.png", 2: "fig03_heatmap.png", 3: "fig04_daily.png", 4: "fig05_corr.png",
}
FIGDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
WIDTH = {0: 11.0, 2: 12.0, 4: 10.5, 5: 11.5, 6: 11.0, 7: 11.0, 8: 12.0, 9: 12.0, 10: 14.5, 11: 14.5, 12: 14.5, 13: 14.5, 15: 13.0, 16: 11.5, 17: 14.5, 18: 12.8, 19: 13.2, 19: 12.5}


def figure_slot(doc, num, name, img=None, label=None):
    """有图就插图，没有就留虚线缺口 + 图题。"""
    src = os.path.join(FIGDIR, img or IMAGES.get(num, ""))
    lab = label if label is not None else num
    if os.path.exists(src):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(src, width=Cm(WIDTH.get(num, 14.5)))
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_before = Pt(2)
        cap.paragraph_format.space_after = Pt(9)
        cap.paragraph_format.line_spacing = 1.5
        r = cap.add_run(f"图 {lab}  {name}")
        set_run_font(r, size=10.5, bold=True)
        return

    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    cell.width = Cm(15.5)
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "dashed")
        el.set(qn("w:sz"), "6")
        el.set(qn("w:color"), "BFBFBF")
        borders.append(el)
    tcPr.append(borders)
    tr = tbl.rows[0]
    tr.height = Cm(6.2)
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(60)
    run = p.add_run(f"〔图 {lab} 待插入〕\n{name}")
    set_run_font(run, size=10.5, color=RGBColor(0x99, 0x99, 0x99))

    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(3)
    cap.paragraph_format.space_after = Pt(9)
    cap.paragraph_format.line_spacing = 1.5
    r = cap.add_run(f"图 {lab}  {name}")
    set_run_font(r, size=10.5, bold=True)


def add_table(doc, rows):
    header = [c.strip() for c in rows[0].strip().strip("|").split("|")]
    body = []
    for line in rows[2:]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        body.append(cells)
    ncol = len(header)
    tbl = doc.add_table(rows=len(body) + 1, cols=ncol)
    for _row in tbl.rows:
        _trPr = _row._tr.get_or_add_trPr()
        _cs = OxmlElement("w:cantSplit"); _trPr.append(_cs)
    _trPr0 = tbl.rows[0]._tr.get_or_add_trPr()
    _th = OxmlElement("w:tblHeader"); _trPr0.append(_th)
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    def cjk_len(s):
        return sum(2 if ord(ch) > 127 else 1 for ch in s)

    weights = []
    for j in range(ncol):
        longest = cjk_len(header[j])
        for row in body:
            if j < len(row):
                longest = max(longest, cjk_len(clean(row[j])))
        weights.append(max(longest, 4))
    total = sum(weights)
    avail = 15.4
    widths = [max(2.0, avail * w / total) for w in weights]
    for j, w in enumerate(widths):
        tbl.columns[j].width = Cm(w)
    for j, h in enumerate(header):
        cell = tbl.cell(0, j)
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.15
        add_runs(p, clean(h), size=10.5, bold=True)
        shade = OxmlElement("w:shd")
        shade.set(qn("w:fill"), "EDF1F5")
        cell._tc.get_or_add_tcPr().append(shade)
    for i, row in enumerate(body, start=1):
        for j in range(ncol):
            txt = clean(row[j]) if j < len(row) else ""
            cell = tbl.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = 1.15
            add_runs(p, txt, size=10.5)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(6)
    sp.paragraph_format.line_spacing = 1.5


def add_page_number(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    run._element.addnext(fld)
    set_run_font(run, size=9)


def cover_page(doc):
    for _ in range(3):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.5

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(24)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.line_spacing = 1.3
    add_runs(p, "降雨如何重塑城市通勤的时间格局？", east=HEI, size=22, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(72)
    p.paragraph_format.line_spacing = 1.5
    add_runs(p, "——纽约地铁的多源时空可视化与智能体辅助", east=SONG, size=14)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.5
    add_runs(p, STUDENT_NAME, east=SONG, size=14)

    for text in (f"学号：{STUDENT_ID}", "课程：数据可视化与智能交互", "2026 年 12 月 3 日"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.5
        add_runs(p, text, east=SONG, size=12)

    doc.add_page_break()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(PATH), "论文.docx")
    with open(PATH, encoding="utf-8") as f:
        lines = f.read().splitlines()

    # 封面已含题目与副标题；正文从摘要开始，避免第二页重复标题
    for idx, line in enumerate(lines):
        if line.strip().startswith("## 摘要"):
            lines = lines[idx:]
            break

    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21)
    sec.page_height = Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.5)
    sec.top_margin = sec.bottom_margin = Cm(2.5)
    add_page_number(sec)

    style = doc.styles["Normal"]
    style.font.name = TIMES
    style.font.size = Pt(12)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), SONG)

    cover_page(doc)

    i = 0
    skip_section = False
    cur_fig_key = None
    in_bib = False
    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()

        # 进入下一个标题 / 分隔线时，先把上一节的图位补上
        if cur_fig_key in FIG_AFTER and (line.startswith("#") or line.strip() == "---" or i >= len(lines) - 1):
            for num, name in FIG_AFTER[cur_fig_key]:
                figure_slot(doc, num, name)
            cur_fig_key = None

        i += 1

        if line.startswith("# ") and not line.startswith("## "):
            heading(doc, clean(line[2:]), 1)
            continue
        if line.startswith("## "):
            text = clean(line[3:])
            if text.startswith("图表清单"):
                skip_section = True
                cur_fig_key = None
                continue
            if text.startswith("——"):
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_after = Pt(10)
                p.paragraph_format.line_spacing = 1.5
                add_runs(p, text, east=SONG, size=15)
                continue
            if text.startswith("参考文献"):
                in_bib = True
            skip_section = False
            cur_fig_key = None
            heading(doc, text, 2)
            continue
        if line.startswith("### "):
            text = clean(line[4:])
            key = text.split(" ")[0][:3]
            cur_fig_key = key if key[:1].isdigit() else None
            heading(doc, text, 3)
            continue

        if skip_section:
            continue

        stripped = line.strip()

        if not stripped:
            continue

        if stripped == "---":
            continue

        if stripped.startswith(">"):
            content = stripped[1:].strip()
            if content.startswith("**How Does Rain"):
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_after = Pt(18)
                p.paragraph_format.line_spacing = 1.3
                add_runs(p, clean(content).replace("**", ""), east=SONG, latin=TIMES, size=10.5)
            continue

        if stripped.startswith("|"):
            block = [stripped]
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            add_table(doc, block)
            continue

        if in_bib and re.match(r"^\[\d+\]", stripped):
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.line_spacing = 1.3
            pf.left_indent = Pt(24)
            pf.first_line_indent = Pt(-24)
            pf.space_after = Pt(0)
            pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            add_runs(p, cleaned_bib(stripped), size=10.5)
            continue

        if stripped.startswith("- "):
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.line_spacing = 1.5
            pf.left_indent = Pt(24)
            pf.first_line_indent = Pt(0)
            pf.space_after = Pt(2)
            add_runs(p, clean(stripped[2:]), size=12)
            continue

        body_par(doc, clean(stripped))

    for lab, name, fn in APPX:
        figure_slot(doc, 0, name, img=fn, label=lab)

    heading(doc, "附录 B 代码与数据", 2)
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_after = Pt(2)
    add_runs(p, "代码、处理后的数据与网页：", size=12)
    add_link(p, REPO_URL, REPO_URL, size=12)
    body_par(
        doc,
        "仓库包含 agent/、pipeline/、web/、data/processed/ 与论文图表。原始 Citi Bike 压缩包共 1.56 GB，不进入仓库；下载与重建命令见仓库 README。",
        indent=True,
    )

    doc.save(out)
    print("saved", out)


def cleaned_bib(text):
    text = re.sub(r"\s*DOI:.*$", "", text)
    return text.replace("**", "")


if __name__ == "__main__":
    main()
