import math
#!/usr/bin/env python3
"""
PocketQuant (포켓퀀트) — Zero-dependency Static Blog Generator for Cloudflare Pages.
SEO + GEO (AI Search Optimization): OpenGraph, JSON-LD BlogPosting & FAQPage,
sitemap.xml, robots.txt, rss.xml, llms.txt, AdSense slots & legal pages.
"""
import calendar
import hashlib
import datetime
import html
import json
import os
import re
import shutil

SITE = {
    "name": "PocketQuant",
    "name_ko": "포켓퀀트",
    "tagline": "AI·파이썬 퀀트 자동화 · 직장인 데이터 실험실",
    "description": "AI와 파이썬을 활용해 매매 규칙 백테스트, 자동화 봇 실험, 실전 복기 데이터를 투명하게 기록하는 포켓퀀트(PocketQuant) 연구소입니다.",
    "author": "PocketQuant",
    "base_url": os.getenv("SITE_URL", "https://pocketquantlab.com").rstrip("/"),
    "email": "contact@pocketquantlab.com",
    "adsense_client": os.getenv("ADSENSE_CLIENT", "ca-pub-2395600840955595"),
    "lang": "ko",
}

CATEGORIES = {
    "backtest": {"label": "투자 규칙 백테스트", "icon": "", "color": "#2563eb"},
    "review": {"label": "AI 봇 실전 복기", "icon": "", "color": "#059669"},
    "automation": {"label": "AI 자동화 노트", "icon": "", "color": "#7c3aed"},
}

ROOT = os.path.dirname(os.path.abspath(__file__))
POSTS_DIR = os.path.join(ROOT, "posts")
IMAGES_DIR = os.path.join(ROOT, "images")
DIST_DIR = os.path.join(ROOT, "dist")


def parse_frontmatter(raw: str):
    if not raw.startswith("---"):
        return {}, raw
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return {}, raw
    meta = {}
    for line in parts[1].strip().splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k == "tags":
            meta[k] = [t.strip() for t in v.strip("[]").split(",") if t.strip()]
        else:
            meta[k] = v
    return meta, parts[2].strip()


def inline_md(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', text)
    text = re.sub(r"\[([^\]]+)\]\((/[^)]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)
    return text


def md_to_html(md: str):
    lines = md.splitlines()
    out = []
    toc = []
    faqs = []
    i = 0
    in_code = False
    code_buf = []

    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            if in_code:
                out.append(f"<pre><code>{html.escape(chr(10).join(code_buf))}</code></pre>")
                code_buf = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue
        if in_code:
            code_buf.append(line)
            i += 1
            continue

        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        if stripped in ("---", "***", "___"):
            out.append("<hr />")
            i += 1
            continue

        # Image block ![alt](src)
        im = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if im:
            alt, src = im.group(1).strip(), im.group(2).strip()
            cap = f"<figcaption>{html.escape(alt)}</figcaption>" if alt else ""
            dim_attrs = ""
            if src.startswith("/images/"):
                img_fs = os.path.join(ROOT, src.lstrip("/"))
                if os.path.exists(img_fs):
                    try:
                        if img_fs.lower().endswith(".svg"):
                            head = open(img_fs, encoding="utf-8", errors="ignore").read(600)
                            vb = re.search(r'viewBox="\s*[\d.]+\s+[\d.]+\s+([\d.]+)\s+([\d.]+)\s*"', head)
                            if vb:
                                iw, ih = int(round(float(vb.group(1)))), int(round(float(vb.group(2))))
                                dim_attrs = f' width="{iw}" height="{ih}" style="aspect-ratio:{iw}/{ih};"'
                        else:
                            from PIL import Image
                            with Image.open(img_fs) as im:
                                iw, ih = im.size
                            dim_attrs = f' width="{iw}" height="{ih}" style="aspect-ratio:{iw}/{ih};"'
                    except Exception:
                        dim_attrs = ""
            out.append(f'<figure class="chart-fig"><img src="{html.escape(src)}" alt="{html.escape(alt)}"{dim_attrs} decoding="async" />{cap}</figure>')
            i += 1
            continue

        m = re.match(r"^(#{2,3})\s+(.+)$", stripped)
        if m:
            lvl = len(m.group(1))
            title = m.group(2).strip()
            hid = f"sec-{len(toc)+1}"
            toc.append((lvl, hid, title))
            out.append(f'<h{lvl} id="{hid}">{inline_md(title)}</h{lvl}>')
            i += 1
            continue

        if "|" in stripped and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:\-\|]+\|?\s*$", lines[i + 1].strip()):
            hdrs = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and "|" in lines[i].strip() and lines[i].strip():
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            th_html = "".join(f"<th>{inline_md(h)}</th>" for h in hdrs)
            tb_html = "".join(
                "<tr>" + "".join(f"<td>{inline_md(c)}</td>" for c in r) + "</tr>"
                for r in rows
            )
            out.append(f'<div class="table-wrap"><table><thead><tr>{th_html}</tr></thead><tbody>{tb_html}</tbody></table></div>')
            continue

        if stripped.startswith(">"):
            bq = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                bq.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append("<blockquote>" + "<br />".join(inline_md(x) for x in bq) + "</blockquote>")
            continue

        if stripped.startswith("Q:"):
            q = stripped[2:].strip()
            a_lines = []
            i += 1
            while i < len(lines) and lines[i].strip().startswith("A:"):
                a_lines.append(lines[i].strip()[2:].strip())
                i += 1
            a = " ".join(a_lines)
            if q and a:
                faqs.append((q, a))
                out.append(f'<div class="faq-item"><div class="faq-q">Q. {inline_md(q)}</div><div class="faq-a">{inline_md(a)}</div></div>')
            continue

        if re.match(r"^[-*]\s+", stripped):
            items = []
            while i < len(lines) and re.match(r"^\s*[-*]\s+", lines[i]):
                items.append(re.sub(r"^\s*[-*]\s+", "", lines[i]).strip())
                i += 1
            out.append("<ul>" + "".join(f"<li>{inline_md(it)}</li>" for it in items) + "</ul>")
            continue

        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < len(lines) and re.match(r"^\s*\d+\.\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+\.\s+", "", lines[i]).strip())
                i += 1
            out.append("<ol>" + "".join(f"<li>{inline_md(it)}</li>" for it in items) + "</ol>")
            continue

        p_lines = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if not nxt or nxt.startswith(("#", ">", "```", "-", "*", "Q:", "![")) or re.match(r"^\d+\.\s+", nxt) or "|" in nxt:
                break
            p_lines.append(nxt)
            i += 1
        out.append("<p>" + " ".join(inline_md(x) for x in p_lines) + "</p>")

    return "\n".join(out), toc, faqs


CSS = """
:root {
  --bg: #ffffff;
  --bg-soft: #f8fafc;
  --border: #e2e8f0;
  --text: #0f172a;
  --text-2: #475569;
  --text-3: #64748b;
  --accent: #2563eb;
  --accent-soft: #eff6ff;
  --radius: 12px;
}
* { box-sizing: border-box; }
html { overflow-y: scroll; scrollbar-gutter: stable; }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font-family: 'Pretendard', -apple-system, BlinkMacSystemFont, 'Apple SD Gothic Neo', 'Noto Sans KR', sans-serif;
  line-height: 1.75; -webkit-font-smoothing: antialiased;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.wrap { max-width: 860px; margin: 0 auto; padding: 0 20px; }
header.site-header {
  position: sticky; top: 0; z-index: 20;
  background: rgba(255,255,255,0.94); backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--border);
}
.header-inner {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; padding: 14px 20px; max-width: 860px; margin: 0 auto; flex-wrap: wrap;
}
.brand { display: flex; align-items: center; gap: 8px; font-weight: 800; font-size: 18px; color: var(--text); }
.brand:hover { text-decoration: none; }
.brand-badge {
  font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 999px;
  background: var(--accent-soft); color: var(--accent);
}
nav.top-nav { display: flex; gap: 16px; font-size: 14px; font-weight: 600; }
nav.top-nav a { color: var(--text-2); }
nav.top-nav a:hover { color: var(--accent); text-decoration: none; }

.hero {
  margin: 28px 0 24px; padding: 28px 24px; border-radius: var(--radius);
  background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%); color: #f8fafc;
}
.hero h1 { margin: 0 0 8px; font-size: 26px; line-height: 1.3; }
.hero p { margin: 0; color: #cbd5e1; font-size: 15px; }

.cat-bar { display: flex; gap: 8px; flex-wrap: wrap; margin: 18px 0 20px; }
.cat-btn {
  padding: 7px 14px; border-radius: 999px; border: 1px solid var(--border);
  background: #fff; color: var(--text-2); font-size: 13px; font-weight: 600; cursor: pointer;
}
.cat-btn.active { background: var(--text); color: #fff; border-color: var(--text); }

.post-grid { display: flex; flex-direction: column; gap: 16px; margin-bottom: 48px; }
.post-card {
  display: block; padding: 22px; border: 1px solid var(--border); border-radius: var(--radius);
  background: #fff; transition: border-color .15s, box-shadow .15s; color: inherit;
}
.post-card:hover { border-color: #93c5fd; box-shadow: 0 6px 20px rgba(15,23,42,0.06); text-decoration: none; }
.post-meta { display: flex; gap: 10px; align-items: center; font-size: 12.5px; color: var(--text-3); margin-bottom: 8px; flex-wrap: wrap; }
.cat-pill { font-size: 11.5px; font-weight: 700; padding: 2px 9px; border-radius: 999px; background: var(--accent-soft); color: var(--accent); }
.post-card h2 { margin: 0 0 8px; font-size: 19px; line-height: 1.4; color: var(--text); }
.post-card p { margin: 0; font-size: 14.5px; color: var(--text-2); }

article.post { padding: 28px 0 48px; }
article.post h1 { font-size: 28px; line-height: 1.35; margin: 10px 0 12px; letter-spacing: -0.02em; }
.article-summary {
  padding: 16px 18px; border-radius: var(--radius); background: var(--accent-soft);
  border-left: 4px solid var(--accent); margin: 18px 0 24px; font-size: 14.5px;
}
.toc-box {
  padding: 14px 18px; border: 1px solid var(--border); border-radius: var(--radius);
  background: var(--bg-soft); margin-bottom: 24px; font-size: 13.5px;
}
.toc-box strong { display: block; margin-bottom: 6px; font-size: 13px; color: var(--text-2); }
.toc-box ul { margin: 0; padding-left: 18px; }
.toc-box li { margin: 3px 0; }

article.post h2 { font-size: 21px; margin: 32px 0 12px; padding-bottom: 6px; border-bottom: 1px solid var(--border); }
article.post h3 { font-size: 17px; margin: 22px 0 8px; }
article.post p { margin: 0 0 16px; font-size: 16px; }
article.post ul, article.post ol { margin: 0 0 18px; padding-left: 22px; font-size: 15.5px; }
article.post li { margin: 6px 0; }
article.post blockquote {
  margin: 18px 0; padding: 14px 18px; background: var(--bg-soft);
  border-left: 4px solid #64748b; border-radius: 6px; color: var(--text-2); font-size: 15px;
}
article.post code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.9em;
  background: #f1f5f9; padding: 2px 6px; border-radius: 4px; color: #0f172a;
}
article.post pre {
  background: #0f172a; color: #e2e8f0; padding: 16px; border-radius: var(--radius);
  overflow-x: auto; font-size: 13.5px; line-height: 1.6;
}
article.post pre code { background: none; color: inherit; padding: 0; }
.chart-fig { margin: 22px 0 26px; padding: 14px; border: 1px solid var(--border); border-radius: var(--radius); background: #fff; text-align: center; }
.chart-fig img { width: 100%; max-width: 100%; height: auto; display: block; margin: 0 auto; }
.chart-fig figcaption { margin-top: 8px; font-size: 12.5px; color: var(--text-3); }
.table-wrap { overflow-x: auto; margin: 18px 0 22px; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th, td { padding: 10px 12px; border: 1px solid var(--border); text-align: left; }
th { background: var(--bg-soft); font-weight: 700; color: var(--text); }
.faq-item {
  border: 1px solid var(--border); border-radius: var(--radius); padding: 14px 16px;
  margin: 12px 0; background: #fff;
}
.faq-q { font-weight: 700; color: var(--text); margin-bottom: 6px; }
.faq-a { color: var(--text-2); font-size: 14.5px; }
.disclaimer-box {
  margin-top: 32px; padding: 14px 16px; border-radius: var(--radius);
  background: #fefce8; border: 1px solid #fde047; font-size: 13px; color: #713f12;
}
.ad-slot { margin: 24px 0; text-align: center; min-height: 0; }

.home-wrap { max-width: 1180px; margin: 0 auto; padding: 0 20px; }
body.is-wide .header-inner, body.is-wide .site-footer .wrap { max-width: 1180px; }
.home-layout {
  display: grid; grid-template-columns: minmax(0, 1fr) 360px;
  gap: 28px; align-items: start; margin-bottom: 48px;
}
.home-main { min-width: 0; }
.home-main .post-grid { margin-bottom: 0; }
.home-sidebar { position: sticky; top: 76px; min-width: 0; }
.home-sidebar .cal-section { margin: 14px 0 0; padding: 16px 14px; min-height: 550px; contain: layout style; }
.cal-tabs {
  display: grid; grid-template-columns: 1fr 1fr; gap: 6px;
  padding: 4px; border-radius: 10px; background: var(--bg-soft);
  border: 1px solid var(--border); margin-bottom: 12px;
}
.cal-tab-btn {
  padding: 7px 8px; border-radius: 7px; border: none; background: transparent;
  color: var(--text-2); font-size: 12.5px; font-weight: 700; cursor: pointer;
  transition: background .15s, color .15s;
}
.cal-tab-btn.active {
  background: #fff; color: var(--text);
  box-shadow: 0 1px 4px rgba(15,23,42,0.08);
}
.cal-sim-banner {
  display: flex; align-items: center; justify-content: space-between; gap: 6px;
  padding: 6px 10px; border-radius: 7px; margin-bottom: 10px;
  background: #f8fafc; border: 1px dashed #cbd5e1;
  font-size: 11px; color: var(--text-2);
}
.cal-sim-pill {
  font-size: 10.5px; font-weight: 700; padding: 2px 7px; border-radius: 999px;
  background: #e2e8f0; color: #334155; white-space: nowrap;
}
.home-sidebar .cal-head { margin-bottom: 10px; gap: 6px; }
.home-sidebar .cal-head h2 { font-size: 15.5px; }
.home-sidebar .cal-month-lbl { font-size: 13.5px; min-width: 78px; }
.home-sidebar .cal-nav { gap: 5px; }
.home-sidebar .cal-nav button { padding: 3px 8px; font-size: 12px; }
.home-sidebar .cal-kpis { gap: 6px; margin-bottom: 10px; min-height: 54px; }
.home-sidebar .cal-kpi { padding: 8px 4px; }
.home-sidebar .cal-kpi .k { font-size: 10px; }
.home-sidebar .cal-kpi .v { font-size: 12.5px; }
.home-sidebar .cal-grid { gap: 4px; min-height: 365px; align-content: start; }
.home-sidebar .cal-dow { font-size: 10.5px; padding: 3px 0; }
.home-sidebar .cal-cell { min-height: 58px; padding: 4px 3px; border-radius: 6px; min-width: 0; overflow: hidden; }
.home-sidebar .cal-day { font-size: 10.5px; }
.home-sidebar .cal-pct { font-size: 10px; letter-spacing: -0.03em; white-space: nowrap; }
.home-sidebar .cal-sub { font-size: 8.5px; letter-spacing: -0.02em; line-height: 1.2; word-break: keep-all; }
.home-sidebar .cal-note { font-size: 10.5px; line-height: 1.45; }

@media (max-width: 980px) {
  .home-layout { grid-template-columns: 1fr; gap: 22px; }
  .home-sidebar { position: static; }
  .home-sidebar .cal-section { margin-top: 0; padding: 18px 14px; }
  .home-sidebar .cal-cell { min-height: 62px; padding: 5px 4px; }
  .home-sidebar .cal-pct { font-size: 11.5px; }
  .home-sidebar .cal-sub { font-size: 9.5px; }
}

.cal-section {
  margin: 12px 0 44px; padding: 22px; border: 1px solid var(--border);
  border-radius: var(--radius); background: #fff;
}
.cal-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; margin-bottom: 14px; }
.cal-head h2 { margin: 0; font-size: 18px; color: var(--text); }
.cal-nav { display: flex; align-items: center; gap: 8px; }
.cal-nav button {
  padding: 5px 11px; border-radius: 6px; border: 1px solid var(--border);
  background: var(--bg-soft); color: var(--text); font-weight: 700; cursor: pointer;
}
.cal-nav button:hover { background: var(--accent-soft); border-color: var(--accent); }
.cal-month-lbl { font-size: 15px; font-weight: 800; min-width: 96px; text-align: center; }
.cal-kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 14px; }
.cal-kpi { padding: 10px 12px; border-radius: 8px; background: var(--bg-soft); border: 1px solid var(--border); text-align: center; }
.cal-kpi .k { font-size: 11.5px; color: var(--text-3); }
.cal-kpi .v { font-size: 15px; font-weight: 800; margin-top: 2px; }
.cal-kpi .v.pos { color: #dc2626; }
.cal-kpi .v.neg { color: #2563eb; }
.cal-grid { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 5px; }
#cal-grid { grid-template-columns: repeat(5, minmax(0, 1fr)); }
.cal-dow { text-align: center; font-size: 11.5px; font-weight: 700; color: var(--text-3); padding: 4px 0; }
.cal-dow.sun { color: #ef4444; }
.cal-dow.sat { color: #3b82f6; }
.cal-cell {
  min-height: 68px; padding: 6px 5px; border-radius: 8px; border: 1px solid var(--border);
  background: var(--bg-soft); display: flex; flex-direction: column; justify-content: space-between;
}
.cal-cell.empty { background: transparent; border-color: transparent; }
.cal-cell.pos { background: #fef2f2; border-color: #fecaca; }
.cal-cell.neg { background: #eff6ff; border-color: #bfdbfe; }
.cal-cell.flat { background: #f8fafc; border-color: #cbd5e1; }
.cal-cell.untraded { background: #f8fafc; border: 1px dashed #94a3b8; opacity: 0.88; }
.cal-cell.untraded .cal-day { display: flex; justify-content: space-between; align-items: center; }
.cal-untraded-tag { font-size: 8.5px; padding: 0 3px; border-radius: 3px; background: #e2e8f0; color: #475569; font-weight: 700; }
.cal-cell.untraded.pos .cal-pct { color: #dc2626; opacity: 0.85; }
.cal-cell.untraded.neg .cal-pct { color: #2563eb; opacity: 0.85; }
.cal-day { font-size: 11.5px; font-weight: 700; color: var(--text-2); }
.cal-pct { font-size: 12.5px; font-weight: 800; line-height: 1.2; }
.cal-cell.pos .cal-pct { color: #dc2626; }
.cal-cell.neg .cal-pct { color: #2563eb; }
.cal-cell.flat .cal-pct { color: #475569; }
.cal-kpi .v.flat { color: #475569; }
.cal-sub { font-size: 10px; color: var(--text-3); line-height: 1.25; }
.cal-note { margin-top: 10px; font-size: 11.5px; color: var(--text-3); }
@media (max-width: 640px) {
  .cal-section { padding: 14px 10px; min-height: 520px; }
  .home-sidebar .cal-grid { min-height: 335px; }
  .cal-cell { min-height: 54px; padding: 4px 3px; }
  .cal-pct { font-size: 10.5px; }
  .cal-sub { font-size: 9px; }
  .cal-kpi .v { font-size: 13px; }
}


.search-wrap { margin: 14px 0 6px; }
.search-input {
  width: 100%; padding: 11px 14px; border-radius: 10px; border: 1px solid var(--border);
  background: var(--bg-soft); color: var(--text); font-size: 14px; outline: none;
}
.search-input:focus { border-color: var(--accent); background: #fff; }
.breadcrumb { font-size: 12.5px; color: var(--text-3); margin-bottom: 10px; display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.breadcrumb a { color: var(--text-2); }
.author-box {
  margin-top: 28px; padding: 16px 18px; border: 1px solid var(--border); border-radius: var(--radius);
  background: var(--bg-soft); display: flex; gap: 14px; align-items: flex-start;
}
.author-avatar {
  width: 44px; height: 44px; border-radius: 10px; background: #0f172a; color: #60a5fa;
  font-weight: 800; font-size: 16px; display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.author-info strong { display: block; font-size: 14.5px; color: var(--text); margin-bottom: 3px; }
.author-info p { margin: 0; font-size: 13px; color: var(--text-2); line-height: 1.55; }
.related-sec { margin-top: 32px; }
.related-sec h3 { margin: 0 0 12px; font-size: 16.5px; color: var(--text); }
.related-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 12px; }
.related-card {
  display: block; padding: 14px 16px; border: 1px solid var(--border); border-radius: 10px;
  background: #fff; color: inherit; transition: border-color .15s;
}
.related-card:hover { border-color: #93c5fd; text-decoration: none; }
.related-card .rc-cat { font-size: 11px; font-weight: 700; color: var(--accent); margin-bottom: 4px; }
.related-card .rc-title { font-size: 14px; font-weight: 700; color: var(--text); line-height: 1.4; }
.related-card .rc-date { font-size: 11.5px; color: var(--text-3); margin-top: 6px; }
.post-nav {
  display: grid; grid-template-columns: 1fr 1fr; gap: 12px;
  margin: 28px 0 24px; padding-top: 20px; border-top: 1px solid var(--border);
}
.post-nav-card {
  display: flex; flex-direction: column; justify-content: center; padding: 14px 16px;
  border: 1px solid var(--border); border-radius: 10px;
  background: #fff; color: inherit; transition: border-color .15s, background .15s;
}
.post-nav-card:hover { border-color: #93c5fd; background: #f8fafc; text-decoration: none; }
.post-nav-card.next { text-align: right; }
.post-nav-card.empty { background: var(--bg-soft); border-style: dashed; color: var(--text-3); pointer-events: none; }
.post-nav-label { font-size: 11.5px; font-weight: 700; color: var(--accent); margin-bottom: 5px; }
.post-nav-card.empty .post-nav-label { color: var(--text-3); }
.post-nav-title { font-size: 14px; font-weight: 700; color: var(--text); line-height: 1.4; }
.post-nav-card.empty .post-nav-title { font-weight: 500; color: var(--text-3); }

footer.site-footer {
  border-top: 1px solid var(--border); background: var(--bg-soft);
  padding: 28px 0; margin-top: 40px; font-size: 13px; color: var(--text-3);
}
.footer-links { display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 10px; }
.footer-links a { color: var(--text-2); }
@media (max-width: 640px) {
  .hero h1 { font-size: 22px; }
  article.post h1 { font-size: 23px; }
  article.post p { font-size: 15.5px; }
  .post-nav { grid-template-columns: 1fr; }
  .post-nav-card.next { text-align: left; }
}
"""



def generate_og_png(out_path: str, title: str, cat_label: str, subtitle: str = "", category: str = "backtest"):
    """Generate a high-contrast, scroll-stopping 1200x630 fintech/quant OG thumbnail with highlighted metrics."""
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageFilter
    except ImportError:
        return False

    W, H = 1200, 630
    palettes = {
        "review": {
            "glow": (16, 185, 129),      # Emerald neon
            "glow2": (56, 189, 248),     # Cyan secondary
            "accent": "#10b981",
            "accent_hi": "#34d399",
            "num_hi": "#fde047",         # Electric gold for numbers/metrics
            "pill_bg": "#059669",
            "tag_en": "LIVE REVIEW",
        },
        "backtest": {
            "glow": (59, 130, 246),      # Electric royal blue
            "glow2": (99, 102, 241),     # Indigo secondary
            "accent": "#3b82f6",
            "accent_hi": "#60a5fa",
            "num_hi": "#fde047",
            "pill_bg": "#2563eb",
            "tag_en": "BACKTEST LAB",
        },
        "automation": {
            "glow": (168, 85, 247),      # Vivid violet
            "glow2": (236, 72, 153),     # Magenta secondary
            "accent": "#a855f7",
            "accent_hi": "#c084fc",
            "num_hi": "#fde047",
            "pill_bg": "#7c3aed",
            "tag_en": "AI AUTOMATION",
        },
        "home": {
            "glow": (37, 99, 235),
            "glow2": (16, 185, 129),
            "accent": "#38bdf8",
            "accent_hi": "#7dd3fc",
            "num_hi": "#fde047",
            "pill_bg": "#0284c7",
            "tag_en": "QUANT DATA LAB",
        },
    }
    pal = palettes.get(category, palettes["backtest"])

    # 1) Deep carbon-obsidian canvas with smooth gradient + luminous radial spotlights
    base = Image.new("RGBA", (W, H), (7, 11, 22, 255))
    bdraw = ImageDraw.Draw(base)
    for y in range(H):
        t = y / H
        r = int(7 + 8 * t)
        g = int(11 + 11 * t)
        b = int(22 + 18 * t)
        bdraw.line([(0, y), (W, y)], fill=(r, g, b, 255))

    # Glowing aura layer (blurred for smooth cinema-grade spotlight)
    aura = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    adraw = ImageDraw.Draw(aura)
    gr, gg, gb = pal["glow"]
    g2r, g2g, g2b = pal["glow2"]
    adraw.ellipse([(760, -120), (1320, 440)], fill=(gr, gg, gb, 115))
    adraw.ellipse([(-140, 360), (420, 760)], fill=(g2r, g2g, g2b, 65))
    aura = aura.filter(ImageFilter.GaussianBlur(radius=95))
    base = Image.alpha_composite(base, aura)

    # Subtle cyber quant grid overlay
    grid_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grid_layer)
    for gx in range(0, W, 60):
        gdraw.line([(gx, 0), (gx, H)], fill=(148, 163, 184, 18), width=1)
    for gy in range(0, H, 60):
        gdraw.line([(0, gy), (W, gy)], fill=(148, 163, 184, 18), width=1)
    base = Image.alpha_composite(base, grid_layer)

    # Right-side glassmorphic quant card (x: 840..1136, y: 120..478)
    card_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(card_layer)
    px0, py0, px1, py1 = 840, 118, 1136, 476
    cdraw.rounded_rectangle([(px0, py0), (px1, py1)], radius=24, fill=(15, 23, 42, 205), outline=(gr, gg, gb, 175), width=2)
    # Top glowing terminal bar inside card
    cdraw.rounded_rectangle([(px0 + 18, py0 + 18), (px1 - 18, py0 + 52)], radius=10, fill=(30, 41, 59, 210))
    cdraw.ellipse([(px0 + 32, py0 + 29), (px0 + 42, py0 + 39)], fill=(244, 63, 94, 240))
    cdraw.ellipse([(px0 + 50, py0 + 29), (px0 + 60, py0 + 39)], fill=(250, 204, 21, 240))
    cdraw.ellipse([(px0 + 68, py0 + 29), (px0 + 78, py0 + 39)], fill=(16, 185, 129, 240))
    base = Image.alpha_composite(base, card_layer)

    img = base.convert("RGB")
    draw = ImageDraw.Draw(img)

    # Vivid top accent stripe
    draw.rectangle([(0, 0), (W, 10)], fill=pal["accent"])

    font_file = os.path.join(ROOT, "fonts", "NanumGothicBold.ttf")
    f_cat = ImageFont.truetype(font_file, 25)
    f_en = ImageFont.truetype(font_file, 16)
    f_title = ImageFont.truetype(font_file, 48)
    f_sub = ImageFont.truetype(font_file, 22)
    f_brand = ImageFont.truetype(font_file, 26)
    f_cta = ImageFont.truetype(font_file, 21)

    # Terminal header label inside right card
    draw.text((px0 + 92, py0 + 25), pal["tag_en"], fill="#94a3b8", font=f_en)

    # Draw vivid category visual inside right card (y: py0+70 .. py1-30)
    if category == "review":
        # Luminous Korean candlesticks + glowing upward trendline
        candles = [
            (px0 + 40, py1 - 105, py1 - 155, py1 - 80, py1 - 170, False),
            (px0 + 78, py1 - 140, py1 - 185, py1 - 125, py1 - 205, True),
            (px0 + 116, py1 - 175, py1 - 150, py1 - 135, py1 - 195, False),
            (px0 + 154, py1 - 165, py1 - 230, py1 - 150, py1 - 248, True),
            (px0 + 192, py1 - 220, py1 - 200, py1 - 188, py1 - 238, False),
            (px0 + 230, py1 - 210, py1 - 290, py1 - 198, py1 - 310, True),
        ]
        for cx, o, c, lo, hi, up in candles:
            col = "#f43f5e" if up else "#38bdf8"
            draw.line([(cx + 12, hi), (cx + 12, lo)], fill=col, width=3)
            draw.rounded_rectangle([(cx, min(o, c)), (cx + 24, max(o, c))], radius=4, fill=col)
        # Neon emerald trend curve
        pts = [(px0 + 52, py1 - 120), (px0 + 90, py1 - 162), (px0 + 128, py1 - 155), (px0 + 166, py1 - 218), (px0 + 204, py1 - 205), (px0 + 242, py1 - 285)]
        draw.line(pts, fill="#34d399", width=4)
        draw.ellipse([(pts[-1][0] - 8, pts[-1][1] - 8), (pts[-1][0] + 8, pts[-1][1] + 8)], fill="#fde047", outline="#064e3b", width=2)
        _lbl = "LIVE PNL  |  VERIFIED"
        _lw = draw.textlength(_lbl, font=f_en)
        draw.text((px0 + (px1 - px0 - _lw) / 2, py1 - 46), _lbl, fill="#34d399", font=f_en)
    elif category == "backtest":
        # High-contrast comparison bars (negative cyan vs breakout gold) with clean bottom margin
        mid_y = py0 + 196
        draw.line([(px0 + 24, mid_y), (px1 - 24, mid_y)], fill="#475569", width=2)
        bars = [
            (px0 + 36, mid_y, mid_y + 52, "#38bdf8"),
            (px0 + 82, mid_y, mid_y + 78, "#38bdf8"),
            (px0 + 128, mid_y, mid_y + 38, "#38bdf8"),
            (px0 + 174, mid_y - 48, mid_y, "#60a5fa"),
            (px0 + 220, mid_y - 108, mid_y, "#fde047"),
        ]
        for bx, y0, y1, col in bars:
            draw.rounded_rectangle([(bx, y0), (bx + 32, y1)], radius=6, fill=col)
        _lbl = "DATA BACKTEST  |  1M BARS"
        _lw = draw.textlength(_lbl, font=f_en)
        draw.text((px0 + (px1 - px0 - _lw) / 2, py1 - 46), _lbl, fill="#60a5fa", font=f_en)
    elif category == "home":
        # Rising quant equity curve with glowing milestones
        pts = [
            (px0 + 34, py1 - 92),
            (px0 + 84, py1 - 118),
            (px0 + 132, py1 - 104),
            (px0 + 186, py1 - 168),
            (px0 + 226, py1 - 156),
            (px0 + 262, py1 - 224),
        ]
        for gy in (py0 + 110, py0 + 170, py0 + 230, py0 + 290):
            draw.line([(px0 + 24, gy), (px1 - 24, gy)], fill="#1e293b", width=1)
        draw.line(pts, fill="#38bdf8", width=5, joint="curve")
        for px, py in pts[:-1]:
            draw.ellipse([(px - 5, py - 5), (px + 5, py + 5)], fill="#34d399")
        draw.ellipse([(pts[-1][0] - 8, pts[-1][1] - 8), (pts[-1][0] + 8, pts[-1][1] + 8)], fill="#fde047", outline="#0c4a6e", width=2)
        _lbl = "QUANT DATA  |  AUTO LAB"
        _lw = draw.textlength(_lbl, font=f_en)
        draw.text((px0 + (px1 - px0 - _lw) / 2, py1 - 46), _lbl, fill="#7dd3fc", font=f_en)
    else:
        # Vivid neon AI workflow pipeline with exact centered labels
        draw.line([(px0 + 85, py0 + 146), (px0 + 148, py0 + 206)], fill="#c084fc", width=4)
        draw.line([(px0 + 211, py0 + 146), (px0 + 148, py0 + 206)], fill="#f472b6", width=4)
        draw.rounded_rectangle([(px0 + 30, py0 + 86), (px0 + 140, py0 + 146)], radius=14, fill="#3b0764", outline="#c084fc", width=2)
        draw.rounded_rectangle([(px0 + 156, py0 + 86), (px0 + 266, py0 + 146)], radius=14, fill="#4c0519", outline="#f472b6", width=2)
        draw.rounded_rectangle([(px0 + 48, py0 + 206), (px0 + 248, py0 + 274)], radius=16, fill="#7c3aed", outline="#fde047", width=2)
        for cx, cy, txt, col in [
            (px0 + 85, py0 + 116, "AI PLAN", "#e9d5ff"),
            (px0 + 211, py0 + 116, "PYTHON", "#fbcfe8"),
            (px0 + 148, py0 + 240, "AUTO DEPLOY", "#fde047"),
        ]:
            bb = draw.textbbox((0, 0), txt, font=f_en)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            draw.text((cx - tw / 2, cy - th / 2 - bb[1]), txt, fill=col, font=f_en)
        _lbl = "24H BOT  |  WORKFLOW"
        _lw = draw.textlength(_lbl, font=f_en)
        draw.text((px0 + (px1 - px0 - _lw) / 2, py1 - 46), _lbl, fill="#c084fc", font=f_en)

    # Top-left bright neon Category Pill
    pill_txt = cat_label or "PocketQuant"
    bbox = draw.textbbox((0, 0), pill_txt, font=f_cat)
    pw = (bbox[2] - bbox[0]) + 46
    draw.rounded_rectangle([(64, 58), (64 + pw, 110)], radius=26, fill=pal["pill_bg"])
    draw.text((87, 70), pill_txt, fill="#ffffff", font=f_cat)

    # Left title column (max_w = 735px) with automatic Electric Gold highlight on numbers/metrics!
    max_w = 735
    def wrap_lines(txt, font_obj):
        out = []
        cur = ""
        for w in txt.split(" "):
            cand = (cur + " " + w).strip()
            if draw.textlength(cand, font=font_obj) <= max_w:
                cur = cand
            else:
                if cur:
                    out.append(cur)
                cur = w
        if cur:
            out.append(cur)
        return out

    lines = wrap_lines(title, f_title)
    if len(lines) > 3:
        f_title = ImageFont.truetype(font_file, 42)
        lines = wrap_lines(title, f_title)
    if len(lines) > 4:
        f_title = ImageFont.truetype(font_file, 37)
        lines = wrap_lines(title, f_title)
    lines = lines[:4]

    line_h = int(f_title.size * 1.44)
    total_h = len(lines) * line_h
    y_pos = 148 + max(0, (268 - total_h) // 2)

    import re as _re
    for ln in lines:
        x_cur = 64
        tokens = ln.split(" ")
        for idx_t, tok in enumerate(tokens):
            # Highlight eye-catching tokens containing digits/%, key AI tool names, or strong contrast words
            is_hi = bool(_re.search(r"(\d|%|Antigravity|GCP|WebSocket|REST|API|피클플러스)", tok)) and not bool(_re.match(r"^\(\d{2}\.\d{2}\)$", tok))
            tok_col = pal["num_hi"] if is_hi else "#ffffff"
            piece = tok + (" " if idx_t + 1 < len(tokens) else "")
            # Subtle drop shadow for crisp punch
            draw.text((x_cur + 2, y_pos + 2), piece, fill="#020617", font=f_title)
            draw.text((x_cur, y_pos), piece, fill=tok_col, font=f_title)
            x_cur += draw.textlength(piece, font=f_title)
        y_pos += line_h

    if subtitle:
        draw.text((64, 444), subtitle[:46], fill="#94a3b8", font=f_sub)

    # Bottom footer bar
    draw.rectangle([(64, 504), (W - 64, 506)], fill="#1e293b")
    draw.rounded_rectangle([(64, 526), (118, 574)], radius=12, fill=pal["accent"])
    draw.text((74, 538), "PQ", fill="#060913", font=f_cta)
    draw.text((134, 535), "PocketQuant  |  포켓퀀트", fill="#f8fafc", font=f_brand)

    dom_txt = SITE["base_url"].replace("https://", "")
    dw = draw.textlength(dom_txt, font=f_cta)
    draw.rounded_rectangle([(W - 64 - dw - 44, 528), (W - 64, 574)], radius=23, fill="#1e293b", outline=pal["accent"], width=2)
    draw.text((W - 64 - dw - 22, 539), dom_txt, fill=pal["accent_hi"], font=f_cta)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return True


def layout_html(title: str, description: str, body: str, canonical: str, ld_json: list = None, og_image: str = "", wide: bool = False) -> str:
    ads_head = ""
    if SITE["adsense_client"]:
        ads_head = f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={SITE["adsense_client"]}" crossorigin="anonymous"></script>'
    ld_scripts = ""
    for obj in (ld_json or []):
        ld_scripts += f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False)}</script>\n'
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(description)}" />
  <meta name="author" content="{html.escape(SITE['author'])}" />
  <meta name="naver-site-verification" content="cbf47c90bc3d180f01a8ff0ec5d630e79c8efd18" />
  <link rel="canonical" href="{html.escape(canonical)}" />
  <link rel="alternate" type="application/rss+xml" title="{html.escape(SITE['name'])} RSS" href="{SITE['base_url']}/rss.xml" />
  <meta property="og:type" content="article" />
  <meta property="og:site_name" content="{html.escape(SITE['name'])}" />
  <meta property="og:title" content="{html.escape(title)}" />
  <meta property="og:description" content="{html.escape(description)}" />
  <meta property="og:url" content="{html.escape(canonical)}" />
  {f'<meta property="og:image" content="{html.escape(og_image)}" /><meta property="og:image:width" content="1200" /><meta property="og:image:height" content="630" />' if og_image else ''}
  <meta name="twitter:card" content="summary_large_image" />
  {f'<meta name="twitter:image" content="{html.escape(og_image)}" />' if og_image else ''}
  <style>{re.sub(r"\s+", " ", CSS).strip()}</style>
  {ads_head}
  {ld_scripts}
</head>
<body{' class="is-wide"' if wide else ''}>
  <header class="site-header">
    <div class="header-inner">
      <a class="brand" href="/">{html.escape(SITE['name'])} <span class="brand-badge">{html.escape(SITE['name_ko'])}</span></a>
      <nav class="top-nav">
        <a href="/">전체글</a>
        <a href="/category/backtest/">백테스트</a>
        <a href="/category/review/">실전복기</a>
        <a href="/category/automation/">자동화노트</a>
        <a href="/about/">소개</a>
      </nav>
    </div>
  </header>
  <main class="{'home-wrap' if wide else 'wrap'}">
    {body}
  </main>
  <footer class="site-footer">
    <div class="wrap">
      <div class="footer-links">
        <a href="/about/">소개</a>
        <a href="/privacy/">개인정보처리방침</a>
        <a href="/disclaimer/">투자 면책고지</a>
        <a href="/contact/">문의하기</a>
        <a href="/rss.xml">RSS</a>
        <a href="/llms.txt">llms.txt</a>
      </div>
      <div>© {datetime.date.today().year} {html.escape(SITE['name'])} ({html.escape(SITE['name_ko'])}). All rights reserved. 본 사이트의 모든 콘텐츠는 개인 실험·데이터 기록이며 특정 종목의 매수·매도 권유가 아닙니다.</div>
    </div>
  </footer>
</body>
</html>"""


def write_file(rel_path: str, content: str):
    full = os.path.join(DIST_DIR, rel_path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content)


def build():
    if os.path.exists(DIST_DIR):
        shutil.rmtree(DIST_DIR)
    os.makedirs(DIST_DIR, exist_ok=True)
    if os.path.exists(IMAGES_DIR):
        shutil.copytree(IMAGES_DIR, os.path.join(DIST_DIR, "images"), dirs_exist_ok=True)
    write_file("style.css", CSS.strip())
    idx_key_path = os.path.join(ROOT, "indexnow_key.txt")
    if os.path.exists(idx_key_path):
        _ikey = open(idx_key_path, encoding="utf-8").read().strip()
        if _ikey:
            write_file(f"{_ikey}.txt", _ikey)
    write_file("_headers", (
        "/images/*\n"
        "  Cache-Control: public, max-age=604800, stale-while-revalidate=86400\n\n"
        "/style.css\n"
        "  Cache-Control: public, max-age=86400\n\n"
        "/rss.xml\n"
        "  X-Robots-Tag: noindex, follow\n"
    ))
    nav_rules = []
    for _f in os.listdir(ROOT):
        if _f.startswith("naver") and _f.endswith(".html"):
            nav_rules.append(f"/{_f} /{_f[:-5]} 200")
    if nav_rules:
        write_file("_redirects", "\n".join(nav_rules) + "\n")
    write_file("pocketquantlab2026indexnowkey12345.txt", "pocketquantlab2026indexnowkey12345\n")
    write_file("ads.txt", "google.com, pub-2395600840955595, DIRECT, f08c47fec0942fa0\n")
    for _f in os.listdir(ROOT):
        if _f.startswith("naver") and _f.endswith(".html"):
            write_file(_f, open(os.path.join(ROOT, _f), encoding="utf-8").read())



    posts = []
    for fname in sorted(os.listdir(POSTS_DIR), reverse=True):
        if not fname.endswith(".md"):
            continue
        with open(os.path.join(POSTS_DIR, fname), encoding="utf-8") as f:
            raw = f.read()
        meta, body_md = parse_frontmatter(raw)
        slug = meta.get("slug") or fname[:-3]
        title = meta.get("title") or slug
        date = meta.get("date") or datetime.date.today().isoformat()
        cat = meta.get("category") or "backtest"
        desc = meta.get("description") or ""
        summary = meta.get("summary") or desc
        tags = meta.get("tags") or []
        today_kst_iso = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
        if date > today_kst_iso:
            continue
        body_html, toc, faqs = md_to_html(body_md)
        plain_txt = re.sub(r"```.*?```", "", body_md, flags=re.S)
        plain_txt = re.sub(r"!\[[^\]]*\]\([^\)]*\)", "", plain_txt)
        plain_txt = re.sub(r"\[([^\]]+)\]\([^\)]*\)", r"\1", plain_txt)
        plain_txt = re.sub(r"<[^>]+>", "", plain_txt)
        plain_txt = re.sub(r"[#*>`|\-_~\s]+", "", plain_txt)
        read_min = max(1, round(len(plain_txt) / 1500))
        git_ts = 0
        try:
            import subprocess as _sp
            _g = _sp.run(
                ["git", "log", "--diff-filter=A", "--format=%at", "-n", "1", "--", f"posts/{fname}"],
                cwd=ROOT, capture_output=True, text=True, timeout=3,
            ).stdout.strip()
            if _g.isdigit():
                git_ts = int(_g)
        except Exception:
            pass
        if not git_ts:
            git_ts = int(os.path.getmtime(os.path.join(POSTS_DIR, fname)))
        posts.append({
            "slug": slug, "title": title, "date": date, "category": cat,
            "description": desc, "summary": summary, "tags": tags,
            "body_html": body_html, "toc": toc, "faqs": faqs, "read_min": read_min,
            "url": f"/posts/{slug}/", "filename": fname, "created_ts": git_ts,
        })

    posts.sort(key=lambda x: (x["date"], x["created_ts"], x["slug"]), reverse=True)

    # Build per-category chronological (oldest -> newest) prev/next map
    cat_nav_map = {}
    for ck in set(x["category"] for x in posts):
        seq = sorted(
            [x for x in posts if x["category"] == ck],
            key=lambda x: (x["date"], x["created_ts"], x["slug"]),
        )
        for idx_s, item in enumerate(seq):
            prev_p = seq[idx_s - 1] if idx_s > 0 else None
            next_p = seq[idx_s + 1] if idx_s + 1 < len(seq) else None
            cat_nav_map[item["slug"]] = (prev_p, next_p)

    for p in posts:
        cat_info = CATEGORIES.get(p["category"], CATEGORIES["backtest"])
        toc_html = ""
        if len(p["toc"]) >= 2:
            toc_items = "".join(
                f'<li style="margin-left:{(lvl-2)*14}px"><a href="#{hid}">{html.escape(t)}</a></li>'
                for lvl, hid, t in p["toc"]
            )
            toc_html = f'<div class="toc-box"><strong>목차</strong><ul>{toc_items}</ul></div>'

        disclaimer = (
            '<div class="disclaimer-box"><strong>투자 유의 및 면책 고지:</strong> '
            '본 글은 PocketQuant(포켓퀀트)의 개인 백테스트 및 자동화 실험 기록입니다. '
            '과거 데이터 검증 결과는 미래 수익을 보장하지 않으며, 특정 금융투자상품의 매수·매도 권유가 아닙니다. '
            '모든 투자 판단과 책임은 투자자 본인에게 있습니다.</div>'
        )
        cat_url = f"/category/{p['category']}/"
        breadcrumb_html = (
            f'<nav class="breadcrumb" aria-label="breadcrumb">'
            f'<a href="/">홈</a><span>&rsaquo;</span>'
            f'<a href="{cat_url}">{html.escape(cat_info["label"])}</a>'
            f'</nav>'
        )
        author_box = (
            '<div class="author-box">'
            '<div class="author-avatar">PQ</div>'
            '<div class="author-info">'
            '<strong>PocketQuant (포켓퀀트)</strong>'
            '<p>퇴근 후 AI와 파이썬으로 소액 자동화 매매 규칙을 검증하고 실전 복기 데이터를 투명하게 기록하는 1인 연구소입니다. '
            '<a href="/about/">연구소 소개 보기 &rarr;</a></p>'
            '</div></div>'
        )
        # Related posts: same category first, then newest others (up to 3)
        others = [x for x in posts if x["slug"] != p["slug"]]
        others.sort(key=lambda x: (0 if x["category"] == p["category"] else 1, -int(x["date"].replace("-", "") if x["date"].replace("-", "").isdigit() else 0)))
        rel_cards = "".join(
            f'<a class="related-card" href="{r["url"]}">'
            f'<div class="rc-cat">{html.escape(CATEGORIES.get(r["category"], CATEGORIES["backtest"])["label"])}</div>'
            f'<div class="rc-title">{html.escape(r["title"])}</div>'
            f'<div class="rc-date">{html.escape(r["date"])} · 약 {r["read_min"]}분</div>'
            f'</a>'
            for r in others[:3]
        )
        related_html = f'<section class="related-sec"><h3>함께 읽으면 좋은 글</h3><div class="related-grid">{rel_cards}</div></section>' if rel_cards else ""

        prev_p, next_p = cat_nav_map.get(p["slug"], (None, None))
        cat_lbl = html.escape(cat_info["label"])
        if prev_p:
            prev_card = (
                f'<a class="post-nav-card prev" href="{prev_p["url"]}">'
                f'<span class="post-nav-label">&larr; 이전 {cat_lbl}</span>'
                f'<span class="post-nav-title">{html.escape(prev_p["title"])}</span>'
                f'</a>'
            )
        else:
            prev_card = (
                f'<div class="post-nav-card prev empty">'
                f'<span class="post-nav-label">&larr; 이전 {cat_lbl}</span>'
                f'<span class="post-nav-title">첫 번째 글입니다</span>'
                f'</div>'
            )
        if next_p:
            next_card = (
                f'<a class="post-nav-card next" href="{next_p["url"]}">'
                f'<span class="post-nav-label">다음 {cat_lbl} &rarr;</span>'
                f'<span class="post-nav-title">{html.escape(next_p["title"])}</span>'
                f'</a>'
            )
        else:
            next_card = (
                f'<div class="post-nav-card next empty">'
                f'<span class="post-nav-label">다음 {cat_lbl} &rarr;</span>'
                f'<span class="post-nav-title">최신 글입니다</span>'
                f'</div>'
            )
        post_nav_html = f'<nav class="post-nav" aria-label="이전 글과 다음 글">{prev_card}{next_card}</nav>' 

        article_html = f"""
        <article class="post">
          {breadcrumb_html}
          <div class="post-meta">
            <a class="cat-pill" href="{cat_url}">{html.escape(cat_info['label'])}</a>
            <span>{html.escape(p['date'])}</span>
            <span>·</span>
            <span>작성: {html.escape(SITE['author'])}</span>
            <span>·</span>
            <span>약 {p['read_min']}분 읽기</span>
          </div>
          <h1>{html.escape(p['title'])}</h1>
          <div class="article-summary"><strong>핵심 요약:</strong> {html.escape(p['summary'])}</div>
          {toc_html}
          <div class="ad-slot" data-slot="post-top"></div>
          {p['body_html']}
          {post_nav_html}
          <div class="ad-slot" data-slot="post-bottom"></div>
          {author_box}
          {disclaimer}
          {related_html}
          <p style="margin-top:24px;"><a href="/">← 전체 글 목록으로 돌아가기</a></p>
        </article>
        """
        canon = f"{SITE['base_url']}{p['url']}"
        ld = [
            {
                "@context": "https://schema.org",
                "@type": "BlogPosting",
                "headline": p["title"],
                "description": p["description"],
                "datePublished": p["date"],
                "dateModified": p["date"],
                "author": {"@type": "Organization", "name": SITE["author"]},
                "publisher": {"@type": "Organization", "name": SITE["name"]},
                "mainEntityOfPage": canon,
            },
            {
                "@context": "https://schema.org",
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{SITE['base_url']}/"},
                    {"@type": "ListItem", "position": 2, "name": cat_info["label"], "item": f"{SITE['base_url']}{cat_url}"},
                    {"@type": "ListItem", "position": 3, "name": p["title"], "item": canon},
                ],
            },
        ]
        if p["faqs"]:
            ld.append({
                "@context": "https://schema.org",
                "@type": "FAQPage",
                "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                    for q, a in p["faqs"]
                ],
            })
        og_ver = hashlib.md5(f"v5|{p['category']}|{p['title']}".encode("utf-8")).hexdigest()[:8]
        og_rel = f"images/og-{p['slug']}-{og_ver}.png"
        og_sub = f"{cat_info['label']}  |  AI·파이썬 퀀트 자동화 데이터 실험실"
        og_ok = generate_og_png(os.path.join(DIST_DIR, og_rel), p["title"], cat_info["label"], og_sub, category=p["category"])
        og_url = f"{SITE['base_url']}/{og_rel}" if og_ok else ""
        write_file(f"posts/{p['slug']}/index.html", layout_html(
            f"{p['title']} | {SITE['name']}", p["description"], article_html, canon, ld, og_image=og_url
        ))

    cards_html = []
    for p in posts:
        ci = CATEGORIES.get(p["category"], CATEGORIES["backtest"])
        cards_html.append(f"""
        <a class="post-card" data-cat="{p['category']}" href="{p['url']}">
          <div class="post-meta">
            <span class="cat-pill">{html.escape(ci['label'])}</span>
            <span>{html.escape(p['date'])}</span>
            <span>· 약 {p['read_min']}분</span>
          </div>
          <h2>{html.escape(p['title'])}</h2>
          <p>{html.escape(p['description'])}</p>
        </a>""")

    cat_btns = '<button class="cat-btn active" onclick="filterCat(\'all\',this)">전체 ({})</button>'.format(len(posts))
    for ck, cv in CATEGORIES.items():
        cnt = sum(1 for p in posts if p["category"] == ck)
        cat_btns += f'<button class="cat-btn" onclick="filterCat(\'{ck}\',this)">{cv["label"]} ({cnt})</button>'

    cal_path = os.path.join(ROOT, "calendar_data.json")
    cal_data = {}
    if os.path.exists(cal_path):
        try:
            with open(cal_path, encoding="utf-8") as cf:
                cal_data = json.load(cf) or {}
        except Exception:
            cal_data = {}
    cal_json = json.dumps(cal_data, ensure_ascii=False)

    day_cal_path = os.path.join(ROOT, "daybot_calendar_data.json")
    day_cal_data = {}
    if os.path.exists(day_cal_path):
        try:
            with open(day_cal_path, encoding="utf-8") as df:
                day_cal_data = json.load(df) or {}
        except Exception:
            day_cal_data = {}
    day_cal_json = json.dumps(day_cal_data, ensure_ascii=False)

    def _ssr_swing_cal(data_map: dict):
        keys = sorted(data_map.keys())
        init_dt = keys[-1] if keys else datetime.date.today().isoformat()
        y, m = int(init_dt[:4]), int(init_dt[5:7])
        prefix = f"{y}-{m:02d}-"
        days = wins = losses = 0
        sum_pct = 0.0
        sum_pnl = 0
        for dt, v in data_map.items():
            if not dt.startswith(prefix) or v.get("untraded"):
                continue
            days += 1
            sum_pct += float(v.get("avg_net_pct") or 0)
            sum_pnl += int(v.get("real_pnl") if v.get("real_pnl") is not None else (v.get("top2_pnl") or 0))
            wins += int(v.get("win_cnt") or 0)
            losses += int(v.get("loss_cnt") or 0)
        avg_pct = (sum_pct / days) if days else 0.0
        tot_cnt = wins + losses
        wr = f"{(wins / tot_cnt * 100):.1f}" if tot_cnt else "0.0"
        avg_cls = "pos" if avg_pct > 0 else ("neg" if avg_pct < 0 else "flat")
        pnl_cls = "pos" if sum_pnl > 0 else ("neg" if sum_pnl < 0 else "flat")
        kpis_html = (
            f'<div class="cal-kpi"><div class="k">실전 매매 / 승률</div><div class="v">{days}일 · {wr}%</div></div>'
            f'<div class="cal-kpi"><div class="k">일 평균 수익률</div><div class="v {avg_cls}">{("+" if avg_pct > 0 else "")}{avg_pct:.2f}%</div></div>'
            f'<div class="cal-kpi"><div class="k">실현 순손익</div><div class="v {pnl_cls}">{("+" if sum_pnl > 0 else "")}{sum_pnl:,}원</div></div>'
        )
        dows = ["월", "화", "수", "목", "금"]
        grid = [f'<div class="cal-dow">{d}</div>' for d in dows]
        last_day = calendar.monthrange(y, m)[1]
        padded = False
        for day in range(1, last_day + 1):
            wd = datetime.date(y, m, day).weekday()  # 0=월 ... 4=금, 5=토, 6=일
            if wd >= 5:
                continue
            if not padded:
                grid.extend(['<div class="cal-cell empty"></div>'] * wd)
                padded = True
            rec = data_map.get(f"{prefix}{day:02d}")
            if not rec:
                grid.append(f'<div class="cal-cell"><div class="cal-day">{day}</div></div>')
            elif rec.get("untraded"):
                pct = float(rec.get("avg_net_pct") or 0)
                cls = "pos" if pct > 0 else ("neg" if pct < 0 else "flat")
                pct_str = f'{"+" if pct > 0 else ""}{pct:.2f}%'
                tr_list = rec.get("trades") or []
                tip = html.escape("미진입 (봇 1·2순위 참고): " + " · ".join(f"{t.get('name','')} {float(t.get('net_pct',0)):+.2f}%" for t in tr_list))
                grid.append(
                    f'<div class="cal-cell untraded {cls}" title="{tip}">'
                    f'<div class="cal-day"><span>{day}</span><span class="cal-untraded-tag">미진입</span></div>'
                    f'<div class="cal-pct">{pct_str}</div>'
                    f'<div class="cal-sub">봇 {int(rec.get("win_cnt") or 0)}승{int(rec.get("loss_cnt") or 0)}패</div>'
                    f'</div>'
                )
            else:
                pct = float(rec.get("avg_net_pct") or 0)
                cls = "pos" if pct > 0 else ("neg" if pct < 0 else "flat")
                pct_str = f'{"+" if pct > 0 else ""}{pct:.2f}%'
                pnl_val = int(rec.get("real_pnl") if rec.get("real_pnl") is not None else (rec.get("top2_pnl") or 0))
                pnl_k = f'{"+" if pnl_val > 0 else ""}{round(pnl_val / 1000):,}k'
                tr_list = rec.get("trades") or []
                tip = html.escape(" · ".join(f"{t.get('name','')} {float(t.get('net_pct',0)):+.2f}%" for t in tr_list))
                tip_attr = f' title="{tip}"' if tip else ''
                grid.append(
                    f'<div class="cal-cell {cls}"{tip_attr}>'
                    f'<div class="cal-day">{day}</div>'
                    f'<div class="cal-pct">{pct_str}</div>'
                    f'<div class="cal-sub">{pnl_k} · {int(rec.get("win_cnt") or 0)}승{int(rec.get("loss_cnt") or 0)}패</div>'
                    f'</div>'
                )
        return f"{y}년 {m}월", kpis_html, "".join(grid)

    def _ssr_daybot_cal(data_map: dict):
        keys = sorted(data_map.keys())
        init_dt = keys[-1] if keys else datetime.date.today().isoformat()
        y, m = int(init_dt[:4]), int(init_dt[5:7])
        prefix = f"{y}-{m:02d}-"
        rec_days = traded_days = total_signals = wins = losses = bes = sit_outs = 0
        sum_pct = 0.0
        for dt, v in data_map.items():
            if not dt.startswith(prefix):
                continue
            rec_days += 1
            tot = int(v.get("total") or 0)
            total_signals += tot
            if tot > 0:
                traded_days += 1
                sum_pct += float(v.get("avg_net_pct") or 0)
            else:
                sit_outs += 1
            wins += int(v.get("win_cnt") or 0)
            losses += int(v.get("loss_cnt") or 0)
            bes += int(v.get("be_cnt") or 0)
        avg_pct = (sum_pct / traded_days) if traded_days else 0.0
        avg_cls = "pos" if avg_pct > 0 else ("neg" if avg_pct < 0 else "flat")
        kpis_html = (
            f'<div class="cal-kpi"><div class="k">관찰 / 포착</div><div class="v">{rec_days}일 · {total_signals}건</div></div>'
            f'<div class="cal-kpi"><div class="k">가상 전적 / 관망</div><div class="v">{wins}승{losses}패 · {sit_outs}관망</div></div>'
            f'<div class="cal-kpi"><div class="k">가상 평균 등락</div><div class="v {avg_cls}">{("+" if avg_pct > 0 else "")}{avg_pct:.2f}%</div></div>'
        )
        dows = ["일", "월", "화", "수", "목", "금", "토"]
        grid = [f'<div class="cal-dow {"sun" if i == 0 else ("sat" if i == 6 else "")}">{d}</div>' for i, d in enumerate(dows)]
        first_dow = (datetime.date(y, m, 1).weekday() + 1) % 7
        last_day = calendar.monthrange(y, m)[1]
        grid.extend(['<div class="cal-cell empty"></div>'] * first_dow)
        for day in range(1, last_day + 1):
            rec = data_map.get(f"{prefix}{day:02d}")
            if not rec:
                grid.append(f'<div class="cal-cell"><div class="cal-day">{day}</div></div>')
            elif int(rec.get("total") or 0) == 0:
                grid.append(f'<div class="cal-cell flat"><div class="cal-day">{day}</div><div class="cal-pct">관망</div><div class="cal-sub">필터차단</div></div>')
            else:
                pct = float(rec.get("avg_net_pct") or 0)
                cls = "pos" if pct > 0 else ("neg" if pct < 0 else "flat")
                pct_str = f'{"+" if pct > 0 else ""}{pct:.2f}%'
                wc, lc, bc, tc = int(rec.get("win_cnt") or 0), int(rec.get("loss_cnt") or 0), int(rec.get("be_cnt") or 0), int(rec.get("total") or 0)
                sub_str = f"{bc}본절" if (wc == 0 and lc == 0 and bc > 0) else f"{tc}건 · {wc}승{lc}패"
                grid.append(
                    f'<div class="cal-cell {cls}">'
                    f'<div class="cal-day">{day}</div>'
                    f'<div class="cal-pct">{pct_str}</div>'
                    f'<div class="cal-sub">{sub_str}</div>'
                    f'</div>'
                )
        return f"{y}년 {m}월", kpis_html, "".join(grid)

    ssr_swing_lbl, ssr_swing_kpis, ssr_swing_grid = _ssr_swing_cal(cal_data)
    ssr_day_lbl, ssr_day_kpis, ssr_day_grid = _ssr_daybot_cal(day_cal_data)

    cal_html = f"""
    <section class="cal-section" id="pnl-calendar">
      <div class="cal-tabs" role="tablist">
        <button class="cal-tab-btn active" id="tab-btn-swing" onclick="switchCalTab('swing')" type="button">종가배팅 수익률</button>
        <button class="cal-tab-btn" id="tab-btn-daybot" onclick="switchCalTab('daybot')" type="button">단타 시그널 실험</button>
      </div>

      <div id="cal-panel-swing">
        <div class="cal-head">
          <h2>종가배팅 수익률 달력</h2>
          <div class="cal-nav">
            <button onclick="shiftCalMonth(-1)" type="button">&lt;</button>
            <span class="cal-month-lbl" id="cal-month-lbl">{ssr_swing_lbl}</span>
            <button onclick="shiftCalMonth(1)" type="button">&gt;</button>
          </div>
        </div>
        <div class="cal-kpis" id="cal-kpis">{ssr_swing_kpis}</div>
        <div class="cal-grid" id="cal-grid">{ssr_swing_grid}</div>
        <div class="cal-note">※ 토스증권 실계좌 종가배팅 실제 진입·청산 기준 (수수료·제세금 전액 차감 · 날짜에 마우스를 올리면 종목별 수익률 확인 · 매일 15:35 자동 갱신)</div>
      </div>

      <div id="cal-panel-daybot" style="display:none;">
        <div class="cal-sim-banner">
          <span>실매매 미진입 · 알고리즘 필터 검증용 로그</span>
          <span class="cal-sim-pill">가상 추적</span>
        </div>
        <div class="cal-head">
          <h2>단타 시그널 실험</h2>
          <div class="cal-nav">
            <button onclick="shiftDaybotCalMonth(-1)" type="button">&lt;</button>
            <span class="cal-month-lbl" id="daybot-cal-month-lbl">{ssr_day_lbl}</span>
            <button onclick="shiftDaybotCalMonth(1)" type="button">&gt;</button>
          </div>
        </div>
        <div class="cal-kpis" id="daybot-cal-kpis">{ssr_day_kpis}</div>
        <div class="cal-grid" id="daybot-cal-grid">{ssr_day_grid}</div>
        <div class="cal-note">※ 실제 매수 없이 장중 신호 포착·지수 필터(관망) 작동 여부만 가상 추적합니다. (매일 장 마감 15:30 자동 갱신)</div>
      </div>
    </section>
    <script>
    const CAL_DATA = {cal_json};
    const DAYBOT_CAL_DATA = {day_cal_json};

    function switchCalTab(tab) {{
      const isSwing = (tab === 'swing');
      document.getElementById('cal-panel-swing').style.display = isSwing ? 'block' : 'none';
      document.getElementById('cal-panel-daybot').style.display = isSwing ? 'none' : 'block';
      document.getElementById('tab-btn-swing').classList.toggle('active', isSwing);
      document.getElementById('tab-btn-daybot').classList.toggle('active', !isSwing);
    }}

    const _calKeys = Object.keys(CAL_DATA).sort();
    const _initDate = _calKeys.length ? _calKeys[_calKeys.length - 1] : new Date().toISOString().slice(0, 10);
    let calYear = Number(_initDate.slice(0, 4));
    let calMonth = Number(_initDate.slice(5, 7));

    function shiftCalMonth(delta) {{
      calMonth += delta;
      if (calMonth < 1) {{ calMonth = 12; calYear -= 1; }}
      if (calMonth > 12) {{ calMonth = 1; calYear += 1; }}
      renderCalendar();
    }}

    function renderCalendar() {{
      document.getElementById('cal-month-lbl').textContent = `${{calYear}}년 ${{calMonth}}월`;
      const prefix = `${{calYear}}-${{String(calMonth).padStart(2, '0')}}-`;
      let days = 0, sumPct = 0, sumPnl = 0, wins = 0, losses = 0;
      Object.entries(CAL_DATA).forEach(([dt, v]) => {{
        if (!dt.startsWith(prefix) || v.untraded) return;
        days += 1;
        sumPct += Number(v.avg_net_pct || 0);
        sumPnl += Number(v.real_pnl !== undefined ? v.real_pnl : (v.top2_pnl || 0));
        wins += Number(v.win_cnt || 0);
        losses += Number(v.loss_cnt || 0);
      }});
      const avgPct = days ? (sumPct / days) : 0;
      const totCnt = wins + losses;
      const wr = totCnt ? ((wins / totCnt) * 100).toFixed(1) : '0.0';
      const avgCls = avgPct > 0 ? 'pos' : (avgPct < 0 ? 'neg' : 'flat');
      const pnlCls = sumPnl > 0 ? 'pos' : (sumPnl < 0 ? 'neg' : 'flat');
      document.getElementById('cal-kpis').innerHTML = `
        <div class="cal-kpi"><div class="k">실전 매매 / 승률</div><div class="v">${{days}}일 · ${{wr}}%</div></div>
        <div class="cal-kpi"><div class="k">일 평균 수익률</div><div class="v ${{avgCls}}">${{avgPct > 0 ? '+' : ''}}${{avgPct.toFixed(2)}}%</div></div>
        <div class="cal-kpi"><div class="k">실현 순손익</div><div class="v ${{pnlCls}}">${{sumPnl > 0 ? '+' : ''}}${{sumPnl.toLocaleString('ko-KR')}}원</div></div>
      `;

      const dows = ['월','화','수','목','금'];
      let html = dows.map((d) => `<div class="cal-dow">${{d}}</div>`).join('');
      const lastDay = new Date(calYear, calMonth, 0).getDate();
      let padded = false;
      for (let day = 1; day <= lastDay; day++) {{
        const dow = new Date(calYear, calMonth - 1, day).getDay(); // 0=일, 1=월 ... 5=금, 6=토
        if (dow === 0 || dow === 6) continue;
        if (!padded) {{
          for (let i = 0; i < (dow - 1); i++) html += '<div class="cal-cell empty"></div>';
          padded = true;
        }}
        const key = `${{prefix}}${{String(day).padStart(2, '0')}}`;
        const rec = CAL_DATA[key];
        if (!rec) {{
          html += `<div class="cal-cell"><div class="cal-day">${{day}}</div></div>`;
        }} else if (rec.untraded) {{
          const pct = Number(rec.avg_net_pct || 0);
          const cls = pct > 0 ? 'pos' : (pct < 0 ? 'neg' : 'flat');
          const pctStr = `${{pct > 0 ? '+' : ''}}${{pct.toFixed(2)}}%`;
          const tip = ('미진입 (봇 1·2순위 참고): ' + (rec.trades || []).map(t => `${{t.name}} ${{Number(t.net_pct||0) >= 0 ? '+' : ''}}${{Number(t.net_pct||0).toFixed(2)}}%`).join(' · ')).replace(/"/g, '&quot;');
          html += `<div class="cal-cell untraded ${{cls}}" title="${{tip}}">
            <div class="cal-day"><span>${{day}}</span><span class="cal-untraded-tag">미진입</span></div>
            <div class="cal-pct">${{pctStr}}</div>
            <div class="cal-sub">봇 ${{rec.win_cnt}}승${{rec.loss_cnt}}패</div>
          </div>`;
        }} else {{
          const pct = Number(rec.avg_net_pct || 0);
          const cls = pct > 0 ? 'pos' : (pct < 0 ? 'neg' : 'flat');
          const pctStr = `${{pct > 0 ? '+' : ''}}${{pct.toFixed(2)}}%`;
          const rPnl = Number(rec.real_pnl !== undefined ? rec.real_pnl : (rec.top2_pnl || 0));
          const pnlK = `${{rPnl > 0 ? '+' : ''}}${{Math.round(rPnl / 1000).toLocaleString('ko-KR')}}k`;
          const tip = (rec.trades || []).map(t => `${{t.name}} ${{Number(t.net_pct||0) >= 0 ? '+' : ''}}${{Number(t.net_pct||0).toFixed(2)}}%`).join(' · ').replace(/"/g, '&quot;');
          html += `<div class="cal-cell ${{cls}}"${{tip ? ` title="${{tip}}"` : ''}}>
            <div class="cal-day">${{day}}</div>
            <div class="cal-pct">${{pctStr}}</div>
            <div class="cal-sub">${{pnlK}} · ${{rec.win_cnt}}승${{rec.loss_cnt}}패</div>
          </div>`;
        }}
      }}
      document.getElementById('cal-grid').innerHTML = html;
    }}

    const _dayKeys = Object.keys(DAYBOT_CAL_DATA).sort();
    const _dayInitDate = _dayKeys.length ? _dayKeys[_dayKeys.length - 1] : new Date().toISOString().slice(0, 10);
    let dayCalYear = Number(_dayInitDate.slice(0, 4));
    let dayCalMonth = Number(_dayInitDate.slice(5, 7));

    function shiftDaybotCalMonth(delta) {{
      dayCalMonth += delta;
      if (dayCalMonth < 1) {{ dayCalMonth = 12; dayCalYear -= 1; }}
      if (dayCalMonth > 12) {{ dayCalMonth = 1; dayCalYear += 1; }}
      renderDaybotCalendar();
    }}

    function renderDaybotCalendar() {{
      document.getElementById('daybot-cal-month-lbl').textContent = `${{dayCalYear}}년 ${{dayCalMonth}}월`;
      const prefix = `${{dayCalYear}}-${{String(dayCalMonth).padStart(2, '0')}}-`;
      let recDays = 0, tradedDays = 0, sumPct = 0, totalSignals = 0, wins = 0, losses = 0, bes = 0, sitOuts = 0;
      Object.entries(DAYBOT_CAL_DATA).forEach(([dt, v]) => {{
        if (!dt.startsWith(prefix)) return;
        recDays += 1;
        const tot = Number(v.total || 0);
        totalSignals += tot;
        if (tot > 0) {{
          tradedDays += 1;
          sumPct += Number(v.avg_net_pct || 0);
        }} else {{
          sitOuts += 1;
        }}
        wins += Number(v.win_cnt || 0);
        losses += Number(v.loss_cnt || 0);
        bes += Number(v.be_cnt || 0);
      }});
      const avgPct = tradedDays ? (sumPct / tradedDays) : 0;
      const avgCls = avgPct > 0 ? 'pos' : (avgPct < 0 ? 'neg' : 'flat');
      document.getElementById('daybot-cal-kpis').innerHTML = `
        <div class="cal-kpi"><div class="k">관찰 / 포착</div><div class="v">${{recDays}}일 · ${{totalSignals}}건</div></div>
        <div class="cal-kpi"><div class="k">가상 전적 / 관망</div><div class="v">${{wins}}승${{losses}}패 · ${{sitOuts}}관망</div></div>
        <div class="cal-kpi"><div class="k">가상 평균 등락</div><div class="v ${{avgCls}}">${{avgPct > 0 ? '+' : ''}}${{avgPct.toFixed(2)}}%</div></div>
      `;

      const dows = ['일','월','화','수','목','금','토'];
      let html = dows.map((d, i) => `<div class="cal-dow ${{i===0?'sun':i===6?'sat':''}}">${{d}}</div>`).join('');
      const firstDow = new Date(dayCalYear, dayCalMonth - 1, 1).getDay();
      const lastDay = new Date(dayCalYear, dayCalMonth, 0).getDate();
      for (let i = 0; i < firstDow; i++) html += '<div class="cal-cell empty"></div>';
      for (let day = 1; day <= lastDay; day++) {{
        const key = `${{prefix}}${{String(day).padStart(2, '0')}}`;
        const rec = DAYBOT_CAL_DATA[key];
        if (!rec) {{
          html += `<div class="cal-cell"><div class="cal-day">${{day}}</div></div>`;
        }} else if (Number(rec.total || 0) === 0) {{
          html += `<div class="cal-cell flat">
            <div class="cal-day">${{day}}</div>
            <div class="cal-pct">관망</div>
            <div class="cal-sub">필터차단</div>
          </div>`;
        }} else {{
          const pct = Number(rec.avg_net_pct || 0);
          const cls = pct > 0 ? 'pos' : (pct < 0 ? 'neg' : 'flat');
          const pctStr = `${{pct > 0 ? '+' : ''}}${{pct.toFixed(2)}}%`;
          const subStr = (rec.win_cnt === 0 && rec.loss_cnt === 0 && rec.be_cnt > 0)
            ? `${{rec.be_cnt}}본절`
            : `${{rec.total}}건 · ${{rec.win_cnt}}승${{rec.loss_cnt}}패`;
          html += `<div class="cal-cell ${{cls}}">
            <div class="cal-day">${{day}}</div>
            <div class="cal-pct">${{pctStr}}</div>
            <div class="cal-sub">${{subStr}}</div>
          </div>`;
        }}
      }}
      document.getElementById('daybot-cal-grid').innerHTML = html;
    }}
    // Initial month HTML is pre-rendered statically at build time for zero CLS.
    </script>
    """

    home_body = f"""
    <section class="hero">
      <h1>{html.escape(SITE['name'])} ({html.escape(SITE['name_ko'])})</h1>
      <p>{html.escape(SITE['tagline'])} — 실제 데이터로 검증한 매매 규칙 백테스트와 AI 자동화 실험 기록</p>
    </section>
    <div class="home-layout">
      <div class="home-main">
        <div class="search-wrap">
          <input id="post-search" class="search-input" type="search" placeholder="글 제목이나 키워드 검색 (예: 종가베팅, 손절선, 토스증권)..." oninput="applyFilters()" />
        </div>
        <div class="cat-bar">{cat_btns}</div>
        <section class="post-grid" id="post-grid">
          {''.join(cards_html)}
        </section>
      </div>
      <aside class="home-sidebar">
        {cal_html}
      </aside>
    </div>
    <script>
    let _activeCat = 'all';
    function filterCat(cat, btn) {{
      _activeCat = cat;
      document.querySelectorAll('.cat-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      applyFilters();
    }}
    function applyFilters() {{
      const q = (document.getElementById('post-search')?.value || '').trim().toLowerCase();
      document.querySelectorAll('.post-card').forEach(el => {{
        const catOk = (_activeCat === 'all' || el.dataset.cat === _activeCat);
        const txtOk = (!q || el.textContent.toLowerCase().includes(q));
        el.style.display = (catOk && txtOk) ? 'block' : 'none';
      }});
    }}
    </script>
    """
    home_ld = [{
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": f"{SITE['name']} ({SITE['name_ko']})",
        "url": SITE["base_url"],
        "description": SITE["description"],
    }]
    home_ver = hashlib.md5(f"v5|home|{SITE['tagline']}".encode("utf-8")).hexdigest()[:8]
    home_og_rel = f"images/og-home-{home_ver}.png"
    home_og_ok = generate_og_png(os.path.join(DIST_DIR, home_og_rel), f"{SITE['name']} ({SITE['name_ko']})", "AI·파이썬 퀀트 실험실", SITE["tagline"], category="home")
    home_og_url = f"{SITE['base_url']}/{home_og_rel}" if home_og_ok else ""
    write_file("index.html", layout_html(
        f"{SITE['name']} ({SITE['name_ko']}) — {SITE['tagline']}",
        SITE["description"], home_body, f"{SITE['base_url']}/", home_ld, og_image=home_og_url, wide=True
    ))

    static_pages = {
        "about": (
            "PocketQuant 소개",
            "PocketQuant(포켓퀀트)는 직장인이 퇴근 후 데이터와 파이썬으로 매매 규칙을 검증하고 자동화 도구를 기록하는 1인 퀀트 데이터 실험실입니다.",
            """<article class="post">
            <h1>PocketQuant (포켓퀀트) 소개</h1>
            <p><strong>PocketQuant(포켓퀀트)</strong>는 감과 직관에 의존하는 매매에서 벗어나, <strong>실제 분봉 데이터와 백테스트 통계</strong>를 바탕으로 소액 자동화 투자를 연구하고 기록하는 1인 데이터 실험실입니다.</p>

            <h2>운영 취지와 배경</h2>
            <p>평일 낮 시간 동안 차트를 계속 지켜보기 어려운 직장인 투자자에게 가장 큰 적은 감정적 대응과 일관성 없는 청산입니다. PocketQuant는 비전공자 개인 투자자가 파이썬과 AI 도구를 활용해 매매 규칙을 코드로 옮기고, 조건주문과 자동화 파이프라인으로 실전 데이터를 축적해 가는 전 과정을 투명하게 공유하기 위해 만들어졌습니다.</p>

            <h2>주요 콘텐츠 카테고리</h2>
            <ul>
              <li><strong>투자 규칙 백테스트:</strong> 손절선, 분할 익절, 본절 보호선, 시간 청산, VWAP 지표, 거래비용과 슬리피지 등 개인 투자자가 실제로 궁금해하는 매매 규칙을 1분봉 과거 데이터와 통계 지표(승률, 프로핏 팩터, 최대 낙폭)로 비교 검증합니다.</li>
              <li><strong>AI 봇 실전 복기:</strong> 이미 결산이 완료된 거래만 대상으로 장중 5분봉 흐름, 실제 체결 수익률, 규칙대로 작동한 부분과 실수했던 지점을 사후 복기 형태로 기록합니다.</li>
              <li><strong>AI 자동화 노트:</strong> 증권사 조건주문 활용법, 클라우드 무료 서버 운영, WebSocket과 REST API 비교, AI 코딩 도구를 활용한 파이썬 봇 구축과 디버깅 실전 노하우를 다룹니다.</li>
            </ul>

            <h2>데이터 검증 및 기록 원칙</h2>
            <ul>
              <li><strong>제비용 반영 원칙:</strong> 모든 백테스트와 실전 복기 수익률은 증권사 왕복 수수료 및 거래세(약 0.23% 수준)를 차감한 순수익률 기준으로 계산합니다.</li>
              <li><strong>사후 결산 기록 원칙:</strong> 아직 보유 중이거나 미결산 상태인 종목은 다루지 않으며, 청산이 완료된 과거 데이터만 분석합니다.</li>
              <li><strong>독립적 운영 원칙:</strong> 본 사이트는 특정 종목을 추천하거나 유료 리딩방, 유료 강의를 운영하지 않습니다. 모든 글은 개인 연구 기록과 정보 제공을 목적으로 작성됩니다.</li>
            </ul>

            <p>콘텐츠 오류 제보나 데이터 관련 문의는 <a href="/contact/">문의하기 페이지</a>를 이용해 주세요.</p>
            </article>"""
        ),
        "privacy": (
            "개인정보처리방침",
            "PocketQuant(포켓퀀트)의 개인정보처리방침, 쿠키 사용, Google AdSense 맞춤 광고 정책 및 이용자 권리 안내입니다.",
            """<article class="post">
            <h1>개인정보처리방침</h1>
            <p>PocketQuant(이하 '본 사이트', https://pocketquantlab.com)는 방문자의 개인정보를 중요하게 생각하며, 「개인정보 보호법」 및 관련 법령을 준수합니다. 본 방침은 방문자가 사이트를 이용할 때 어떤 정보가 처리되는지와 쿠키 및 광고 설정 관리 방법을 안내합니다.</p>

            <h2>1. 수집하는 정보 및 이용 목적</h2>
            <p>본 사이트는 별도의 회원가입, 댓글 로그인, 결제 기능을 제공하지 않으며, 방문자의 성명, 주민등록번호, 전화번호 등 개인식별정보를 직접 수집하거나 저장하지 않습니다. 다만 웹사이트 보안 유지, 트래픽 분석, 서비스 품질 개선을 위해 호스팅 및 CDN 인프라(Cloudflare)를 통해 접속 IP, 브라우저 유형, 방문 일시, 참조 URL 등의 일반적인 웹 서버 접속 로그가 자동으로 처리될 수 있습니다.</p>
            <p>방문자가 이메일(<a href="/contact/">문의하기</a>)을 통해 직접 연락하는 경우, 해당 이메일 주소와 문의 내용은 답변 처리 목적으로만 사용되며 처리 완료 후 지체 없이 파기합니다.</p>

            <h2>2. 쿠키(Cookie) 및 Google AdSense 제3자 광고 안내</h2>
            <p>본 사이트는 운영 비용 충당을 위해 Google AdSense를 포함한 제3자 광고 서비스를 이용할 수 있습니다.</p>
            <ul>
              <li>Google을 비롯한 제3자 광고 공급업체는 쿠키를 사용하여 사용자의 본 사이트 및 다른 웹사이트 이전 방문 기록을 기반으로 관심사 기반 맞춤 광고를 게재할 수 있습니다.</li>
              <li>Google의 광고 쿠키 사용으로 Google 및 파트너는 사용자의 본 사이트 및 인터넷의 다른 사이트 방문 기록을 바탕으로 적절한 광고를 표시할 수 있습니다.</li>
              <li>사용자는 <a href="https://adssettings.google.com" target="_blank" rel="noopener noreferrer">Google 광고 설정</a>에서 맞춤 광고를 언제든지 거부(옵트아웃)할 수 있습니다.</li>
              <li>또한 <a href="https://www.aboutads.info/choices/" target="_blank" rel="noopener noreferrer">aboutads.info</a>를 방문하여 제3자 공급업체의 맞춤 광고용 쿠키 사용을 차단하거나, 사용 중인 웹 브라우저의 쿠키 차단 설정을 통해 쿠키 저장을 거부할 수 있습니다.</li>
            </ul>

            <h2>3. 외부 링크에 대한 책임</h2>
            <p>본 사이트의 게시물에는 참고 자료, 공식 문서, 외부 서비스로 연결되는 하이퍼링크가 포함될 수 있습니다. 외부 사이트의 개인정보 보호 관행은 본 사이트의 통제 범위를 벗어나므로, 이동한 외부 사이트의 개인정보처리방침을 별도로 확인하시기 바랍니다.</p>

            <h2>4. 개인정보 보호 문의 및 개정 이력</h2>
            <p>개인정보 처리와 관련한 문의, 열람 또는 삭제 요청은 <a href="/contact/">문의하기 페이지</a>에 안내된 이메일로 접수해 주시면 신속히 답변드리겠습니다.</p>
            <p style="color:var(--text-3);font-size:13px;">최초 시행일자: 2026년 12월 7일 · 최종 개정일자: 2026년 12월 28일</p>
            </article>"""
        ),
        "disclaimer": (
            "투자 면책고지",
            "PocketQuant(포켓퀀트)의 모든 백테스트, 차트 분석, 자동화 사례는 정보 제공 및 개인 연구 기록이며 투자 권유가 아닙니다.",
            """<article class="post">
            <h1>투자 유의 및 면책고지</h1>
            <p>PocketQuant(포켓퀀트)에 게시되는 모든 글, 백테스트 통계, 수익률 달력, 5분봉 차트 해석, 자동화 코드 설명은 <strong>정보 제공과 개인 연구 기록 목적</strong>으로만 작성되었습니다.</p>

            <h2>1. 투자자문 및 종목 추천 비해당</h2>
            <ul>
              <li>본 사이트 및 운영자는 자본시장과 금융투자업에 관한 법률상 투자자문업자 또는 유사투자자문업자가 아닙니다.</li>
              <li>어떠한 경우에도 특정 주식, ETF, 파생상품 등의 매수, 매도 또는 보유를 권유하거나 리딩하지 않습니다.</li>
              <li>실전 복기 글에 등장하는 종목명은 이미 청산이 완료된 과거 거래 기록을 설명하기 위한 사후 사례일 뿐, 향후 주가 방향에 대한 전망이나 추천이 아닙니다.</li>
            </ul>

            <h2>2. 백테스트 및 시뮬레이션 데이터의 한계</h2>
            <ul>
              <li>과거 1분봉 및 일봉 데이터를 활용한 백테스트 결과는 미래의 수익을 보장하지 않습니다.</li>
              <li>실제 주식 시장에서는 호가 공백, 체결 지연, 슬리피지, 거래량 급변, 서킷브레이커, 증권사 API 장애, 세금 및 수수료 정책 변경 등으로 인해 시뮬레이션과 실제 체결 결과가 크게 달라질 수 있습니다.</li>
              <li>자동화 스크립트나 조건주문 설정 예시를 참고하여 개인 환경에 적용할 때는 반드시 모의투자 또는 소액으로 충분한 사전 검증을 거쳐야 합니다.</li>
            </ul>

            <h2>3. 최종 투자 판단 및 손익 책임</h2>
            <p>본 사이트에 게재된 정보를 참고하여 내린 모든 투자 판단과 그에 따른 이익 또는 손실의 책임은 전적으로 투자자 본인에게 있으며, 본 사이트 운영자는 어떠한 법적·재무적 책임도 지지 않습니다.</p>
            <p style="color:var(--text-3);font-size:13px;">최종 업데이트: 2026년 12월 28일</p>
            </article>"""
        ),
        "contact": (
            "문의하기",
            "PocketQuant(포켓퀀트) 콘텐츠 오류 제보, 데이터 문의, 협업 제안 및 공식 소통 채널 안내입니다.",
            f"""<article class="post">
            <h1>문의하기</h1>
            <p>PocketQuant(포켓퀀트)를 방문해 주셔서 감사합니다. 게시된 백테스트 데이터나 계산식 오류 제보, 자동화 가이드 개선 제안, 콘텐츠 협업 문의는 아래 공식 이메일로 연락해 주세요.</p>

            <h2>공식 연락처</h2>
            <blockquote>이메일: <strong>{html.escape(SITE['email'])}</strong><br />공식 스레드(Threads): <strong>@poketfin</strong></blockquote>

            <h2>문의 시 함께 적어주시면 빠른 확인에 도움이 됩니다</h2>
            <ul>
              <li><strong>오류 제보 및 수정 요청:</strong> 해당 게시글의 제목 또는 URL, 수정이 필요한 수치나 문장</li>
              <li><strong>콘텐츠 주제 제안:</strong> 백테스트로 검증해 보았으면 하는 매매 규칙이나 자동화 도구 주제</li>
              <li><strong>협업 및 기타 문의:</strong> 소속 또는 소개, 제안 내용, 회신받으실 연락처</li>
            </ul>

            <h2>답변이 어려운 문의</h2>
            <ul>
              <li>개별 종목의 매수·매도 시점 상담, 목표가 문의, 포트폴리오 진단 등 투자 자문에 해당하는 요청</li>
              <li>비공개 개인 전략 코드의 전체 소스코드 요청 또는 타인 계좌 대리 세팅 요청</li>
            </ul>

            <p>접수된 문의는 평일 기준 순차적으로 확인 후 회신드립니다. 개인정보 처리에 관한 사항은 <a href="/privacy/">개인정보처리방침</a>을 참고해 주세요.</p>
            </article>"""
        ),
    }
    for slug, (stitle, sdesc, sbody) in static_pages.items():
        write_file(f"{slug}/index.html", layout_html(
            f"{stitle} | {SITE['name']}", sdesc, sbody, f"{SITE['base_url']}/{slug}/"
        ))

    # Dedicated category pages
    cat_urls = []
    for ck, cv in CATEGORIES.items():
        c_posts = [p for p in posts if p["category"] == ck]
        c_pages = max(1, math.ceil(len(c_posts) / 10))
        c_url = f"{SITE['base_url']}/category/{ck}/"
        cat_urls.append(c_url)
        for page_num in range(1, c_pages + 1):
            start = (page_num - 1) * 10
            p_slice = c_posts[start:start+10]
            p_cards = []
            for p in p_slice:
                ci = CATEGORIES.get(p["category"], CATEGORIES["backtest"])
                p_cards.append(f'''
                <a class="post-card" data-cat="{p['category']}" href="{p['url']}">
                  <div class="post-meta">
                    <span class="cat-pill">{html.escape(ci['label'])}</span>
                    <span>{html.escape(p['date'])}</span>
                    <span>· 약 {p['read_min']}분</span>
                  </div>
                  <h2>{html.escape(p['title'])}</h2>
                  <p>{html.escape(p['description'])}</p>
                </a>''')
            p_list_html = '<div class="post-grid">' + '\n'.join(p_cards) + '</div>'
            p_nav_html = "" 
            c_body = f'''
            <div class="cat-header">
              <h1>{html.escape(cv["label"])}</h1>
              <p style="color:var(--text-2); margin-top:6px;">{html.escape(cv.get("desc", cv["label"]))}</p>
            </div>
            {p_list_html}
            {p_nav_html}
            '''
            out_p = f"category/{ck}/index.html" if page_num == 1 else f"category/{ck}/page/{page_num}/index.html"
            write_file(out_p, layout_html(
                f"{cv['label']} - {page_num}페이지 | {SITE['name']}",
                cv.get("desc", cv["label"]),
                c_body,
                f"{SITE['base_url']}/{out_p.replace('index.html', '')}"
            ))

    body_404 = """
    <article class="post" style="text-align:center; padding:60px 0;">
      <h1>페이지를 찾을 수 없습니다 (404)</h1>
      <p style="color:var(--text-2);">요청하신 주소가 변경되었거나 삭제되었을 수 있습니다.</p>
      <p style="margin-top:24px;"><a href="/" style="font-weight:700;">← PocketQuant 홈으로 이동하기</a></p>
    </article>
    """
    write_file("404.html", layout_html(f"페이지를 찾을 수 없습니다 | {SITE['name']}", SITE["description"], body_404, f"{SITE['base_url']}/404.html"))

    today_str = datetime.date.today().isoformat()
    sm_entries = []
    sm_entries.append(f"  <url>\n    <loc>{SITE['base_url']}/</loc>\n    <lastmod>{today_str}</lastmod>\n  </url>")
    for _p in posts:
        _pdate = _p.get("date", today_str)
        sm_entries.append(f"  <url>\n    <loc>{SITE['base_url']}{_p['url']}</loc>\n    <lastmod>{_pdate}</lastmod>\n  </url>")

    sm_xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join(sm_entries) + '\n</urlset>\n'
    write_file("sitemap.xml", sm_xml)
    write_file("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE['base_url']}/sitemap.xml\n")


    rss_items = "\n".join(
        f"  <item><title>{html.escape(p['title'])}</title><link>{SITE['base_url']}{p['url']}</link>"
        f"<description>{html.escape(p['description'])}</description><pubDate>{p['date']}</pubDate></item>"
        for p in posts[:20]
    )
    write_file("rss.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{html.escape(SITE["name"])}</title><link>{SITE["base_url"]}</link><description>{html.escape(SITE["description"])}</description>\n{rss_items}\n</channel></rss>\n')

    llms_lines = [
        f"# {SITE['name']} ({SITE['name_ko']})",
        f"> {SITE['description']}",
        "",
        "## Key Articles & Original Backtest Data",
    ] + [f"- [{p['title']}]({SITE['base_url']}{p['url']}): {p['summary']}" for p in posts]
    write_file("llms.txt", "\n".join(llms_lines) + "\n")

    print(f"[OK] Built {len(posts)} posts + {len(static_pages)} pages -> {DIST_DIR}")


if __name__ == "__main__":
    build()
