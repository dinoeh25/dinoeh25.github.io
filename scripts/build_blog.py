#!/usr/bin/env python3
"""알짜 금융 계산기 블로그 정적 페이지 빌더 (표준 라이브러리만 사용).

사용법 (저장소 루트에서):
    python3 scripts/build_blog.py

하는 일:
  1. blog/_src/*.md 를 읽어 blog/<slug>/index.html 게시글 페이지를 만든다.
  2. blog/index.html 목록 페이지를 날짜 최신순으로 다시 만든다.
  3. sitemap.xml 에 /blog/ 와 모든 게시글 URL 을 반영한다.

새 글을 올릴 때:
  1. blog/_src/YYYY-MM-DD-영문슬러그.md 파일을 만든다.
     맨 위 --- 프런트매터 ---
       title: 글 제목 (필수)
       date: YYYY-MM-DD (필수, 파일명 앞 날짜와 같게)
       category: 배지에 표시할 분류 (필수, 예: 생활경제 / 핫이슈)
       summary: 목록 카드에 보여 줄 1~2문장 요약 (필수)
       description: <meta name="description"> 용 문장 (선택, 없으면 summary 사용)
       tags: 쉼표로 구분한 태그 (선택)
       related: 함께 보여 줄 계산기 키, 쉼표 구분 (선택: salary, jeonse-wolse, freelancer-tax, severance, unemployment)
       sources: 참고 자료, '|' 로 구분 (선택)
     그 아래 마크다운 본문:
       ## 소제목 / ### 소제목 / - 목록 / 1. 목록 / > 인용 / **굵게** / [링크](주소)
  2. python3 scripts/build_blog.py 실행
  3. git add -A && git commit -m "Add blog post: ..." && git push origin main
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLOG_DIR = ROOT / "blog"
SRC_DIR = BLOG_DIR / "_src"
SITEMAP = ROOT / "sitemap.xml"

SITE_NAME = "알짜 금융 계산기"
BASE_URL = "https://dinoeh25.github.io"
ADSENSE_CLIENT = "ca-pub-3778130581679307"
GA4_ID = "G-M5PMNTBXB5"  # Google Analytics 4 측정 ID (dinoeh25.github.io)
BLOG_TITLE = "블로그"
BLOG_DESC = (
    "생활에 바로 쓸모 있는 돈·경제·핫이슈를 공식 발표와 보도 내용을 바탕으로 "
    "쉽게 정리해 올려요. ✍️"
)

CALCULATORS = {
    "salary": {
        "path": "/salary/",
        "icon": "💵",
        "name": "2026~2027 연봉·월급 실수령액 계산기",
        "desc": "4대보험과 근로소득세를 뺀 월 예상 실수령액을 바로 계산해 보세요.",
    },
    "jeonse-wolse": {
        "path": "/jeonse-wolse/",
        "icon": "🏠",
        "name": "전세 vs 월세·대출 이자 손익 비교 계산기",
        "desc": "전세대출 이자·기회비용과 월세를 비교해 월 실질 주거비를 계산해요.",
    },
    "freelancer-tax": {
        "path": "/freelancer-tax/",
        "icon": "🧾",
        "name": "프리랜서 3.3%·부업 소득 계산기",
        "desc": "3.3% 원천징수 실수령액과 5월 종합소득세 예상액을 확인해 보세요.",
    },
    "severance": {
        "path": "/severance/",
        "icon": "💼",
        "name": "퇴직금·퇴직소득세 계산기",
        "desc": "평균임금과 법정 퇴직금, 통상임금 하한, 퇴직소득세를 간이 추정해 보세요.",
    },
    "unemployment": {
        "path": "/unemployment/",
        "icon": "📋",
        "name": "실업급여(구직급여) 계산기",
        "desc": "2026·2027 상·하한액과 소정급여일수, 예상 총 수급액을 계산해 보세요.",
    },
}

# 고정 페이지 (sitemap.xml 에 항상 들어가는 계산기·안내 페이지)
STATIC_PAGES = [
    ("/", "2026-12-22", "weekly", "1.0"),
    ("/salary/", "2026-12-16", "monthly", "0.9"),
    ("/jeonse-wolse/", "2026-12-16", "monthly", "0.9"),
    ("/freelancer-tax/", "2026-12-16", "monthly", "0.9"),
    ("/severance/", "2026-12-22", "monthly", "0.9"),
    ("/unemployment/", "2026-12-22", "monthly", "0.9"),
    ("/about.html", "2026-12-22", "yearly", "0.3"),
    ("/privacy.html", "2026-12-16", "yearly", "0.3"),
]

# 기존 계산기 페이지와 같은 색·서체·헤더/푸터 디자인을 그대로 쓰고,
# 블로그 목록 카드·본문 서식만 추가한다.
BLOG_CSS = """
    :root {
      --bg: #f3f5fa; --card: #ffffff; --ink: #111827; --ink-2: #374151; --muted: #6b7280;
      --line: #e5e7eb; --line-2: #d1d5db; --brand: #2563eb; --brand-dark: #1d4ed8;
      --brand-soft: #eff6ff; --brand-softer: #f8fbff; --ok: #047857; --ok-soft: #ecfdf5;
      --warn: #b45309; --warn-soft: #fffbeb; --plan: #6d28d9; --plan-soft: #f5f3ff;
      --radius: 18px; --shadow: 0 1px 2px rgba(17, 24, 39, .04), 0 8px 24px rgba(17, 24, 39, .06);
    }
    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; -webkit-text-size-adjust: 100%; }
    body {
      margin: 0; background: var(--bg); color: var(--ink);
      font-family: "Pretendard", -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Noto Sans KR", "Malgun Gothic", "Segoe UI", Roboto, sans-serif;
      line-height: 1.7; font-size: 16px; word-break: keep-all;
    }
    a { color: var(--brand-dark); }
    .wrap { width: 100%; max-width: 760px; margin: 0 auto; padding: 0 16px; }

    .site-header {
      position: sticky; top: 0; z-index: 20;
      background: rgba(255, 255, 255, .92);
      backdrop-filter: saturate(1.4) blur(10px); -webkit-backdrop-filter: saturate(1.4) blur(10px);
      border-bottom: 1px solid var(--line);
    }
    .header-inner { display: flex; align-items: center; justify-content: space-between; gap: 12px; height: 54px; }
    .brand { font-weight: 800; font-size: 1.02rem; text-decoration: none; color: var(--ink); letter-spacing: -.01em; white-space: nowrap; }
    .nav { display: flex; gap: 2px; overflow-x: auto; scrollbar-width: none; }
    .nav::-webkit-scrollbar { display: none; }
    .nav a { text-decoration: none; color: var(--ink-2); font-size: .86rem; font-weight: 600; padding: 6px 9px; border-radius: 9px; white-space: nowrap; }
    .nav a:hover { background: var(--brand-soft); color: var(--brand-dark); }
    .nav a[aria-current="page"] { background: var(--brand); color: #fff; }

    .hero { padding: 28px 2px 8px; }
    .hero h1 { margin: 0 0 8px; font-size: 1.7rem; line-height: 1.3; letter-spacing: -.02em; font-weight: 800; }
    .hero p { margin: 0; color: var(--ink-2); font-size: .95rem; }
    .hero .badges { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
    .badge {
      display: inline-flex; align-items: center; gap: 4px; font-size: .76rem; font-weight: 700;
      color: var(--brand-dark); background: var(--brand-soft); border: 1px solid #dbeafe;
      padding: 4px 9px; border-radius: 999px;
    }

    .card {
      background: var(--card); border: 1px solid var(--line); border-radius: var(--radius);
      box-shadow: var(--shadow); padding: 22px 20px; margin: 14px 0;
    }
    .card h2 { margin: 0 0 10px; font-size: 1.2rem; letter-spacing: -.015em; font-weight: 800; }
    .card .small { font-size: .82rem; color: var(--muted); }

    /* ---------- 목록 ---------- */
    .post-list { display: grid; gap: 14px; margin: 14px 0; }
    .post-card {
      display: block; text-decoration: none; color: inherit; background: var(--card);
      border: 1px solid var(--line); border-radius: var(--radius); box-shadow: var(--shadow);
      padding: 20px 18px; transition: transform .15s, box-shadow .15s, border-color .15s;
    }
    .post-card:hover { border-color: #bfdbfe; transform: translateY(-2px); box-shadow: 0 10px 28px rgba(37, 99, 235, .13); }
    .post-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 8px; font-size: .78rem; font-weight: 600; color: var(--muted); }
    .cat-badge {
      display: inline-block; font-size: .72rem; font-weight: 800; line-height: 1.45;
      color: var(--brand-dark); background: var(--brand-soft); border: 1px solid #dbeafe;
      padding: 2px 9px; border-radius: 999px;
    }
    .post-card h2 { margin: 0 0 8px; font-size: 1.12rem; line-height: 1.42; letter-spacing: -.01em; font-weight: 800; color: var(--ink); }
    .post-card p { margin: 0 0 10px; font-size: .9rem; color: var(--ink-2); }
    .post-card .go { font-size: .86rem; font-weight: 800; color: var(--brand-dark); }
    .empty-note { text-align: center; color: var(--muted); font-size: .9rem; padding: 26px 10px; }

    /* ---------- 게시글 ---------- */
    .post-hero { padding: 26px 2px 6px; }
    .post-hero h1 { margin: 10px 0 10px; font-size: 1.58rem; line-height: 1.38; letter-spacing: -.02em; font-weight: 800; }
    .post-hero .lead { margin: 0; color: var(--ink-2); font-size: .95rem; }
    .back-link { margin: 12px 0 0; font-size: .84rem; font-weight: 700; }
    .back-link a { text-decoration: none; }
    .back-link a:hover { text-decoration: underline; }

    .post-body { padding: 24px 20px; }
    .post-body p { margin: 13px 0; font-size: .95rem; line-height: 1.85; color: var(--ink-2); }
    .post-body h2 { margin: 28px 0 8px; font-size: 1.13rem; line-height: 1.45; letter-spacing: -.01em; font-weight: 800; color: var(--ink); }
    .post-body h3 { margin: 18px 0 4px; font-size: 1rem; line-height: 1.5; font-weight: 800; color: var(--ink); }
    .post-body ul, .post-body ol { margin: 8px 0 14px; padding-left: 20px; font-size: .93rem; color: var(--ink-2); }
    .post-body li { margin: 6px 0; line-height: 1.75; }
    .post-body strong { color: var(--ink); }
    .post-body a { overflow-wrap: anywhere; }
    .post-body blockquote {
      margin: 14px 0; padding: 10px 14px; border-left: 3px solid var(--brand);
      background: var(--brand-softer); border-radius: 0 10px 10px 0;
    }
    .post-body blockquote p { margin: 0; }
    .post-body hr { border: none; border-top: 1px solid var(--line); margin: 22px 0; }
    .post-body code { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: .88em; background: #f1f5f9; padding: 1px 5px; border-radius: 5px; }

    .tags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 18px; }
    .tag {
      display: inline-block; font-size: .74rem; font-weight: 700; line-height: 1.4;
      color: var(--brand-dark); background: var(--brand-soft); border: 1px solid #dbeafe;
      padding: 3px 8px; border-radius: 999px; text-decoration: none;
    }

    .source-box {
      margin-top: 16px; padding: 12px 14px; border-radius: 12px;
      background: var(--brand-softer); border: 1px solid #dbeafe;
      font-size: .82rem; color: var(--ink-2);
    }
    .source-box b { display: block; color: var(--brand-dark); margin-bottom: 2px; }
    .source-box ul { margin: 4px 0 0; padding-left: 18px; }
    .source-box li { margin: 2px 0; }

    .related { margin-top: 14px; }
    .related h2 { margin: 0 0 4px; font-size: 1.1rem; letter-spacing: -.015em; font-weight: 800; }
    .related p { margin: 0 0 10px; font-size: .84rem; color: var(--muted); }
    .calc-list { display: grid; gap: 10px; }
    .calc-link { display: block; padding: 13px 14px; border: 1px solid var(--line); border-radius: 12px; text-decoration: none; color: inherit; background: #fff; }
    .calc-link:hover { border-color: #bfdbfe; background: var(--brand-softer); }
    .calc-link strong { display: block; font-size: .95rem; color: var(--brand-dark); }
    .calc-link span { display: block; font-size: .82rem; color: var(--muted); margin-top: 2px; }

    .ad-slot {
      margin: 14px 0; min-height: 96px; display: flex; align-items: center; justify-content: center;
      border: 1px dashed #cbd5e1; border-radius: 14px; background: #fff; color: #94a3b8;
      font-size: .8rem; text-align: center; padding: 10px;
    }
    .callout {
      margin-top: 14px; padding: 12px 14px; border-radius: 12px; font-size: .82rem;
      background: var(--warn-soft); border: 1px solid #fde68a; color: #78350f;
    }

    .site-footer { padding: 22px 2px 44px; color: var(--muted); font-size: .78rem; line-height: 1.65; }
    .site-footer strong { color: var(--ink-2); }
    .footer-links { display: flex; flex-wrap: wrap; gap: 6px 14px; margin-bottom: 8px; }
    .footer-links a { color: var(--ink-2); font-weight: 700; text-decoration: none; }
    .footer-links a:hover { text-decoration: underline; }
    .site-footer p { margin: 6px 0 0; }

    @media (max-width: 420px) {
      .hero h1 { font-size: 1.48rem; }
      .post-hero h1 { font-size: 1.36rem; }
      .card, .post-body { padding: 18px 15px; }
    }
    @media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } * { transition: none !important; } }
"""


# ------------------------------------------------------------------ read sources
def parse_post(path: Path) -> dict:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise ValueError(f"{path.name}: 프런트매터(---)로 시작해야 합니다.")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise ValueError(f"{path.name}: 프런트매터가 닫히지 않았습니다.")
    meta_raw = text[4:end]
    body = text[end + 5:].strip()
    meta: dict[str, str] = {}
    for line in meta_raw.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise ValueError(f"{path.name}: 프런트매터 줄을 해석할 수 없습니다: {line!r}")
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip()

    for key in ("title", "date", "category", "summary"):
        if not meta.get(key):
            raise ValueError(f"{path.name}: 프런트매터 '{key}' 값이 필요합니다.")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", meta["date"]):
        raise ValueError(f"{path.name}: date 는 YYYY-MM-DD 형식이어야 합니다.")

    slug = path.stem
    related = [x.strip() for x in meta.get("related", "").split(",") if x.strip()]
    for r in related:
        if r not in CALCULATORS:
            raise ValueError(f"{path.name}: 알 수 없는 related 계산기 '{r}'")
    if not related:
        related = list(CALCULATORS)

    return {
        "slug": slug,
        "title": meta["title"],
        "date": meta["date"],
        "category": meta["category"],
        "summary": meta["summary"],
        "description": meta.get("description") or meta["summary"],
        "tags": [t.strip().lstrip("#") for t in meta.get("tags", "").split(",") if t.strip()],
        "related": related,
        "sources": [s.strip() for s in meta.get("sources", "").split("|") if s.strip()],
        "body_md": body,
        "source_file": path.name,
    }


# ------------------------------------------------------------------ markdown
def inline_md(text: str) -> str:
    s = html.escape(text, quote=False)

    def _link(m: re.Match) -> str:
        label, url = m.group(1), m.group(2)
        url_attr = html.escape(url, quote=True)
        if url.startswith("http://") or url.startswith("https://"):
            return f'<a href="{url_attr}" target="_blank" rel="noopener">{label}</a>'
        return f'<a href="{url_attr}">{label}</a>'

    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _link, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    return s


def render_markdown(body: str) -> str:
    out: list[str] = []
    para: list[str] = []
    list_type: str | None = None

    def flush_para() -> None:
        nonlocal para
        if para:
            out.append("<p>" + "<br>\n".join(inline_md(x) for x in para) + "</p>")
            para = []

    def close_list() -> None:
        nonlocal list_type
        if list_type:
            out.append(f"</{list_type}>")
            list_type = None

    for raw in body.splitlines():
        stripped = raw.strip()
        if not stripped:
            flush_para()
            close_list()
            continue
        if stripped.startswith("### "):
            flush_para(); close_list()
            out.append(f"<h3>{inline_md(stripped[4:].strip())}</h3>")
            continue
        if stripped.startswith("## ") or stripped.startswith("# "):
            flush_para(); close_list()
            text = stripped[3:].strip() if stripped.startswith("## ") else stripped[2:].strip()
            out.append(f"<h2>{inline_md(text)}</h2>")
            continue
        if stripped in ("---", "***"):
            flush_para(); close_list()
            out.append("<hr>")
            continue
        m_ul = re.match(r"^[-•*]\s+(.*)$", stripped)
        m_ol = re.match(r"^\d+[.)]\s+(.*)$", stripped)
        if m_ul:
            flush_para()
            if list_type != "ul":
                close_list(); out.append("<ul>"); list_type = "ul"
            out.append(f"<li>{inline_md(m_ul.group(1))}</li>")
            continue
        if m_ol:
            flush_para()
            if list_type != "ol":
                close_list(); out.append("<ol>"); list_type = "ol"
            out.append(f"<li>{inline_md(m_ol.group(1))}</li>")
            continue
        if stripped.startswith("> "):
            flush_para(); close_list()
            out.append(f"<blockquote><p>{inline_md(stripped[2:].strip())}</p></blockquote>")
            continue
        if list_type:
            close_list()
        para.append(stripped)

    flush_para()
    close_list()
    return "\n".join(out)


# ------------------------------------------------------------------ html pieces
def esc(s: str) -> str:
    return html.escape(s, quote=True)


def jsonld_script(data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{payload}\n</script>'


def head_html(title: str, description: str, canonical_url: str, og_type: str, extra_head: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <meta name="robots" content="index, follow">
  <meta name="theme-color" content="#2563eb">
  <link rel="canonical" href="{esc(canonical_url)}">

  <meta property="og:type" content="{esc(og_type)}">
  <meta property="og:locale" content="ko_KR">
  <meta property="og:site_name" content="{esc(SITE_NAME)}">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="{esc(canonical_url)}">
  <meta name="twitter:card" content="summary">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">

  <!-- Google AdSense -->
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT}" crossorigin="anonymous"></script>
  <meta name="google-adsense-account" content="{ADSENSE_CLIENT}">

  <!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id={GA4_ID}"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', '{GA4_ID}');
  </script>
{extra_head}
  <style>{BLOG_CSS}  </style>
</head>
<body>

<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="/">💰 {esc(SITE_NAME)}</a>
    <nav class="nav" aria-label="주요 메뉴">
      <a href="/">홈</a>
      <a href="/salary/">실수령액</a>
      <a href="/jeonse-wolse/">전월세</a>
      <a href="/freelancer-tax/">3.3% 계산기</a>
      <a href="/severance/">퇴직금</a>
      <a href="/unemployment/">실업급여</a>
      <a href="/blog/" aria-current="page">블로그</a>
    </nav>
  </div>
</header>
"""


def footer_html() -> str:
    return f"""
  <footer class="site-footer">
    <div class="footer-links">
      <a href="/blog/">블로그</a>
      <a href="/about.html">사이트 소개</a>
      <a href="/privacy.html">개인정보처리방침</a>
      <a href="mailto:dinoeh25@gmail.com">문의</a>
      <a href="/salary/">실수령액 계산기</a>
      <a href="/jeonse-wolse/">전월세 계산기</a>
      <a href="/freelancer-tax/">프리랜서 3.3% 계산기</a>
      <a href="/severance/">퇴직금 계산기</a>
      <a href="/unemployment/">실업급여 계산기</a>
    </div>
    <p><strong>면책 안내</strong> — 블로그 글은 공개된 공식 발표·보도자료 등을 바탕으로 정리한 참고용 정보이며, 법적·세무적·금융 자문이 아닙니다. 실제 조건과 금액은 관련 기관의 공식 안내를 확인하세요.</p>
    <p>© 2026 {esc(SITE_NAME)} · <a href="#top">맨 위로 ↑</a></p>
  </footer>
</main>

</body>
</html>
"""


def tags_html(tags: list[str]) -> str:
    if not tags:
        return ""
    items = "".join(f'<span class="tag">#{esc(t)}</span>' for t in tags)
    return f'<div class="tags" aria-label="태그">{items}</div>'


def related_html(keys: list[str]) -> str:
    links = "".join(
        f'<a class="calc-link" href="{CALCULATORS[k]["path"]}">'
        f'<strong>{CALCULATORS[k]["icon"]} {esc(CALCULATORS[k]["name"])}</strong>'
        f'<span>{esc(CALCULATORS[k]["desc"])}</span></a>'
        for k in keys
    )
    return f"""
  <section class="card related" aria-labelledby="related-title">
    <h2 id="related-title">함께 쓰면 좋은 계산기</h2>
    <p>{esc(SITE_NAME)}의 무료 생활 금융 계산기예요. 로그인 없이 바로 써 볼 수 있어요.</p>
    <div class="calc-list">{links}</div>
  </section>
"""


def sources_html(sources: list[str], date: str) -> str:
    items = "".join(f"<li>{esc(s)}</li>" for s in sources)
    listed = f"<ul>{items}</ul>" if sources else ""
    return f'<div class="source-box"><b>참고한 공식 자료</b>이 글은 {esc(date)} 기준으로 확인한 내용을 정리했어요.{listed}</div>'


# ------------------------------------------------------------------ pages
def build_post_page(post: dict) -> str:
    url = f"{BASE_URL}/blog/{post['slug']}/"
    title_tag = f"{post['title']} | {BLOG_TITLE} | {SITE_NAME}"
    ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post["title"],
        "description": post["description"],
        "datePublished": post["date"],
        "dateModified": post["date"],
        "inLanguage": "ko-KR",
        "author": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL + "/"},
        "publisher": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL + "/"},
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "keywords": ", ".join(post["tags"]),
        "articleSection": post["category"],
    }
    head = head_html(title_tag, post["description"], url, "article", "\n  " + jsonld_script(ld))
    body_html = render_markdown(post["body_md"])
    sources = sources_html(post["sources"], post["date"])
    related = related_html(post["related"])
    return f"""{head}
<main id="top" class="wrap">

  <section class="post-hero">
    <div class="post-meta">
      <span class="cat-badge">{esc(post["category"])}</span>
      <time datetime="{post["date"]}">{post["date"]}</time>
    </div>
    <h1>{esc(post["title"])}</h1>
    <p class="lead">{esc(post["summary"])}</p>
    <p class="back-link"><a href="/blog/">← 블로그 전체 글 보기</a></p>
  </section>

  <article class="card post-body">
{body_html}
{tags_html(post["tags"])}
{sources}
  </article>

  <div class="ad-slot" id="ad-bottom" aria-label="광고 영역">
    <span class="ad-placeholder">광고 자리 · 블로그 글 하단</span>
  </div>
{related}
  <div class="ad-slot" id="ad-related" aria-label="광고 영역">
    <span class="ad-placeholder">광고 자리 · 관련 콘텐츠 하단</span>
  </div>
{footer_html()}"""


def build_index_page(posts: list[dict]) -> str:
    url = f"{BASE_URL}/blog/"
    title_tag = f"{BLOG_TITLE} | {SITE_NAME}"
    ld = {
        "@context": "https://schema.org",
        "@type": "Blog",
        "name": f"{SITE_NAME} 블로그",
        "url": url,
        "description": BLOG_DESC,
        "inLanguage": "ko-KR",
        "publisher": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL + "/"},
        "blogPost": [
            {
                "@type": "BlogPosting",
                "headline": p["title"],
                "url": f"{BASE_URL}/blog/{p['slug']}/",
                "datePublished": p["date"],
            }
            for p in posts
        ],
    }
    head = head_html(title_tag, BLOG_DESC, url, "website", "\n  " + jsonld_script(ld))

    cards = []
    for p in posts:
        cards.append(f"""    <a class="post-card" href="/blog/{esc(p['slug'])}/">
      <div class="post-meta">
        <span class="cat-badge">{esc(p['category'])}</span>
        <time datetime="{p['date']}">{p['date']}</time>
      </div>
      <h2>{esc(p['title'])}</h2>
      <p>{esc(p['summary'])}</p>
      <span class="go">글 읽기 →</span>
    </a>""")
    if cards:
        listing = '<div class="post-list">\n' + "\n".join(cards) + "\n  </div>"
    else:
        listing = '<div class="card empty-note">아직 올린 글이 없어요. 곧 새로운 글로 찾아올게요! ✍️</div>'

    return f"""{head}
<main id="top" class="wrap">

  <section class="hero">
    <h1>✍️ {BLOG_TITLE}</h1>
    <p>{esc(BLOG_DESC)}</p>
    <div class="badges">
      <span class="badge">✔ 공식 발표·보도 내용만</span>
      <span class="badge">✔ 쉽고 편하게 읽는 요약</span>
      <span class="badge">📮 총 {len(posts)}편의 글</span>
    </div>
  </section>

  {listing}

  <div class="ad-slot" id="ad-bottom" aria-label="광고 영역">
    <span class="ad-placeholder">광고 자리 · 블로그 목록 하단</span>
  </div>

  <section class="card">
    <h2>알짜 금융 계산기도 함께 써 보세요</h2>
    <p class="small">연봉 실수령액, 전세·월세 비교, 프리랜서 3.3%, 퇴직금, 실업급여 계산을 로그인 없이 무료로 할 수 있어요.</p>
    <div class="calc-list" style="margin-top:10px">
      <a class="calc-link" href="/salary/"><strong>💵 2026~2027 연봉·월급 실수령액 계산기</strong><span>4대보험과 세금을 뺀 월 예상 실수령액</span></a>
      <a class="calc-link" href="/jeonse-wolse/"><strong>🏠 전세 vs 월세·대출 이자 손익 비교 계산기</strong><span>월 실질 주거비와 연간 차이 비교</span></a>
      <a class="calc-link" href="/freelancer-tax/"><strong>🧾 프리랜서 3.3%·부업 소득 계산기</strong><span>3.3% 원천징수 실수령액과 종합소득세 예상</span></a>
      <a class="calc-link" href="/severance/"><strong>💼 퇴직금·퇴직소득세 계산기</strong><span>평균임금과 법정 퇴직금, 통상임금 하한, 퇴직소득세 간이 추정</span></a>
      <a class="calc-link" href="/unemployment/"><strong>📋 실업급여(구직급여) 계산기</strong><span>2026·2027 상·하한액과 소정급여일수, 예상 총 수급액</span></a>
    </div>
  </section>
{footer_html()}"""


def build_sitemap_xml(posts: list[dict]) -> str:
    info_paths = ("/about.html", "/privacy.html")
    calc_pages = [e for e in STATIC_PAGES if e[0] not in info_paths]
    info_pages = [e for e in STATIC_PAGES if e[0] in info_paths]
    entries: list[tuple[str, str, str, str]] = list(calc_pages)
    latest = max((p["date"] for p in posts), default="2026-12-19")
    entries.append(("/blog/", latest, "daily", "0.9"))
    for p in posts:
        entries.append((f"/blog/{p['slug']}/", p["date"], "monthly", "0.8"))
    entries.extend(info_pages)

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, lastmod, changefreq, priority in entries:
        lines.extend([
            "  <url>",
            f"    <loc>{BASE_URL}{loc}</loc>",
            f"    <lastmod>{lastmod}</lastmod>",
            f"    <changefreq>{changefreq}</changefreq>",
            f"    <priority>{priority}</priority>",
            "  </url>",
        ])
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def main() -> int:
    if not SRC_DIR.is_dir():
        print(f"소스 폴더가 없습니다: {SRC_DIR}", file=sys.stderr)
        return 1

    posts = [parse_post(p) for p in sorted(SRC_DIR.glob("*.md"))]
    for p in posts:
        m = re.match(r"^(\d{4}-\d{2}-\d{2})-", p["slug"])
        if m and m.group(1) != p["date"]:
            print(f"경고: {p['source_file']} 파일명 날짜({m.group(1)})와 date({p['date']})가 달라요.", file=sys.stderr)
    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)

    # 본문이 비어 있는 글이 있으면 페이지를 만들지 않는다.
    for p in posts:
        if not p["body_md"]:
            raise ValueError(f"{p['source_file']}: 본문이 비어 있습니다.")

    for p in posts:
        out_dir = BLOG_DIR / p["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(build_post_page(p), encoding="utf-8")
        print(f"  post  -> blog/{p['slug']}/index.html")

    (BLOG_DIR / "index.html").write_text(build_index_page(posts), encoding="utf-8")
    print("  index -> blog/index.html")

    SITEMAP.write_text(build_sitemap_xml(posts), encoding="utf-8")
    print(f"  sitemap -> sitemap.xml ({len(posts)} posts + /blog/)")

    # 빌드 결과 기본 검증
    for p in posts:
        f = BLOG_DIR / p["slug"] / "index.html"
        text = f.read_text(encoding="utf-8")
        assert f"{BASE_URL}/blog/{p['slug']}/" in text, f"canonical 누락: {p['slug']}"
        assert "ca-pub-3778130581679307" in text, f"AdSense 코드 누락: {p['slug']}"
    print(f"완료: 게시글 {len(posts)}편")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
