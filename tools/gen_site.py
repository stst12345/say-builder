#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""딱말해(say.1yeol.com) 정적 사이트 생성기.

tools/content.py 데이터로 public/ 아래 HTML·sitemap·robots·ads.txt·_headers·favicon·
og-image 를 만든다. 실행:  python3 tools/gen_site.py
"""
from __future__ import annotations

import html
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PUB = os.path.join(ROOT, "public")
sys.path.insert(0, HERE)

import content as C  # noqa: E402

DOMAIN = C.SITE["domain"]
VER = "20261229b"


def e(s: str) -> str:
    return html.escape(str(s), quote=True)


def jsonld(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def url_of(path: str) -> str:
    return DOMAIN + path


# ---------------------------------------------------------------------------
# 공통 조각
# ---------------------------------------------------------------------------
def head(title, desc, path, og_title=None, jsonlds=None, noindex=False):
    u = url_of(path)
    og_title = og_title or title
    ld = "\n".join(f'  <script type="application/ld+json">{jsonld(x)}</script>' for x in (jsonlds or []))
    robots = "noindex,follow" if noindex else "index,follow"
    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(title)}</title>
  <meta name="description" content="{e(desc)}">
  <link rel="canonical" href="{e(u)}">
  <meta name="robots" content="{robots}">
  <meta name="google-adsense-account" content="{C.SITE['pub']}">
  <meta name="theme-color" content="#1e2a5a">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="딱말해">
  <meta property="og:locale" content="ko_KR">
  <meta property="og:title" content="{e(og_title)}">
  <meta property="og:description" content="{e(desc)}">
  <meta property="og:url" content="{e(u)}">
  <meta property="og:image" content="{e(DOMAIN)}/og-image.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{e(og_title)}">
  <meta name="twitter:description" content="{e(desc)}">
  <meta name="twitter:image" content="{e(DOMAIN)}/og-image.png">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
  <link rel="stylesheet" href="/assets/style.css?v={VER}">
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={C.SITE['pub']}" crossorigin="anonymous"></script>
{ld}
</head>"""


def header(active_id=None):
    links = []
    for p in C.PAGES:
        cur = ' aria-current="page"' if p["id"] == active_id else ""
        links.append(f'<a href="{p["path"]}"{cur}>{e(p["nav"])}</a>')
    return f"""<a class="skip" href="#main">본문으로 건너뛰기</a>
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="/" aria-label="딱말해 홈">
      <span class="brand-mark" aria-hidden="true">💬</span>
      <span class="brand-text"><strong>딱말해</strong><small>해지·거절 문장 조립기</small></span>
    </a>
    <nav class="nav" aria-label="주요 메뉴">{''.join(links)}</nav>
  </div>
</header>"""


def breadcrumb(items):
    """items: [(label, path|None)] — 마지막 항목은 현재 페이지."""
    parts = []
    for i, (label, path) in enumerate(items):
        if path:
            parts.append(f'<li><a href="{path}">{e(label)}</a></li>')
        else:
            parts.append(f'<li aria-current="page">{e(label)}</li>')
    return '<nav class="crumbs" aria-label="현재 위치"><ol>' + "".join(parts) + "</ol></nav>"


def breadcrumb_ld(items):
    lst = []
    for i, (label, path) in enumerate(items, 1):
        it = {"@type": "ListItem", "position": i, "name": label}
        if path:
            it["item"] = url_of(path)
        lst.append(it)
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": lst}


def ad_block(kind):
    pub = C.SITE["pub"]
    slots = C.SITE["slots"]
    if kind == "top":
        return f"""<div class="wrap ad-wrap ad-top" aria-label="광고">
  <ins class="adsbygoogle" style="display:block" data-ad-client="{pub}" data-ad-slot="{slots['top']}" data-ad-format="auto" data-full-width-responsive="true"></ins>
  <script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
</div>"""
    if kind == "mid":
        return f"""<div class="wrap ad-wrap ad-mid" aria-label="광고">
  <ins class="adsbygoogle" style="display:block; text-align:center;" data-ad-layout="in-article" data-ad-format="fluid" data-ad-client="{pub}" data-ad-slot="{slots['mid']}"></ins>
  <script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
</div>"""
    if kind == "bottom":
        return f"""<div class="wrap ad-wrap ad-bottom" aria-label="광고">
  <ins class="adsbygoogle" style="display:block" data-ad-format="autorelaxed" data-ad-client="{pub}" data-ad-slot="{slots['bottom']}"></ins>
  <script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
</div>"""
    raise ValueError(kind)


def footer():
    links = "".join(f'<a href="{p["path"]}">{e(p["nav"])}</a>' for p in C.PAGES)
    return f"""<footer class="site-footer">
  <div class="wrap footer-inner">
    <div class="footer-brand">
      <strong>딱말해</strong>
      <p>해지·거절 문장 조립기. 입력값은 서버로 전송되지 않습니다.</p>
    </div>
    <nav class="footer-nav" aria-label="바닥글 메뉴">{links}<a href="/privacy/">개인정보·이용 안내</a></nav>
    <p class="footer-note">모든 문장은 일반적인 참고용 템플릿이며 법률 조언이 아닙니다. 실제 분쟁 처리·법적 판단은 관계기관·전문가 확인이 필요합니다.</p>
    <p class="footer-copy">© 2026 say.1yeol.com · <a href="{C.SITE['hub']}" target="_blank" rel="noopener">모두의 도구함 — 다른 무료 도구 보기 ↗</a></p>
  </div>
</footer>
<a id="toast" class="toast" role="status" aria-live="polite" hidden>복사됨!</a>
<script src="/assets/say-builder.js?v={VER}"></script>
<script src="/assets/app.js?v={VER}"></script>
</body>
</html>"""


def related_cards(exclude_id):
    out = []
    for p in C.PAGES:
        if p["id"] == exclude_id:
            continue
        out.append(
            f'<a class="rel-card" href="{p["path"]}"><span class="rel-icon" aria-hidden="true">{p["icon"]}</span>'
            f'<span><strong>{e(p["nav"])}</strong><small>{e(p["lede"])}</small></span></a>'
        )
    out.append(
        f'<a class="rel-card rel-hub" href="{C.SITE["hub"]}" target="_blank" rel="noopener">'
        f'<span class="rel-icon" aria-hidden="true">🧰</span><span><strong>모두의 도구함 (hub.1yeol.com)</strong>'
        f'<small>계산기·변환기·커뮤니티 등 무료 도구를 한곳에서</small></span></a>'
    )
    return '<section class="wrap related"><h2 class="sec-title">다른 문장도 필요하세요?</h2><div class="rel-grid">' + "".join(out) + "</div></section>"


# ---------------------------------------------------------------------------
# 빌더 페이지
# ---------------------------------------------------------------------------
def builder_data(page):
    return {
        "kind": "builder",
        "site": {"name": C.SITE["name"], "domain": C.SITE["domain"]},
        "tones": C.TONES,
        "channelOrder": C.CHANNEL_ORDER,
        "channelCommon": C.CHANNEL_COMMON,
        "signDefault": C.SIGN_DEFAULT,
        "signCasual": C.SIGN_CASUAL,
        "page": {
            "id": page["id"],
            "emailTag": page["emailTag"],
            "detailLabel": page["detailLabel"],
            "channels": page["channels"],
            "situations": page["situations"],
            "closes": C.CLOSES.get(page["id"], {}),
            "casualTones": C.CASUAL_TONES.get(page["id"], []),
        },
    }


def builder_html(page):
    sit_blocks = []
    for s in page["situations"]:
        tips = "".join(f"<li>{e(t)}</li>" for t in s["tips"])
        sit_blocks.append(
            f'<article class="sit-card" id="tip-{s["id"]}">'
            f'<h3><span class="sit-chip">{e(s["chip"])}</span> {e(s["label"])}</h3>'
            f'<p>{e(s["desc"])}</p>'
            f'<ul class="tip-list">{tips}</ul></article>'
        )
    faq = "".join(
        f'<details class="faq-item"><summary>{e(q["q"])}</summary><div class="faq-a"><p>{e(q["a"])}</p></div></details>'
        for q in page["faq"]
    )
    legal = "".join(
        f'<div class="legal-block"><h3>{e(l["h"])}</h3><p>{e(l["p"])}</p></div>' for l in page["legal"]
    )
    data_json = json.loads(json.dumps(builder_data(page), ensure_ascii=False, separators=(",", ":")))
    data_json = json.dumps(data_json, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    return f"""<main id="main">
  <section class="hero">
    <div class="wrap">
      {breadcrumb([("홈", "/"), (page["nav"], None)])}
      <p class="eyebrow">{e(page["eyebrow"])}</p>
      <h1>{e(page["h1"])}</h1>
      <p class="lede">{e(page["lede"])}</p>
      <p class="intro">{e(page["intro"])}</p>
    </div>
  </section>

  {ad_block("top")}

  <section class="wrap builder" id="builder" aria-label="문장 조립기">
    <div class="builder-grid">
      <div class="panel controls">
        <div class="step">
          <div class="step-head"><span class="num">1</span><h2>어떤 상황인가요?</h2></div>
          <div class="chips" id="situationChips" role="radiogroup" aria-label="상황 선택"></div>
          <p class="sit-desc" id="sitDesc"></p>
        </div>
        <div class="step">
          <div class="step-head"><span class="num">2</span><h2>어떤 톤으로?</h2></div>
          <div class="chips" id="toneChips" role="radiogroup" aria-label="톤 선택"></div>
          <p class="hint" id="toneDesc"></p>
        </div>
        <div class="step">
          <div class="step-head"><span class="num">3</span><h2>어떻게 전달하나요?</h2></div>
          <div class="chips" id="channelChips" role="radiogroup" aria-label="전달 방법 선택"></div>
          <p class="hint" id="channelHint"></p>
        </div>
        <div class="step">
          <div class="step-head"><span class="num">4</span><h2>넣을 정보 <small>(선택 · 입력값은 서버로 가지 않아요)</small></h2></div>
          <label class="field"><span>{e(page["svcLabel"])}</span>
            <input id="inSvc" type="text" autocomplete="off" maxlength="60" placeholder="{e(page["svcPh"])}"></label>
          <label class="field"><span>{e(page["detailLabel"])}</span>
            <input id="inDetail" type="text" autocomplete="off" maxlength="120" placeholder="{e(page["detailPh"])}"></label>
          <label class="field"><span>{e(page["meLabel"])}</span>
            <input id="inMe" type="text" autocomplete="off" maxlength="80" placeholder="{e(page["mePh"])}"></label>
        </div>
      </div>

      <div class="panel results" aria-live="polite">
        <div class="results-head">
          <h2>바로 복사할 문장 <span id="resultCount">3안</span></h2>
          <button type="button" class="btn ghost" id="resetBtn">처음으로</button>
        </div>
        <div id="variants" class="variants"></div>

        <div class="checklist">
          <h3>보내기 전 체크리스트</h3>
          <ul id="checklist" class="checklist-list"></ul>
        </div>
        <p class="privacy-note">🔒 입력한 내용은 이 브라우저 안에서만 쓰이고 어디에도 전송·저장되지 않습니다.</p>
      </div>
    </div>
    <noscript><p class="noscript">문장 자동 조립을 쓰려면 JavaScript를 켜 주세요. 아래 상황별 안내와 자주 묻는 질문은 그대로 보실 수 있습니다.</p></noscript>
  </section>

  <section class="wrap content-block" id="tips">
    <h2 class="sec-title">상황별 주의사항</h2>
    <div class="sit-grid">{''.join(sit_blocks)}</div>
  </section>

  {ad_block("mid")}

  <section class="wrap content-block" id="faq">
    <h2 class="sec-title">자주 묻는 질문</h2>
    <div class="faq">{faq}</div>

    <h2 class="sec-title">참고 제도·법령 안내</h2>
    <div class="legal">{legal}</div>
    <p class="disclaimer">{e(page["disclaimer"])}</p>
  </section>

  {ad_block("bottom")}

  {related_cards(page["id"])}
</main>

<script id="say-data" type="application/json">{data_json}</script>"""


def page_ld(page):
    webapp = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": f"딱말해 — {page['h1']}",
        "url": url_of(page["path"]),
        "applicationCategory": "UtilitiesApplication",
        "operatingSystem": "Any",
        "inLanguage": "ko",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
        "description": page["description"],
        "publisher": {"@type": "Organization", "name": "딱말해", "url": DOMAIN},
    }
    faq = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}}
            for q in page["faq"]
        ],
    }
    crumbs = breadcrumb_ld([("홈", "/"), (page["nav"], page["path"])])
    return [webapp, faq, crumbs]


def render_builder_page(page):
    out = [
        head(page["title"], page["description"], page["path"], jsonlds=page_ld(page)),
        f'<body data-page="{page["id"]}">',
        header(page["id"]),
        builder_html(page),
        footer(),
    ]
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 홈
# ---------------------------------------------------------------------------
def home_data():
    by_id = {p["id"]: p for p in C.PAGES}
    cats = []
    for c in C.HOME["categories"]:
        p = by_id[c["page"]]
        cats.append({"id": c["page"], "icon": c["icon"], "title": c["title"], "desc": c["desc"],
                     "path": p["path"], "keywords": c["keywords"]})
    quick = []
    for q in C.HOME["quick"]:
        p = by_id[q["page"]]
        quick.append({"tag": q["tag"], "text": q["text"], "page": q["page"], "path": p["path"], "s": q["s"],
                      "nav": p["nav"]})
    index = []
    for p in C.PAGES:
        for s in p["situations"]:
            index.append({"page": p["id"], "path": p["path"], "nav": p["nav"], "icon": p["icon"],
                          "s": s["id"], "label": s["label"], "chip": s["chip"],
                          "keywords": " ".join(s["keywords"]), "desc": s["desc"]})
    return {"kind": "home", "site": {"name": C.SITE["name"], "domain": DOMAIN},
            "categories": cats, "quick": quick, "index": index}


def render_home():
    ld_webapp = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "딱말해 — 해지·거절 문장 조립기",
        "url": DOMAIN + "/",
        "applicationCategory": "UtilitiesApplication",
        "operatingSystem": "Any",
        "inLanguage": "ko",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
        "description": C.HOME["description"],
        "publisher": {"@type": "Organization", "name": "딱말해", "url": DOMAIN},
    }
    ld_faq = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}}
            for q in C.HOME["faq"]
        ],
    }
    ld_crumb = breadcrumb_ld([("홈", "/")])

    cats = "".join(
        f'<a class="cat-card" href="{c["path"]}" data-cat="{c["id"]}">'
        f'<span class="cat-icon" aria-hidden="true">{c["icon"]}</span>'
        f'<span class="cat-body"><strong>{e(c["title"])}</strong><small>{e(c["desc"])}</small></span>'
        f'<span class="cat-go" aria-hidden="true">→</span></a>'
        for c in home_data()["categories"]
    )
    by_id = {p["id"]: p for p in C.PAGES}
    quick = "".join(
        f'<li class="quick-item" data-text="{e(q["text"])}">'
        f'<p class="quick-text">{e(q["text"])}</p>'
        f'<div class="quick-meta"><a class="quick-tag" href="{by_id[q["page"]]["path"]}?s={q["s"]}">{e(q["tag"])} · {e(by_id[q["page"]]["nav"])}</a>'
        f'<button type="button" class="btn copy-btn" data-copy-text="{e(q["text"])}">복사</button></div></li>'
        for q in C.HOME["quick"]
    )
    steps = "".join(
        f'<li class="step-card"><span class="num">{s["n"]}</span><strong>{e(s["t"])}</strong><p>{e(s["d"])}</p></li>'
        for s in C.HOME["steps"]
    )
    faq = "".join(
        f'<details class="faq-item"><summary>{e(q["q"])}</summary><div class="faq-a"><p>{e(q["a"])}</p></div></details>'
        for q in C.HOME["faq"]
    )
    data = json.dumps(home_data(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    body = f"""<main id="main">
  <section class="hero hero-home">
    <div class="wrap">
      <p class="eyebrow">무료 · 회원가입 없음 · 서버 전송 0건</p>
      <h1>{e(C.HOME["h1"])}</h1>
      <p class="lede">{e(C.HOME["lede"])}</p>
      <div class="searchbox">
        <label for="homeSearch" class="sr-only">상황 검색</label>
        <input id="homeSearch" type="search" autocomplete="off" placeholder="상황 검색: 예) 무료체험, 환불, 영업 전화, 단가, 부탁…">
        <span class="search-ico" aria-hidden="true">🔍</span>
      </div>
      <ul id="searchResults" class="search-results" hidden></ul>
      <p id="searchEmpty" class="search-empty" hidden>찾는 상황이 없나요? 아래 네 가지 분류에서 골라 보세요.</p>
    </div>
  </section>

  <section class="wrap cats" aria-label="상황별 분류">
    <h2 class="sec-title">어떤 문장이 필요하세요?</h2>
    <div class="cat-grid" id="catGrid">{cats}</div>
  </section>

  {ad_block("top")}

  <section class="wrap steps-block">
    <h2 class="sec-title">딱말해 3초 사용법</h2>
    <ol class="steps">{steps}</ol>
  </section>

  <section class="wrap quick-block" id="quick">
    <h2 class="sec-title">자주 찾는 문장 바로 복사</h2>
    <ul class="quick-list" id="quickList">{quick}</ul>
  </section>

  {ad_block("mid")}

  <section class="wrap content-block" id="faq">
    <h2 class="sec-title">자주 묻는 질문</h2>
    <div class="faq">{faq}</div>
    <div class="trust-block">
      <h2 class="sec-title">딱말해는 이렇게 동작합니다</h2>
      <ul class="trust-list">
        <li><strong>입력값 서버 전송 0건</strong> — 서비스명·날짜·이름 같은 입력은 브라우저 메모리 안에서만 문장에 들어가고 어디에도 보내지 않습니다.</li>
        <li><strong>회원가입·로그인 없음</strong> — 설치도, 계정도 필요 없습니다.</li>
        <li><strong>참고용 템플릿</strong> — 문장과 법령 안내는 일반적인 참고용이며 법률 조언이 아닙니다. 최종 판단은 관계기관·전문가 확인이 필요합니다.</li>
      </ul>
    </div>
  </section>

  {ad_block("bottom")}

  <section class="wrap related"><h2 class="sec-title">모두의 도구함</h2>
    <div class="rel-grid"><a class="rel-card rel-hub" href="{C.SITE['hub']}" target="_blank" rel="noopener"><span class="rel-icon" aria-hidden="true">🧰</span><span><strong>모두의 도구함 (hub.1yeol.com)</strong><small>계산기·변환기·커뮤니티 등 무료 도구를 한곳에서</small></span></a></div>
  </section>
</main>

<script id="say-data" type="application/json">{data}</script>"""

    out = [
        head(C.HOME["title"], C.HOME["description"], "/", jsonlds=[ld_webapp, ld_faq, ld_crumb]),
        '<body data-page="home">',
        header(),
        body,
        footer(),
    ]
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 개인정보·이용 안내
# ---------------------------------------------------------------------------
def render_privacy():
    p = C.PRIVACY
    faq = [
        {"q": "딱말해는 어떤 정보를 수집하나요?",
         "a": "회원가입이 없고, 문장 조립기에 입력한 서비스명·날짜·이름은 서버로 전송하거나 저장하지 않습니다. 모든 조립은 브라우저 안에서 이뤄집니다."},
        {"q": "입력값이 저장되나요?",
         "a": "아니요. 입력값은 페이지 메모리에만 있다가 새로고침하거나 페이지를 닫으면 사라집니다. localStorage·쿠키에도 저장하지 않습니다."},
        {"q": "광고는 어떻게 게재되나요?",
         "a": "Google AdSense를 통해 광고를 게재합니다. Google 및 제3자 광고 사업자는 쿠키를 사용해 이전 방문 기록을 바탕으로 광고를 표시할 수 있으며, Google 광고 설정에서 맞춤 광고를 해제할 수 있습니다."},
        {"q": "문장을 그대로 써도 법적 책임이 있나요?",
         "a": "아니요. 모든 문장은 일반적인 참고용 템플릿이며 법률 조언이 아닙니다. 실제 분쟁 처리나 법적 판단은 관련 법령·약관과 전문가·관계기관 확인이 필요합니다."},
    ]
    ld_faq = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in faq],
    }
    ld_crumb = breadcrumb_ld([("홈", "/"), (p["nav"], p["path"])])
    ld_app = {
        "@context": "https://schema.org", "@type": "WebPage", "name": p["title"], "url": url_of(p["path"]),
        "inLanguage": "ko", "isPartOf": {"@type": "WebSite", "name": "딱말해", "url": DOMAIN + "/"},
    }
    faq_html = "".join(
        f'<details class="faq-item"><summary>{e(q["q"])}</summary><div class="faq-a"><p>{e(q["a"])}</p></div></details>'
        for q in faq
    )
    body = f"""<main id="main">
  <section class="hero hero-sub">
    <div class="wrap">
      {breadcrumb([("홈", "/"), (p["nav"], None)])}
      <p class="eyebrow">이용 안내</p>
      <h1>{e(p["h1"])}</h1>
      <p class="lede">{e(p["lede"])}</p>
    </div>
  </section>
  <section class="wrap prose">
    <p class="updated">최종 수정: {C.SITE['updated_label']}</p>

    <h2>1. 사이트가 직접 저장하는 정보</h2>
    <p>딱말해(say.1yeol.com, 이하 '사이트')는 회원가입이 없습니다. 문장 조립기에 입력한 서비스명·날짜·금액·이름·연락처 등은 <strong>서버로 전송되지 않으며</strong>, 어디에도 저장되지 않습니다. 모든 문장 조립은 이용 중인 브라우저 안에서만 이뤄지고, 새로고침하거나 페이지를 닫으면 입력값은 사라집니다. 사이트는 쿠키나 localStorage에 입력값을 저장하지 않습니다.</p>

    <h2>2. 접속 기록</h2>
    <p>사이트는 Cloudflare Pages를 통해 제공됩니다. 서비스 운영 과정에서 접속 기록(IP 주소, 브라우저 정보, 접속 시각 등)이 호스팅 사업자를 통해 서버 로그 형태로 수집될 수 있으며, 이는 서비스 보안·장애 대응 목적으로만 사용됩니다.</p>

    <h2>3. 광고 및 쿠키</h2>
    <p>사이트는 Google AdSense를 통해 광고를 게재합니다. Google 및 제3자 광고 사업자는 쿠키를 사용해 방문자의 이전 방문 기록을 바탕으로 광고를 표시할 수 있습니다. Google의 광고 쿠키 사용에 대해서는 Google 광고 정책 페이지에서 확인할 수 있고, <a href="https://www.google.com/settings/ads" target="_blank" rel="noopener">Google 광고 설정</a>에서 맞춤 광고를 해제할 수 있습니다.</p>

    <h2>4. 외부 서비스</h2>
    <p>글꼴은 Pretendard CDN(jsDelivr)을 통해 불러오며, 이 과정에서 해당 서비스에 접속 정보(IP 주소, 브라우저 정보)가 전달될 수 있습니다.</p>

    <h2>5. 문의</h2>
    <p>개인정보 처리 및 사이트 이용에 관한 문의는 <a href="mailto:{C.SITE['contact']}">{C.SITE['contact']}</a>으로 보내 주세요.</p>

    <h2>6. 법적 면책 고지</h2>
    <p>사이트가 제공하는 모든 문장 템플릿, 상황별 안내, 제도·법령 정보는 일반적인 참고용이며 법률 조언이 아닙니다. 사이트는 법령·약관·개별 계약의 해석이나 분쟁 결과에 대해 책임을 지지 않습니다. 실제 청약철회·환불·수신거부·계약 변경 등은 관련 법령과 약관, 사실관계에 따라 달라질 수 있으므로 전문가 또는 관계기관(한국소비자원 소비자상담 1372, 한국인터넷진흥원 118 등)의 확인을 받으시기 바랍니다.</p>

    <h2>7. 이용 안내</h2>
    <ul>
      <li>문장은 상황에 맞게 서비스명·날짜·금액을 넣어 다듬어 사용하세요.</li>
      <li>녹음·통화 내용 등 상대의 동의가 필요한 행위는 관계 법령을 확인하세요.</li>
      <li>사이트의 내용을 무단으로 복제·재배포하지 말아 주세요. 개인적인 이용과 링크 공유는 자유롭습니다.</li>
    </ul>

    <h2>8. 자주 묻는 질문</h2>
    <div class="faq">{faq_html}</div>

    <p class="disclaimer">본 페이지의 안내는 {C.SITE['updated_label']} 기준이며, 변경 시 이 페이지에 공지합니다.</p>
    <p><a class="btn" href="/">← 딱말해 홈으로</a></p>
  </section>

  {ad_block("bottom")}
</main>"""
    out = [
        head(p["title"], p["description"], p["path"], jsonlds=[ld_app, ld_faq, ld_crumb]),
        '<body data-page="privacy">',
        header("privacy"),
        body,
        footer(),
    ]
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 보조 파일
# ---------------------------------------------------------------------------
def render_sitemap():
    rows = [
        ('/', '1.0', 'weekly'),
        ('/cancel/subscription-refund/', '0.9', 'weekly'),
        ('/cancel/spam-refusal/', '0.9', 'weekly'),
        ('/refusal/work-schedule/', '0.8', 'weekly'),
        ('/refusal/personal-polite/', '0.8', 'weekly'),
        ('/privacy/', '0.3', 'monthly'),
    ]
    items = "".join(
        f'  <url><loc>{DOMAIN}{u}</loc><lastmod>{C.SITE["updated"]}</lastmod><changefreq>{cf}</changefreq><priority>{pr}</priority></url>\n'
        for u, pr, cf in rows
    )
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{items}</urlset>\n'


def render_robots():
    return f"User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}/sitemap.xml\n"


def render_ads_txt():
    return "google.com, pub-3132562341790872, DIRECT, f08c47fec0942fa0\n"


def render_headers():
    return """/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: microphone=(), camera=(), geolocation=()

/assets/style.css
  Cache-Control: public, max-age=3600

/assets/app.js
  Cache-Control: public, max-age=3600

/assets/say-builder.js
  Cache-Control: public, max-age=3600

/og-image.png
  Cache-Control: public, max-age=86400
"""


FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <rect width="64" height="64" rx="14" fill="#1e2a5a"/>
  <path d="M14 18h36a4 4 0 0 1 4 4v18a4 4 0 0 1-4 4H32l-10 8v-8h-8a4 4 0 0 1-4-4V22a4 4 0 0 1 4-4z" fill="#ffffff"/>
  <path d="M21 30.5l6 6 13-13" fill="none" stroke="#2f49c9" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def write(rel, text):
    path = os.path.join(PUB, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    os.makedirs(PUB, exist_ok=True)
    write("index.html", render_home())
    for p in C.PAGES:
        write(p["path"].strip("/") + "/index.html", render_builder_page(p))
    write("privacy/index.html", render_privacy())
    write("sitemap.xml", render_sitemap())
    write("robots.txt", render_robots())
    write("ads.txt", render_ads_txt())
    write("_headers", render_headers())
    write("favicon.svg", FAVICON)
    print("generated:", sorted(os.listdir(PUB)))


if __name__ == "__main__":
    main()
