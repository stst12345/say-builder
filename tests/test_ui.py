#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""딱말해 — Playwright 로컬 UI 테스트 (렌더링·복사·필터·체크리스트·반응형).

실행: LD_LIBRARY_PATH=/workspace/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_ui.py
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
OUT = HERE / "result_ui.json"

PATHS = {
    "home": "/",
    "subscription-refund": "/cancel/subscription-refund/",
    "spam-refusal": "/cancel/spam-refusal/",
    "work-schedule": "/refusal/work-schedule/",
    "personal-polite": "/refusal/personal-polite/",
    "privacy": "/privacy/",
}
BUILDERS = ["subscription-refund", "spam-refusal", "work-schedule", "personal-polite"]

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


def overflow(page):
    return page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


def run(port: int):
    base = f"http://127.0.0.1:{port}"
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        ctx.grant_permissions(["clipboard-read", "clipboard-write"])

        # ------------------------------------------------------------------
        print("== 1) 전 페이지 렌더링·반응형·콘솔 ==")
        for key, path in PATHS.items():
            for label, w, h in (("desktop", 1440, 900), ("mobile", 390, 844)):
                page = ctx.new_page()
                page.set_viewport_size({"width": w, "height": h})
                errs = []
                page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
                page.on("console", lambda m: errs.append("console: " + m.text)
                        if m.type == "error" and "googlesyndication" not in m.text and "adsbygoogle" not in m.text.lower() else None)
                page.goto(base + path, wait_until="load")
                page.wait_for_timeout(500)
                check(page.locator("h1").count() == 1, f"{key}/{label}: h1 1개")
                check(overflow(page) <= 0, f"{key}/{label}: 가로 넘침 없음 ({overflow(page)})")
                check(not errs, f"{key}/{label}: JS 오류 없음 {errs[:2]}")
                check(page.locator(".site-header .nav a").count() == 4, f"{key}/{label}: 상단 메뉴 4개")
                check(page.locator("footer a[href='https://hub.1yeol.com']").count() == 1, f"{key}/{label}: hub 링크 1개")
                check(page.locator("a[href='/privacy/']").count() >= 1, f"{key}/{label}: 개인정보 링크")
                n_ads = page.locator(".ad-wrap ins.adsbygoogle").count()
                check(n_ads == (1 if key == "privacy" else 3), f"{key}/{label}: 광고 슬롯 {n_ads}개")
                if key in BUILDERS:
                    check(page.locator(".variant").count() == 3, f"{key}/{label}: 기본 3안 렌더")
                    n_sit = page.locator("#situationChips .chip").count()
                    check(n_sit >= 5, f"{key}/{label}: 상황 칩 {n_sit}개")
                    check(page.locator("#toneChips .chip").count() == 3, f"{key}/{label}: 톤 칩 3개")
                    check(page.locator("#channelChips .chip").count() == 4, f"{key}/{label}: 채널 칩 4개")
                    check(page.locator("#checklist .check-item").count() >= 4, f"{key}/{label}: 체크리스트 항목")
                page.close()

        # ------------------------------------------------------------------
        print("== 2) 빌더 상호작용 (구독·환불) ==")
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(base + PATHS["subscription-refund"], wait_until="load")
        page.wait_for_timeout(400)

        check(page.locator("#situationChips .chip.is-on").inner_text() == "무료체험 끝나기 전", "기본 상황 = 무료체험")
        check(page.locator("#resultCount").inner_text() == "3안", "결과 수 라벨 3안")
        names = page.locator(".variant .v-name").all_inner_texts()
        check(names == ["기본", "짧게", "한 번 더 확인"], f"3안 이름 {names}")

        # 톤 변경
        page.locator("#toneChips .chip", has_text="단호하게").click()
        body1 = page.locator(".variant").nth(0).locator(".v-body").inner_text()
        check("무료체험이 끝나기 전에 해지 처리해 주세요" in body1, "단호하게 톤 반영")
        check(page.locator("#toneChips .chip.is-on").inner_text() == "단호하게", "톤 칩 활성")

        # 상황 변경 + 공식·서면
        page.locator("#situationChips .chip", has_text="결제 후 7일 이내 환불").click()
        page.locator("#toneChips .chip", has_text="공식·서면").click()
        body_formal = page.locator(".variant").nth(0).locator(".v-body").inner_text()
        check("청약철회" in body_formal and "제17조" in body_formal, "공식·서면 + 7일 환불 문장")
        check("7일" in page.locator("#sitDesc").inner_text(), "상황 설명 갱신")
        check(page.locator("#toneDesc").inner_text().strip() != "", "톤 설명 표시")

        # 채널 변경
        subj_count_email = page.locator(".v-subject").count()
        check(subj_count_email == 3, f"이메일: 제목 3개 ({subj_count_email})")
        check("제목" in page.locator(".variant").nth(0).locator(".v-chars").inner_text(), "이메일: 글자 수 표시에 제목 포함")
        page.locator("#channelChips .chip", has_text="문자·카톡").click()
        check(page.locator(".v-subject").count() == 0, "문자·카톡: 제목 없음")
        check("붙여넣" in page.locator("#channelHint").inner_text(), "문자 채널 힌트")
        page.locator("#channelChips .chip", has_text="고객센터").click()
        check("전화 상담" in page.locator("#channelHint").inner_text(), "고객센터 채널 힌트")
        page.locator("#channelChips .chip", has_text="DM").click()
        check("DM" in page.locator("#channelHint").inner_text(), "DM 채널 힌트")
        page.locator("#channelChips .chip", has_text="이메일").click()

        # 입력 → 실시간 반영
        page.locator("#toneChips .chip", has_text="정중하게").click()
        page.locator("#inSvc").fill("넷플릭스")
        page.locator("#inDetail").fill("2026년 12월 20일 결제 · 주문번호 1234 · 19,900원")
        page.locator("#inMe").fill("홍길동 / hong@example.com")
        body_filled = page.locator(".variant").nth(0).locator(".v-body").inner_text()
        check("넷플릭스" in body_filled, "서비스 이름 실시간 반영")
        check("2026년 12월 20일 결제" in body_filled and "19,900원" in body_filled, "결제 내역 실시간 반영")
        check("홍길동" in body_filled, "내 이름 서명 반영")
        subj0 = page.locator(".variant").nth(0).locator(".subj-text").inner_text()
        check(subj0.startswith("[넷플릭스]") and "청약철회" in subj0, f"이메일 제목 반영: {subj0}")

        # 글자 수
        chars_meta = page.locator(".variant").nth(0).locator(".v-chars").inner_text()
        m = re.search(r"본문 (\d+)자", chars_meta)
        body_wo_nl = page.locator(".variant").nth(0).locator(".v-body").inner_text().replace("\n", "")
        check(bool(m) and int(m.group(1)) == len(body_wo_nl), f"글자 수 일치 ({chars_meta} vs {len(body_wo_nl)})")

        # 복사
        page.locator(".variant").nth(0).locator("[data-copy-body]").click()
        page.wait_for_timeout(250)
        clip = page.evaluate("navigator.clipboard.readText()")
        check(clip == page.locator(".variant").nth(0).locator(".v-body").inner_text(), "본문 복사 = 클립보드")
        check(page.locator("#toast").is_visible() and "복사됨" in page.locator("#toast").inner_text(), "복사 토스트 표시")
        check("복사됨" in page.locator(".variant").nth(0).locator("[data-copy-body]").inner_text(), "복사 버튼 피드백")

        page.locator(".variant").nth(0).locator("[data-copy-subject]").click()
        page.wait_for_timeout(250)
        clip2 = page.evaluate("navigator.clipboard.readText()")
        check(clip2 == subj0, "제목 별도 복사 = 클립보드")
        check("제목" in page.locator("#toast").inner_text(), "제목 복사 토스트")

        # 체크리스트
        n_chk = page.locator("#checklist .check-item").count()
        check(n_chk == 5, f"7일 환불 체크리스트 5개 ({n_chk})")
        first = page.locator("#checklist .check-item").nth(0)
        first.locator("input").check()
        check("is-done" in (first.get_attribute("class") or ""), "체크 시 완료 표시")
        first.locator("input").uncheck()
        check("is-done" not in (first.get_attribute("class") or ""), "해제 시 완료 표시 해제")

        # 처음으로
        page.locator("#resetBtn").click()
        page.wait_for_timeout(200)
        check(page.locator("#inSvc").input_value() == "" and page.locator("#inDetail").input_value() == "", "초기화: 입력값 비움")
        check(page.locator("#situationChips .chip.is-on").inner_text() == "무료체험 끝나기 전", "초기화: 첫 상황")
        check(page.locator("#toneChips .chip.is-on").inner_text() == "정중하게", "초기화: 정중하게")
        check(not errs, f"빌더 상호작용 JS 오류 없음 {errs[:2]}")
        page.close()

        # 딥링크 ?s=
        page = ctx.new_page()
        page.goto(base + PATHS["subscription-refund"] + "?s=double", wait_until="load")
        page.wait_for_timeout(300)
        check(page.locator("#situationChips .chip.is-on").inner_text() == "이중결제·오결제", "?s= 딥링크로 상황 선택")
        check("이중결제" in page.locator(".variant").nth(0).locator(".v-body").inner_text(), "딥링크 상황 문장")
        page.close()

        # ------------------------------------------------------------------
        print("== 3) 나머지 빌더 페이지 ==")
        for key, first_chip, must in (
            ("spam-refusal", "광고 문자", "광고성 문자"),
            ("work-schedule", "미팅·방문 요청", "미팅"),
            ("personal-polite", "모임·약속 초대", "초대해 줘서"),
        ):
            page = ctx.new_page()
            page.goto(base + PATHS[key], wait_until="load")
            page.wait_for_timeout(300)
            check(page.locator("#situationChips .chip.is-on").inner_text() == first_chip, f"{key}: 첫 상황 '{first_chip}'")
            check(must in page.locator(".variant").nth(0).locator(".v-body").inner_text(), f"{key}: 첫 문장에 '{must}'")
            # 두 번째 situation으로 바꾸면 문장이 바뀐다
            before = page.locator(".variant").nth(0).locator(".v-body").inner_text()
            page.locator("#situationChips .chip").nth(1).click()
            after = page.locator(".variant").nth(0).locator(".v-body").inner_text()
            check(before != after, f"{key}: 상황 전환 시 문장 변경")
            # 톤 3개 전환
            seen = {after}
            for t in ("단호하게", "공식·서면"):
                page.locator("#toneChips .chip", has_text=t).click()
                seen.add(page.locator(".variant").nth(0).locator(".v-body").inner_text())
            check(len(seen) == 3, f"{key}: 톤 3종 서로 다른 문장")
            page.close()

        # ------------------------------------------------------------------
        print("== 4) 홈: 검색·빠른 복사·FAQ ==")
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(base + "/", wait_until="load")
        page.wait_for_timeout(400)
        check(page.locator(".cat-card").count() == 4, "홈 카테고리 카드 4개")
        check(page.locator(".quick-item").count() == 12, "홈 빠른 문장 12개")

        q0 = page.locator(".quick-item").nth(0)
        qtext = q0.locator(".quick-text").inner_text()
        q0.locator("[data-copy-text]").click()
        page.wait_for_timeout(250)
        check(page.evaluate("navigator.clipboard.readText()") == qtext, "홈 빠른 문장 복사 = 클립보드")
        check(page.locator("#toast").is_visible(), "홈 복사 토스트")

        page.locator("#homeSearch").fill("환불")
        page.wait_for_timeout(200)
        check(page.locator("#searchResults").is_visible(), "검색: 결과 표시")
        n_hits = page.locator("#searchResults .search-hit").count()
        check(n_hits >= 3, f"검색 '환불' 결과 {n_hits}개 (≥3)")
        href = page.locator("#searchResults .search-hit a").nth(0).get_attribute("href")
        check("/?s=" in href and href.split("?")[0] in PATHS.values(), f"검색 결과 링크 형식: {href}")
        visible_quick = page.locator(".quick-item:visible").count()
        check(0 <= visible_quick < 12, f"검색 중 빠른 문장 필터 ({visible_quick}개)")

        page.locator("#homeSearch").fill("zzzz없는상황")
        page.wait_for_timeout(200)
        check(not page.locator("#searchResults").is_visible() and page.locator("#searchEmpty").is_visible(), "검색: 결과 없음 안내")
        page.locator("#homeSearch").fill("")
        page.wait_for_timeout(200)
        check(not page.locator("#searchResults").is_visible() and page.locator(".quick-item:visible").count() == 12, "검색 비우면 전체 복원")

        page.locator("#homeSearch").fill("단가")
        page.wait_for_timeout(200)
        hit_txt = page.locator("#searchResults").inner_text()
        check("단가" in hit_txt, f"검색 '단가': 관련 상황 노출")
        page.locator("#homeSearch").fill("")

        # FAQ 접고 펴기
        d0 = page.locator("#faq details.faq-item").nth(0)
        check(not d0.evaluate("d => d.open"), "FAQ 기본 닫힘")
        d0.locator("summary").click()
        check(d0.evaluate("d => d.open"), "FAQ 클릭 시 열림")
        check(not errs, f"홈 JS 오류 없음 {errs[:2]}")
        page.close()

        # ------------------------------------------------------------------
        print("== 5) 개인정보 페이지 ==")
        page = ctx.new_page()
        page.goto(base + "/privacy/", wait_until="load")
        page.wait_for_timeout(300)
        txt = page.locator("main").inner_text()
        check("서버로 전송되지 않" in txt and "법적 면책" in txt and "Google AdSense" in txt, "개인정보 본문 핵심 문구")
        check(page.locator("a[href^='mailto:']").count() >= 1, "문의 메일 링크")
        check(page.locator("main a[href='/']").count() >= 1, "홈으로 링크")
        page.close()

        ctx.close()
        b.close()


def main():
    Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(PUB))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        run(port)
    finally:
        httpd.shutdown()
    res = {"pass": PASS, "fail": FAIL, "fails": FAILS, "checks": CHECKS}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n결과: {PASS} PASS / {FAIL} FAIL -> {OUT}")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
