"""Fill the IEEE Transactions Word template ("Final IEEE format_template.docx") with the paper of Project #27.

Usage:  python literature/build_final.py          (system Python with python-docx and lxml)
Input:  Final IEEE format_template.docx, literature/paper_content.py, literature/refs.json,
        literature/figures/*.png (python literature/figures.py), results/analysis/main/*.csv
Output: IEEE_Term_Project_Report_27_final.docx

The template's front matter is kept (title frame, author line, first-page footnote, one-column section
break, abstract and index-term paragraphs) and its guidance text is replaced. The body after the index
terms is rebuilt from clones of the template's own paragraphs: Heading 1/2, body text, drop cap, bullet
list, table caption lines, reference heading and the numbered reference list ([n] numbering comes from the
template's list definition).
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_report as br  # noqa: E402  (citation, reference and run helpers)
import paper_content as pc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "Final IEEE format_template.docx"
OUT = ROOT / "IEEE_Term_Project_Report_27_final.docx"
REFS = ROOT / "literature" / "refs.json"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
FIG_WIDTH = Cm(8.5)


# ------------------------------------------------------------------------------------------ numbering
def float_numbers():
    """{T:name} -> Roman numeral and {F:name} -> arabic number, by order of the blocks."""
    tabs, figs = {}, {}
    for kind, name in pc.BLOCKS:
        if kind == "table":
            tabs[name] = ROMAN[len(tabs)]
        elif kind in ("fig", "listing"):
            figs[name] = str(len(figs) + 1)
    return tabs, figs


TABS, FIGS = float_numbers()
TABLES = pc.tables()


def resolve(text: str) -> str:
    def repl(m):
        kind, name = m.group(1), m.group(2)
        if kind == "T":
            if name not in TABS:
                sys.exit(f"unknown table reference {name}")
            return f"Table {TABS[name]}"
        if name not in FIGS:
            sys.exit(f"unknown figure reference {name}")
        return f"Fig. {FIGS[name]}"
    return re.sub(r"\{([TF]):(\w+)\}", repl, text)


def all_texts():
    """Every text of the body in document order (citations are numbered by first appearance)."""
    for kind, val in pc.BLOCKS:
        if kind == "table":
            yield TABLES[val]["title"]
            for row in TABLES[val]["rows"]:
                yield from row
        elif kind in ("fig", "listing"):
            continue
        else:
            yield val


def citation_numbers(valid):
    order = []
    for t in all_texts():
        for k in br.cite_keys(t):
            if k not in valid:
                sys.exit(f"unknown citation key: {k}")
            if k not in order:
                order.append(k)
    unused = set(valid) - set(order)
    if unused:
        sys.exit(f"references never cited: {sorted(unused)}")
    return {k: i + 1 for i, k in enumerate(order)}, order


def check_float_refs():
    """Every table and figure is referred to in the text before (or right at) its position."""
    seen = set()
    for kind, val in pc.BLOCKS:
        if kind in ("table", "fig", "listing"):
            key = ("T:" if kind == "table" else "F:") + val
            if key not in seen:
                sys.exit(f"{key} is placed before it is referred to in the text")
        else:
            seen.update(m.group(1) + ":" + m.group(2) for m in re.finditer(r"\{([TF]):(\w+)\}", val))


# ------------------------------------------------------------------------------------------ xml helpers
def strip_content(el):
    """Remove runs, hyperlinks, bookmarks and proofing marks; keep pPr."""
    for child in list(el):
        if child.tag != qn("w:pPr"):
            el.remove(child)


def set_ind(el, left, hanging):
    ppr = el.find(qn("w:pPr"))
    ind = ppr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        ppr.append(ind)
    for a in list(ind.attrib):
        del ind.attrib[a]
    ind.set(qn("w:left"), str(left))
    ind.set(qn("w:hanging"), str(hanging))
    set_ppr(el)


def set_ppr(el, *, ind_first=None, jc=None, keep_next=None, keep_lines=None, spacing=None):
    ppr = el.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr")
        el.insert(0, ppr)
    if keep_lines and ppr.find(qn("w:keepLines")) is None:
        ppr.insert(0, OxmlElement("w:keepLines"))
    if ind_first is not None:
        ind = ppr.find(qn("w:ind"))
        if ind is None:
            ind = OxmlElement("w:ind")
            ppr.append(ind)
        for a in ("w:firstLine", "w:hanging"):
            if ind.get(qn(a)) is not None:
                del ind.attrib[qn(a)]
        ind.set(qn("w:firstLine"), str(ind_first))
    if jc is not None:
        j = ppr.find(qn("w:jc"))
        if j is None:
            j = OxmlElement("w:jc")
            ppr.append(j)
        j.set(qn("w:val"), jc)
    if keep_next:
        if ppr.find(qn("w:keepNext")) is None:
            ppr.insert(0, OxmlElement("w:keepNext"))
    if spacing is not None:
        sp = ppr.find(qn("w:spacing"))
        if sp is None:
            sp = OxmlElement("w:spacing")
            ppr.append(sp)
        for k, v in spacing.items():
            sp.set(qn(f"w:{k}"), str(v))
    # schema order matters for Word: re-sort the children of pPr
    order = ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr",
             "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap",
             "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd",
             "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc",
             "textDirection", "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr",
             "sectPr", "pPrChange"]
    kids = list(ppr)
    kids.sort(key=lambda e: order.index(etree.QName(e).localname) if etree.QName(e).localname in order else 99)
    for k in kids:
        ppr.remove(k)
        ppr.append(k)


def paragraph_border(el, sides):
    ppr = el.find(qn("w:pPr"))
    bdr = ppr.find(qn("w:pBdr"))
    if bdr is not None:
        ppr.remove(bdr)
    bdr = OxmlElement("w:pBdr")
    for side in sides:
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), "4")
        b.set(qn("w:space"), "1")
        b.set(qn("w:color"), "auto")
        bdr.append(b)
    ppr.append(bdr)
    set_ppr(el)  # re-sort


# ------------------------------------------------------------------------------------------ writer
class Writer:
    def __init__(self, doc, protos, anchor, num):
        self.doc, self.protos, self.cur, self.num = doc, protos, anchor, num

    def par(self, proto):
        el = copy.deepcopy(self.protos[proto])
        strip_content(el)
        self.cur.addnext(el)
        self.cur = el
        return Paragraph(el, self.doc._body)

    def text(self, p, text, size=None):
        n = len(p.runs)
        br.add_markup_runs(p, br.render_cites(resolve(text), self.num), size=size)
        for r in p.runs[n:]:  # inline code one point smaller than the 10 pt body text
            if r.font.name == "Consolas" and size is None:
                r.font.size = Pt(9)

    # blocks
    def h1(self, text):
        p = self.par("h1")
        p.add_run(text)

    def h2(self, text):
        p = self.par("h2")
        p.add_run(text)

    def drop(self, text):
        first, rest = text[0], text[1:]
        word = re.match(r"\w*", rest).group(0)
        el = copy.deepcopy(self.protos["drop"])
        for t in el.iter(qn("w:t")):
            t.text = first
        self.cur.addnext(el)
        self.cur = el
        p = self.par("dropcont")
        r = p.add_run(word.upper())
        r.font.small_caps = True
        self.text(p, rest[len(word):])

    def p(self, text):
        self.text(self.par("body"), text)

    def pl(self, text):
        """Body paragraph aligned left (for text with long unbreakable paths)."""
        p = self.par("body")
        set_ppr(p._p, jc="left")
        self.text(p, text)

    def bullet(self, text):
        p = self.par("bullet")
        set_ind(p._p, left=380, hanging=200)
        self.text(p, text)

    def caption_lines(self, number, title):
        a = self.par("tcap1")
        set_ppr(a._p, ind_first=0, keep_next=True, keep_lines=True, spacing={"before": 160})
        a.add_run(f"TABLE {number}")
        b = self.par("tcap2")
        set_ppr(b._p, ind_first=0, keep_next=True, keep_lines=True, spacing={"after": 60})
        r = b.add_run(br.render_cites(title, self.num))
        r.font.small_caps = True

    def table(self, name):
        spec = TABLES[name]
        rows, widths, align = spec["rows"], spec["widths"], spec["align"]
        size = spec.get("size", 7.5)
        self.caption_lines(TABS[name], spec["title"])
        t = self.doc.add_table(rows=len(rows), cols=len(rows[0]))
        tbl = t._tbl
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        tblpr = tbl.tblPr
        for tag in ("w:tblStyle", "w:tblBorders", "w:tblLayout", "w:tblCellMar"):
            old = tblpr.find(qn(tag))
            if old is not None:
                tblpr.remove(old)
        borders = OxmlElement("w:tblBorders")
        for side in ("top", "bottom"):
            b = OxmlElement(f"w:{side}")
            b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "8"); b.set(qn("w:space"), "0")
            b.set(qn("w:color"), "auto")
            borders.append(b)
        for side in ("left", "right", "insideH", "insideV"):
            b = OxmlElement(f"w:{side}")
            b.set(qn("w:val"), "nil")
            borders.append(b)
        tblpr.append(borders)
        layout = OxmlElement("w:tblLayout"); layout.set(qn("w:type"), "fixed"); tblpr.append(layout)
        mar = OxmlElement("w:tblCellMar")
        for side, v in (("top", 10), ("left", 45), ("bottom", 10), ("right", 45)):
            m = OxmlElement(f"w:{side}"); m.set(qn("w:w"), str(v)); m.set(qn("w:type"), "dxa"); mar.append(m)
        tblpr.append(mar)
        last_total = spec.get("total", False)
        for i, row in enumerate(rows):
            tr = t.rows[i]
            trpr = tr._tr.get_or_add_trPr()
            cant = OxmlElement("w:cantSplit"); trpr.append(cant)
            if i == 0:
                hdr = OxmlElement("w:tblHeader"); trpr.append(hdr)
            for j, val in enumerate(row):
                c = t.cell(i, j)
                c.width = Cm(widths[j])
                cp = c.paragraphs[0]
                pf = cp.paragraph_format
                pf.space_after = Pt(0); pf.space_before = Pt(0); pf.first_line_indent = Pt(0)
                pf.keep_with_next = i < len(rows) - 1
                cp.alignment = WD_ALIGN_PARAGRAPH.LEFT if align[j] == "l" else WD_ALIGN_PARAGRAPH.CENTER
                br.add_markup_runs(cp, br.render_cites(str(val), self.num), size=size)
                rule = None
                if i == 0:
                    rule = "bottom"
                elif last_total and i == len(rows) - 1:
                    rule = "top"
                if rule:
                    tcpr = c._tc.get_or_add_tcPr()
                    tcb = OxmlElement("w:tcBorders")
                    b = OxmlElement(f"w:{rule}")
                    b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "4"); b.set(qn("w:space"), "0")
                    b.set(qn("w:color"), "auto")
                    tcb.append(b)
                    tcpr.append(tcb)
        self.cur.addnext(tbl)
        self.cur = tbl
        sp = self.par("body")
        set_ppr(sp._p, spacing={"before": 0, "after": 0, "line": 120, "lineRule": "exact"})

    def fig(self, name):
        fname, caption = pc.FIGS[name]
        p = self.par("body")
        set_ppr(p._p, ind_first=0, jc="center", keep_next=True, spacing={"before": 120, "line": 240,
                                                                         "lineRule": "auto"})
        p.add_run().add_picture(str(pc.FIGURES / fname), width=FIG_WIDTH)
        self.figure_caption(FIGS[name], caption)

    def figure_caption(self, number, caption):
        c = self.par("body")
        set_ppr(c._p, ind_first=0, jc="both", spacing={"before": 40, "after": 160})
        self.text(c, f"Fig. {number}. ", size=8)
        self.text(c, caption, size=8)

    def listing(self, name):
        spec = pc.LISTINGS[name]
        lines = spec["lines"]
        for i, line in enumerate(lines):
            p = self.par("body")
            set_ppr(p._p, ind_first=0, jc="left", keep_next=True,
                    spacing={"before": 80 if i == 0 else 0, "after": 0, "line": 170, "lineRule": "exact"})
            r = p.add_run(line if line else "\u00a0")
            r.font.size = Pt(6.5)
            r.font.name = "Courier New"
            r._element.rPr.rFonts.set(qn("w:hAnsi"), "Courier New")
            r._element.rPr.rFonts.set(qn("w:cs"), "Courier New")
            if line.startswith("#"):
                r.italic = True
            sides = (["top"] if i == 0 else []) + (["bottom"] if i == len(lines) - 1 else [])
            if sides:
                paragraph_border(p._p, sides)
        self.figure_caption(FIGS[name], spec["caption"])

    def write(self, blocks):
        for kind, val in blocks:
            getattr(self, kind)(val)


# ------------------------------------------------------------------------------------------ front matter
def set_runs(p, keep: int, texts: dict[int, str]):
    """Keep the first `keep` runs, set texts by index, remove all later runs and hyperlinks."""
    runs = p._p.findall(qn("w:r"))
    for i, txt in texts.items():
        ts = runs[i].findall(qn("w:t"))
        ts[0].text = txt
        ts[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        for t in ts[1:]:
            runs[i].remove(t)
    for el in list(p._p):
        if el.tag == qn("w:hyperlink") or (el.tag == qn("w:r") and el not in runs[:keep]):
            p._p.remove(el)
        elif el.tag in (qn("w:proofErr"),):
            p._p.remove(el)


def remove_footnote(doc, P):
    """Drop the first-page footnote (its reference run in paragraph 5 and its text in footnotes.xml)."""
    for r in P[5]._p.findall(qn("w:r")):
        if r.find(qn("w:footnoteReference")) is not None:
            P[5]._p.remove(r)
    part = next(p for p in doc.part.package.parts if str(p.partname) == "/word/footnotes.xml")
    root = part.element if hasattr(part, "element") else etree.fromstring(part.blob)
    for f in root.findall(f"{{{W}}}footnote"):
        if f.get(f"{{{W}}}id") == "1":
            root.remove(f)
    if not hasattr(part, "element"):
        part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def page_number_header(doc):
    """Keep only the PAGE field paragraph of the header."""
    for s in doc.sections:
        if s.header.is_linked_to_previous:
            continue
        for p in s.header.paragraphs:
            if "PAGE" not in p._p.xml:
                p._p.getparent().remove(p._p)


def author_block(doc, P):
    """Author name (template line), then affiliation and e-mail / ORCID lines in the same centered style."""
    set_runs(P[2], 1, {0: pc.AUTHOR})
    cur = P[2]._p
    for parts in ([(pc.AFFILIATION, None)],
                  [(pc.EMAIL, "mailto:" + pc.EMAIL), ("   ORCID: ", None),
                   (pc.ORCID, "https://orcid.org/" + pc.ORCID)]):
        el = copy.deepcopy(P[2]._p)
        strip_content(el)
        cur.addnext(el)
        cur = el
        line = Paragraph(el, doc._body)
        for text, url in parts:
            if url:
                br.add_hyperlink(line, url, text, size=9)
            else:
                r = line.add_run(text)
                r.font.size = Pt(9)


# ------------------------------------------------------------------------------------------ main
def main():
    check_float_refs()
    refs = json.loads(REFS.read_text(encoding="utf-8"))
    num, order = citation_numbers([r["key"] for r in refs])
    doc = docx.Document(str(TEMPLATE))
    P = doc.paragraphs
    expect = {0: "Preparation of Articles", 6: "Abstract", 8: "Index Terms", 10: "I. INTRODUCTION",
              11: "T", 13: "This template is a guide", 16: "punctuation", 35: "A. Abbreviations",
              39: "TABLE I", 40: "This is a Sample", 125: "References", 133: "J. U. Duncombe"}
    for i, s in expect.items():
        if not P[i].text.startswith(s):
            sys.exit(f"template changed: paragraph {i} is {P[i].text[:40]!r}")
    protos = {k: copy.deepcopy(P[i]._p) for k, i in
              [("h1", 10), ("h2", 35), ("body", 13), ("drop", 11), ("dropcont", 12), ("bullet", 16),
               ("tcap1", 39), ("tcap2", 40), ("refhead", 125), ("ref", 133)]}

    # front matter
    set_runs(P[0], 1, {0: pc.TITLE})
    set_runs(P[6], 3, {2: pc.ABSTRACT})
    set_runs(P[8], 2, {1: "\u2014" + pc.INDEX_TERMS})
    remove_footnote(doc, P)
    page_number_header(doc)
    body = doc.element.body
    first_body, anchor = P[10]._p, P[9]._p
    author_block(doc, P)  # inserts paragraphs, so P indexes are not used after this

    # remove the template body (guidance text, sample references, biographies)
    el = first_body
    while el is not None:
        nxt = el.getnext()
        if el.tag != qn("w:sectPr"):
            body.remove(el)
        el = nxt

    w = Writer(doc, protos, anchor, num)
    w.write(pc.BLOCKS)

    # references
    rh = w.par("refhead")
    r = rh.add_run("References")
    r.font.small_caps = True
    for line in br.ieee_reference_strings(order):
        p = w.par("ref")
        set_ind(p._p, left=420, hanging=420)  # room for two-digit [nn] labels
        line = re.sub(r"^\[\d+\]\s*", "", line)
        line = re.sub(r'"([^"]*)"', "\u201c\\1\u201d", line)  # IEEE uses curly quotes around titles
        br.write_reference(p, line, size=8)

    cp = doc.core_properties
    cp.title, cp.author, cp.last_modified_by, cp.subject = pc.TITLE, pc.AUTHOR, pc.AUTHOR, ""
    cp.keywords, cp.comments = pc.INDEX_TERMS.rstrip("."), ""
    doc.save(str(OUT))
    print(f"saved {OUT.name}: {len(order)} references, {len(TABS)} tables, {len(FIGS)} figures")


if __name__ == "__main__":
    main()
