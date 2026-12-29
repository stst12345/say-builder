#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""딱말해 — 데이터·템플릿·문장 조립 로직 단위 테스트.

1) 정적 검증: 모든 페이지의 데이터(상황·톤·변형·체크리스트·FAQ·법령) 누락 여부, SEO 태그,
   애드센스 3슬롯, sitemap/robots/ads.txt.
2) 로직 검증: 실제 배포되는 say-builder.js 를 Playwright에서 실행해
   모든 상황×톤×채널×변형 조합(총 756개)의 치환·누락·중복을 검사.

실행: LD_LIBRARY_PATH=/workspace/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_logic.py
"""
from __future__ import annotations

import functools
import http.server
import json
import pathlib
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
PUB = ROOT / "public"
OUT = HERE / "result_logic.json"

PAGES = {
    "home": "/",
    "subscription-refund": "/cancel/subscription-refund/",
    "spam-refusal": "/cancel/spam-refusal/",
    "work-schedule": "/refusal/work-schedule/",
    "personal-polite": "/refusal/personal-polite/",
    "privacy": "/privacy/",
}
BUILDER_PAGES = ["subscription-refund", "spam-refusal", "work-schedule", "personal-polite"]

PASS = 0
FAIL = 0
FAILS: list[str] = []
CHECKS: list[dict] = []


def check(cond, msg):
    global PASS, FAIL
    ok = bool(cond)
    CHECKS.append({"ok": ok, "msg": msg})
    if ok:
        PASS += 1
    else:
        FAIL += 1
        FAILS.append(msg)
        print("  FAIL:", msg)


def file_for(path: str) -> pathlib.Path:
    return PUB / (path.strip("/") + "/index.html" if path != "/" else "index.html")


def get_html(path):
    return file_for(path).read_text(encoding="utf-8")


def get_data(path):
    html = get_html(path)
    m = re.search(r'<script id="say-data" type="application/json">(.*?)</script>', html, re.S)
    assert m, f"no say-data in {path}"
    return json.loads(m.group(1))


def extract_jsonlds(html):
    out = []
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        out.append(json.loads(m.group(1)))
    return out


# ---------------------------------------------------------------------------
# 문장 품질 검사 도우미 (반말·존댓말 혼용 / 끝문장 중복 / 조사 / 채널 불일치)
# ---------------------------------------------------------------------------
POLITE_END = re.compile(r"(니다|습니다|합니다|입니다|됩니다|랍니다|립니다|드립니다|바랍니다|십시오|세요|요|죠)$")
CASUAL_END = re.compile(r"(야|해|어|줘|게|자|네|래|데|대|나|지|든|워|돼|봐|까|함|아)$")
NEUTRAL_GREETS = {"안녕하세요.", "여보세요.", "안녕!"}
# personal-polite의 '정중하게/단호하게'는 가까운 지인에게 보내는 반말 톤
CASUAL_PAGE_TONES = {("personal-polite", "polite"), ("personal-polite", "firm")}


def split_sentences(body):
    out = []
    for line in body.split("\n"):
        line = line.strip()
        if not line:
            continue
        for s in re.split(r"(?<=[.!?])\s+", line):
            s = s.strip()
            if s:
                out.append(s)
    return out


def sentence_register(s):
    """문장 하나의 말투: polite(존댓말) / casual(반말) / other(서명·라벨 등)"""
    if not s or s[-1] not in ".!?":
        return "other"
    t = s[:-1].strip()
    if POLITE_END.search(t):
        return "polite"
    if CASUAL_END.search(t):
        return "casual"
    return "other"


def last_sentence(body):
    """본문의 끝문장 (서명 줄 '- 홍길동' / '홍길동 드림' 처럼 마침표가 없는 줄은 제외)"""
    lines = [l.strip() for l in body.split("\n") if l.strip()]
    for line in reversed(lines):
        if line[-1] in ".!?":
            ss = [x.strip() for x in re.split(r"(?<=[.!?])\s+", line) if x.strip()]
            if ss:
                return ss[-1]
    return lines[-1] if lines else ""


def batchim(ch):
    o = ord(ch)
    if 0xAC00 <= o <= 0xD7A3:
        return (o - 0xAC00) % 28 != 0
    return None


def josa_issues(text):
    """을/를 · 로/으로 조사 앞뒤 받침 불일치를 찾는다 (예: '결제 정보는 제가 맞습니다' 같은 조사 오류)."""
    bad = []
    for tok in re.findall(r"[가-힣]+", text):
        if len(tok) < 2:
            continue
        if tok.endswith("을") or tok.endswith("를"):
            w = tok[:-1]
            b = batchim(w[-1])
            if b is not None and b != (tok[-1] == "을"):
                bad.append(tok)
        elif tok.endswith("으로") or (tok.endswith("로") and len(tok) >= 3):
            w = tok[:-2] if tok.endswith("으로") else tok[:-1]
            last = w[-1]
            b = batchim(last)
            if b is not None:
                is_rieul = (ord(last) - 0xAC00) % 28 == 8
                need_euro = b and not is_rieul
                if need_euro != tok.endswith("으로"):
                    bad.append(tok)
    return bad


CHANNEL_FORBIDDEN = {
    "email": ("문자", "DM", "전화", "통화", "카톡"),
    "sms": ("이메일", "메일", "서면", "전화", "통화"),
    "call": ("이메일", "메일", "서면", "문자", "DM"),
    "dm": ("이메일", "메일", "서면", "전화", "통화", "문자"),
}


# ---------------------------------------------------------------------------
def static_checks():
    print("== 정적 검증 ==")
    for key, path in PAGES.items():
        html = get_html(path)
        check(html.count("<h1") == 1, f"{key}: h1 1개")
        check('<link rel="canonical" href="https://say.1yeol.com' + (path if path != "/" else "/") + '">' in html, f"{key}: canonical")
        check('property="og:image"' in html and "og-image.png" in html, f"{key}: og:image")
        check('name="description"' in html, f"{key}: description")
        check("pagead2.googlesyndication.com/pagead/js/adsbygoogle.js" in html, f"{key}: adsense loader")
        check(html.count("ca-pub-3132562341790872") >= 3, f"{key}: ca-pub 반영")
        lds = extract_jsonlds(html)
        types = {x.get("@type") for x in lds}
        if key in BUILDER_PAGES:
            check({"WebApplication", "FAQPage", "BreadcrumbList"} <= types, f"{key}: JSON-LD 3종 ({sorted(types)})")
        else:
            check("FAQPage" in types and "BreadcrumbList" in types, f"{key}: JSON-LD FAQ+Breadcrumb ({sorted(types)})")
        if key == "privacy":
            check(html.count('class="adsbygoogle"') == 1, f"{key}: 하단 광고 1개")
            check('data-ad-slot="5951398197"' in html, f"{key}: 하단 멀티플렉스 슬롯")
        else:
            check(html.count('class="adsbygoogle"') == 3, f"{key}: adsbygoogle ins 3개")
            for slot in ("2395296563", "3712035639", "5951398197"):
                check(f'data-ad-slot="{slot}"' in html, f"{key}: 슬롯 {slot}")
        # 내부 링크: 4개 페이지 + 개인정보 + hub
        for other in BUILDER_PAGES:
            href = PAGES[other]
            check(f'href="{href}"' in html, f"{key}: 내부링크 {href}")
        check('href="/privacy/"' in html, f"{key}: 개인정보 링크")
        check('https://hub.1yeol.com' in html and "모두의 도구함" in html, f"{key}: hub 링크")
        check('lang="ko"' in html and 'name="viewport"' in html, f"{key}: lang/viewport")

    # 사이트 공통 파일
    check((PUB / "ads.txt").read_text().strip() == "google.com, pub-3132562341790872, DIRECT, f08c47fec0942fa0", "ads.txt 정확")
    robots = (PUB / "robots.txt").read_text()
    check("Sitemap: https://say.1yeol.com/sitemap.xml" in robots and "Allow: /" in robots, "robots.txt")
    sm = (PUB / "sitemap.xml").read_text()
    for path in PAGES.values():
        check(f"<loc>https://say.1yeol.com{path}</loc>" in sm, f"sitemap: {path}")
    check("lastmod>2026-12-29<" in sm, "sitemap lastmod")
    check((PUB / "og-image.png").stat().st_size > 10000, "og-image.png 존재")
    check((PUB / "favicon.svg").exists(), "favicon.svg 존재")
    check("X-Content-Type-Options" in (PUB / "_headers").read_text(), "_headers 보안 헤더")

    # 홈
    hdata = get_data("/")
    check(hdata["kind"] == "home", "home data kind")
    check(len(hdata["categories"]) == 4, "home 카테고리 4개")
    check(len(hdata["quick"]) >= 8, f"home 빠른 문장 {len(hdata['quick'])}개 (≥8)")
    check(len(hdata["index"]) >= 20, f"home 검색 인덱스 {len(hdata['index'])}개 (≥20)")
    home_html = get_html("/")
    for t in ("상황 검색", "자주 찾는 문장 바로 복사", "자주 묻는 질문"):
        check(t in home_html, f"home 섹션: {t}")
    check(home_html.count("<details") >= 5, "home FAQ 5개 이상")
    qtexts = [q["text"] for q in hdata["quick"]]
    check(len(set(qtexts)) == len(qtexts), "home 빠른 문장 중복 없음")
    q_bad = []
    for q in hdata["quick"]:
        regs = {sentence_register(s) for s in split_sentences(q["text"])} - {"other"}
        if len(regs) > 1:
            q_bad.append((q["text"][:30], sorted(regs)))
        if re.search(r"[.,!?]{2,}|\s+[.,!?]|  ", q["text"]) or josa_issues(q["text"]):
            q_bad.append((q["text"][:30], "punct/josa"))
    check(not q_bad, f"home 빠른 문장 반말·존댓말 혼용/문장부호/조사 정상 (bad={q_bad[:1]})")

    # 빌더 페이지 데이터
    for key in BUILDER_PAGES:
        d = get_data(PAGES[key])
        page = d["page"]
        check(d["kind"] == "builder", f"{key}: kind builder")
        check(len(d["tones"]) == 3 and [t["label"] for t in d["tones"]] == ["정중하게", "단호하게", "공식·서면"], f"{key}: 톤 3단계 라벨")
        check(d["channelOrder"] == ["email", "sms", "call", "dm"], f"{key}: 채널 4종")
        sit_ids = [s["id"] for s in page["situations"]]
        check(len(sit_ids) >= 5, f"{key}: 상황 {len(sit_ids)}개 (≥5)")
        check(len(set(sit_ids)) == len(sit_ids), f"{key}: 상황 id 중복 없음")
        for s in page["situations"]:
            for tone in ("polite", "firm", "formal"):
                c = s["core"].get(tone)
                if not c:
                    check(False, f"{key}/{s['id']}: core[{tone}] 누락")
                    continue
                for k in ("main", "short", "addon"):
                    v = (c.get(k) or "").strip()
                    check(len(v) >= 12, f"{key}/{s['id']}/{tone}/{k}: 길이 {len(v)}")
                    check(not re.search(r"[{}]", v), f"{key}/{s['id']}/{tone}/{k}: 중괄호 없음")
                    check("  " not in v, f"{key}/{s['id']}/{tone}/{k}: 이중 공백 없음")
                check(c["main"] != c["short"], f"{key}/{s['id']}/{tone}: main≠short")
                check(c["main"] != c["addon"], f"{key}/{s['id']}/{tone}: addon 별도 문장")
            check(len(s.get("tips", [])) >= 3, f"{key}/{s['id']}: tips ≥3")
            check(len(s.get("checklist", [])) >= 4, f"{key}/{s['id']}: checklist ≥4")
            check(len(s.get("desc", "")) >= 15, f"{key}/{s['id']}: desc")
            check(len(s.get("subject", "")) >= 4, f"{key}/{s['id']}: subject")
        for cid in ("email", "sms", "call", "dm"):
            ch = page["channels"].get(cid)
            check(bool(ch) and len(ch["greet"]) == 2 and all(ch["greet"]), f"{key}: channel {cid} greet 2종")
            check(bool(ch["hint"]) and bool(ch["label"]), f"{key}: channel {cid} hint/label")
        check(len(d.get("page", {}).get("situations", [])) == len(sit_ids), f"{key}: 데이터 일관성")

        # 채널별 인사·마무리 문장에 다른 채널 단어가 섞이지 않는지 (예: DM인데 '메일 드립니다')
        ch_bad = []
        tpl_all = []
        for cid in ("email", "sms", "call", "dm"):
            chd = page["channels"][cid]
            ch_tpls = list(chd["greet"]) + list(chd.get("greetFormal", []))
            ch_tpls += list((d["page"].get("closes") or {}).get(cid, {}).values())
            tpl_all += ch_tpls
            for tpl in ch_tpls:
                for w in CHANNEL_FORBIDDEN[cid]:
                    if w in tpl:
                        ch_bad.append((cid, w, tpl[:40]))
        check(not ch_bad, f"{key}: 채널 불일치 문구 없음 (bad={ch_bad[:1]})")
        # 모든 문장 템플릿
        for s in page["situations"]:
            for tone in ("polite", "firm", "formal"):
                tpl_all += list(s["core"][tone].values())
        # 입력값 자리표시자({svc}) 뒤에 조사를 바로 붙이면 받침에 따라 틀린다 (예: 민수아) → 금지
        place_bad = [t for t in tpl_all if re.search(r"\{svc\}[이가은는을를아야도]", t)]
        check(not place_bad, f"{key}: 입력값 뒤 조사 직접 결합 없음 (bad={place_bad[:1]})")
        tpl_josa = [t for t in tpl_all if josa_issues(t)]
        check(not tpl_josa, f"{key}: 템플릿 조사(을/를·로/으로) 맞음 (bad={tpl_josa[:1]})")
        tpl_punct = [t for t in tpl_all if re.search(r"[.,!?]{2,}|\s+[.,!?]|  ", t)]
        check(not tpl_punct, f"{key}: 템플릿 중복 문장부호·이중 공백 없음 (bad={tpl_punct[:1]})")

        html = get_html(PAGES[key])
        faq_section = html.split('<div class="faq">')[-1].split('<h2 class="sec-title">참고 제도')[0] if '<div class="faq">' in html else ""
        check(faq_section.count("<details class=\"faq-item\">") >= 5, f"{key}: FAQ 5개 이상")
        check(html.count('class="sit-card"') == len(sit_ids), f"{key}: 상황별 주의사항 카드 = 상황 수")
        check("면책" in html or "참고용 템플릿" in html, f"{key}: 면책 문구")
        check(any(w in html for w in ("전자상거래", "정보통신망", "민법", "하도급", "법률")), f"{key}: 법령 안내 포함")
        check('id="checklist"' in html and 'id="variants"' in html and 'id="situationChips"' in html, f"{key}: 빌더 DOM")
        check('autocomplete="off"' in html, f"{key}: 입력 autocomplete off")

    # 개인정보 페이지
    priv = get_html("/privacy/")
    for t in ("개인정보", "서버로 전송되지 않", "쿠키", "면책", "이용 안내", "Google AdSense"):
        check(t in priv, f"privacy: {t}")


# ---------------------------------------------------------------------------
CASES = {
    "filled": {"svc": "넷플릭스", "detail": "2026년 12월 20일 결제 · 주문번호 1234 · 19,900원", "me": "홍길동 / hong@example.com"},
    "minimal": {},
    "detail_only": {"detail": "12월 29일 오후 2시 수신 · 발신번호 1588-0000"},
}
BAD_PATTERNS = ["{svc}", "{me}", "{detail}", "{", "}", "undefined", "null", "  ", " .", "..", "\n\n\n"]
FORBIDDEN_SHORT = {"minimal": ["결제 내역:", "수신 내역:", "관련 내용:", "관련 일정:"]}


def logic_checks(port: int):
    print("== 로직 검증 (say-builder.js, Playwright 실행) ==")
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        for key in BUILDER_PAGES:
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(f"http://127.0.0.1:{port}{PAGES[key]}", wait_until="load")
            page.wait_for_timeout(300)
            data = get_data(PAGES[key])
            sit_n = len(data["page"]["situations"])

            got = page.evaluate("""(cases) => {
              const data = JSON.parse(document.getElementById('say-data').textContent);
              const out = {};
              for (const [name, opts] of Object.entries(cases)) out[name] = SayBuilder.buildAll(data, opts);
              return out;
            }""", CASES)

            for cname, rows in got.items():
                check(len(rows) == sit_n * 3 * 4 * 3, f"{key}/{cname}: 조합 {len(rows)}개 = {sit_n}×3×4×3")
                check(page.evaluate("(n) => n > 0", len(rows)) and not errs, f"{key}/{cname}: JS 오류 없음 {errs[:2]}")
                bad = []
                for r in rows:
                    body = r["body"]
                    if not (15 <= len(body) <= 700):
                        bad.append((r, "len"))
                    for pat in BAD_PATTERNS:
                        if pat in body:
                            bad.append((r, f"pattern {pat!r}"))
                    if body != body.strip() or "  " in body:
                        bad.append((r, "space"))
                    if r["chars"] != len(body.replace("\n", "")):
                        bad.append((r, "chars"))
                    if r["channel"] == "email":
                        if not r["subject"].startswith("[") or r["subjectChars"] != len(r["subject"]):
                            bad.append((r, "subject-email"))
                    elif r["subject"] != "":
                        bad.append((r, "subject-non-email"))
                check(not bad, f"{key}/{cname}: {len(rows)}개 문장 형식 정상 (bad={len(bad)} {bad[:1]})")

                # ① 반말/존댓말 혼용 금지: 페이지·톤별 말투를 끝까지 유지
                reg_bad = []
                for r in rows:
                    expected = "casual" if (key, r["tone"]) in CASUAL_PAGE_TONES else "polite"
                    for sent in split_sentences(r["body"]):
                        if sent in NEUTRAL_GREETS:
                            continue
                        reg = sentence_register(sent)
                        if reg != "other" and reg != expected:
                            reg_bad.append((r["situation"], r["tone"], r["channel"], r["key"], expected, reg, sent[:40]))
                check(not reg_bad, f"{key}/{cname}: 반말·존댓말 혼용 없음 (bad={len(reg_bad)} {reg_bad[:1]})")

                # ③ 중복 문장부호·이중 공백·조사
                punct_bad = [r for r in rows if re.search(r"[.,!?]{2,}|\s+[.,!?]|  ", r["body"])]
                josa_bad = []
                for r in rows:
                    ji = josa_issues(r["body"])
                    if ji:
                        josa_bad.append((r["situation"], r["tone"], r["channel"], r["key"], ji[:2]))
                check(not punct_bad, f"{key}/{cname}: 중복 문장부호·이중 공백 없음 (bad={len(punct_bad)})")
                check(not josa_bad, f"{key}/{cname}: 조사(을/를·로/으로) 맞음 (bad={len(josa_bad)} {josa_bad[:1]})")

                # 채워진 입력 반영
                if cname == "filled":
                    svc_channels = [c for c in ("email", "sms", "call", "dm")
                                    if "{svc}" in data["page"]["channels"][c]["greet"][0]]
                    check(all("넷플릭스" in r["body"] for r in rows if r["channel"] in svc_channels), f"{key}: svc 이름 문장에 반영({svc_channels})")
                    check(all("홍길동" in r["body"] for r in rows if r["channel"] in ("email", "sms", "dm")), f"{key}: me 서명 반영(email/sms/dm)")
                    check(all("홍길동" not in r["body"] for r in rows if r["channel"] == "call"), f"{key}: 통화 스크립트에는 서명 없음")
                    check(all("2026년 12월 20일" in r["body"] for r in rows), f"{key}: detail 반영")
                    check(all(r["subject"].startswith("[넷플릭스] ") for r in rows if r["channel"] == "email"), f"{key}: 이메일 제목에 svc")
                if cname == "minimal":
                    for pat in FORBIDDEN_SHORT["minimal"]:
                        check(all(pat not in r["body"] for r in rows), f"{key}: 입력 없으면 '{pat}' 문장 없음")
                    check(all("[" + data["page"]["emailTag"] + "]" in r["subject"] for r in rows if r["channel"] == "email"), f"{key}: 기본 이메일 제목 태그")
                if cname == "detail_only":
                    check(all("12월 29일 오후 2시 수신" in r["body"] for r in rows), f"{key}: detail만 입력해도 반영")
                    check(all("홍길동" not in r["body"] for r in rows), f"{key}: me 없으면 서명 기본값")

            # 변형·톤·채널이 서로 다른지 (중복 검사)
            for cname, rows in got.items():
                idx = {(r["situation"], r["tone"], r["channel"], r["key"]): r for r in rows}
                sit_ids = [s["id"] for s in data["page"]["situations"]]
                dup_key = 0
                dup_tone = 0
                dup_ch = 0
                for s in sit_ids:
                    for tone in ("polite", "firm", "formal"):
                        for ch in ("email", "sms", "call", "dm"):
                            bodies = [idx[(s, tone, ch, k)]["body"] for k in ("main", "short", "addon")]
                            if len(set(bodies)) != 3:
                                dup_key += 1
                        if len({idx[(s, tone, c, "main")]["body"] for c in ("email", "sms", "call", "dm")}) != 4:
                            dup_ch += 1
                    for ch in ("email", "sms", "call", "dm"):
                        mains = {idx[(s, t, ch, "main")]["body"] for t in ("polite", "firm", "formal")}
                        if len(mains) != 3:
                            dup_tone += 1
                check(dup_key == 0, f"{key}/{cname}: 한 조합 안 3안 서로 다름 (dup={dup_key})")
                check(dup_tone == 0, f"{key}/{cname}: 톤 3종 문장 서로 다름 (dup={dup_tone})")
                check(dup_ch == 0, f"{key}/{cname}: 채널 4종 문장 서로 다름 (dup={dup_ch})")

            # ② 동일 상황·톤·채널의 변형 3안 끝문장이 서로 겹치지 않음 + 길이·호흡 구분
            end_bad = []
            len_bad = []
            idx = {(r["situation"], r["tone"], r["channel"], r["key"]): r for r in got["minimal"]}
            sit_ids = [s["id"] for s in data["page"]["situations"]]
            for cname in got:
                idx = {(r["situation"], r["tone"], r["channel"], r["key"]): r for r in got[cname]}
                for s in sit_ids:
                    for tone in ("polite", "firm", "formal"):
                        for ch in ("email", "sms", "call", "dm"):
                            bodies = {k: idx[(s, tone, ch, k)]["body"] for k in ("main", "short", "addon")}
                            lasts = {k: last_sentence(b) for k, b in bodies.items()}
                            if len(set(lasts.values())) != 3:
                                end_bad.append((cname, s, tone, ch, lasts))
                            lens = {k: len(b) for k, b in bodies.items()}
                            if not (lens["short"] < lens["main"] and lens["short"] < lens["addon"] and lens["main"] != lens["addon"]):
                                len_bad.append((cname, s, tone, ch, lens))
            check(not end_bad, f"{key}: 변형 3안 끝문장 중복 없음 (bad={len(end_bad)} {end_bad[:1]})")
            check(not len_bad, f"{key}: 변형 3안 길이 구분(짧게<기본·확인, 기본≠확인) (bad={len(len_bad)} {len_bad[:1]})")

            # 공식·서면 톤은 격식 표지가 있는지 (페이지 공통 표현 확인)
            rows = got["minimal"]
            formal = [r["body"] for r in rows if r["tone"] == "formal" and r["channel"] == "email" and r["key"] == "main"]
            markers = ("바랍니다", "본인", "아니", "알려드립니다", "안내드립니다", "요청합니다", "요청드립니다", "감사하지만", "거부합니다")
            check(all(any(mk in x for mk in markers) for x in formal), f"{key}: 공식·서면 문장 격식 확인")
            page.close()
        ctx.close()
        b.close()

    # 모든 페이지 합산 조합 수
    total = sum(len(get_data(PAGES[k])["page"]["situations"]) for k in BUILDER_PAGES)
    check(total == 21, f"전체 상황 {total}개")


def main():
    Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(PUB))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    try:
        static_checks()
        logic_checks(port)
    finally:
        httpd.shutdown()

    res = {"pass": PASS, "fail": FAIL, "fails": FAILS, "checks": CHECKS}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n결과: {PASS} PASS / {FAIL} FAIL -> {OUT}")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
