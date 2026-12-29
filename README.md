# 딱말해 (say.1yeol.com) — 해지·거절 문장 조립기

상황·톤·전달 방법을 고르고 서비스명·날짜·이름을 넣으면, 그대로 복사해 보낼 수 있는
해지·거절 문장 3안을 만들어 주는 **100% 정적·무서버** 웹사이트입니다.
입력값은 서버로 전송·저장되지 않으며 모든 조립은 브라우저 안에서 이뤄집니다.

- 라이브: https://say.1yeol.com (HTTP 200 · 2026-12-29 배포)
- 저장소: https://github.com/stst12345/say-builder (public · main)
- 호스팅: Cloudflare Pages `say-builder` (Git 연결, 빌드 명령 없음, 출력 디렉터리 `public`)
- 배포 기록: `work/deploy-log-2026-12-29-say-1yeol.md` · 라이브 검증 `work/say-1yeol-deploy/live_check.py`
- Search Console: `https://say.1yeol.com/sitemap.xml` 제출 성공(발견 6 URL) · `/` , `/cancel/subscription-refund/` , `/cancel/spam-refusal/` 색인 생성 요청 접수(2026-12-29)

## 페이지 구성 (SEO 고정 URL)

| 경로 | 내용 | 상황 수 |
|---|---|---|
| `/` | 홈 — 상황 검색 + 4개 카테고리 + 자주 찾는 문장 바로 복사 + FAQ | — |
| `/cancel/subscription-refund/` | 구독·정기결제 해지 / 무료체험 / 7일 청약철회 / 미이용 / 이중결제 / 가격 인상 | 6 |
| `/cancel/spam-refusal/` | 광고 문자 / 광고 이메일 / 전화 영업 / 영업 DM / 카카오톡 채널 | 5 |
| `/refusal/work-schedule/` | 거래처 미팅 / 일정 조정 / 단가 협상 / 납기 단축 / 추가 업무 | 5 |
| `/refusal/personal-polite/` | 모임 초대 / 부탁 / 돈 / 지인 영업 / 소개팅 주선 | 5 |
| `/privacy/` | 개인정보처리방침 · 법적 면책 고지 · 이용 안내 | — |

빌더 동작: **상황(칩) × 톤 3단계(정중하게/단호하게/공식·서면) × 채널 4종(이메일/문자·카톡/고객센터·통화/DM) × 변형 3안(기본/짧게/한 번 더 확인)**.
선택 입력 3칸(서비스·상대방 이름 / 날짜·주문번호·금액 / 내 이름·연락처)은 실시간으로 문장에 반영되고,
이메일은 제목(+제목 복사 버튼)이 따로 붙습니다. 결과마다 `복사` 버튼·`복사됨!` 토스트·글자 수 표시,
상황별 체크리스트(클릭 체크)가 있습니다. `?s=<상황id>` 딥링크 지원.

## 파일

```
public/
  index.html
  cancel/subscription-refund/index.html
  cancel/spam-refusal/index.html
  refusal/work-schedule/index.html
  refusal/personal-polite/index.html
  privacy/index.html
  assets/style.css · app.js · say-builder.js
  og-image.png · favicon.svg · robots.txt · sitemap.xml · ads.txt · _headers
tools/
  content.py            # 모든 문장·상황·FAQ·법령 안내 데이터 (단일 원본)
  gen_site.py           # HTML·sitemap·robots·ads.txt·_headers·favicon 생성
  gen_og.py             # og-image.png (1200×630) 생성
tests/
  test_logic.py         # 데이터·템플릿·조립 로직 단위 테스트 (1176 checks · 반말/존댓말 혼용·끝문장 중복·조사·채널 불일치 포함)
  test_ui.py            # Playwright 렌더링·복사·검색·체크리스트·반응형 (186 checks)
  result_logic.json · result_ui.json
```

## 빌드·테스트

```bash
python3 tools/gen_site.py && python3 tools/gen_og.py
LD_LIBRARY_PATH=/workspace/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_logic.py
LD_LIBRARY_PATH=/workspace/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_ui.py
```

## 애드센스 (ca-pub-3132562341790872)

| 위치 | 단위 이름 | 슬롯 ID | 형식 |
|---|---|---|---|
| 상단 `.ad-wrap.ad-top` | `say_상단_디스플레이` | **2395296563** | display · auto · full-width-responsive |
| 중간 `.ad-wrap.ad-mid` (상황별 주의사항 아래·FAQ 위) | `say_중간_인아티클` | **3712035639** | in-article · fluid |
| 하단 `.ad-wrap.ad-bottom` (FAQ·법령 아래) | `say_하단_멀티플렉스` | **5951398197** | multiplex · autorelaxed |

로더 1회 + 슬롯별 `push({})`. `.ad-wrap:has(ins.adsbygoogle[data-ad-status="unfilled"]) { display:none }`
+ JS(`collapseEmptyAds`, 로드 3.5초 후 빈 멀티플렉스 접기)로 unfilled 빈 공간을 남기지 않습니다.
개인정보 페이지에는 하단 멀티플렉스 1개만 둡니다.

## 법적 안내 문구

모든 문장과 제도 안내는 **일반 참고용 템플릿이며 법률 조언이 아님**을 각 페이지 하단과
개인정보 페이지에 명시했습니다. 인용한 법령은 전자상거래법 제17조(청약철회),
정보통신망법 제50조(광고성 정보), 개인정보보호법 제36·37조, 민법 제428조의2(보증의 서면) 등
일반적 기준이며, 단정·과장을 피하고 관계기관(1372·118) 확인을 안내합니다.
