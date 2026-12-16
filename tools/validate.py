#!/usr/bin/env python3
"""KBL봇 랜딩 페이지 배포 전 검증 (카카오톡 웹 스타일 개편판).

검사 항목
A. 구조·메타
  1. title 일치·길이, description 길이, canonical, viewport, lang, theme-color
  2. OG/Twitter 태그, og:image:alt
  3. h1 1개, h2 4개 이상
B. 구조화 데이터
  4. JSON-LD 파싱, @graph 노드(SoftwareApplication/FAQPage/BreadcrumbList)
  5. SoftwareApplication 필수 필드·sameAs 3종·offers(무료)·aggregateRating 금지
  6. FAQ 5문항 이상, 질문·답변이 화면 본문과 일치, Breadcrumb 4단계
C. 카카오톡 웹 스타일 토큰
  7. 화이트/소프트그레이/톡캔버스/카카오옐로우/딥차콜 토큰
  8. Pretendard Variable CDN 1건 + 시스템 폴백 스택, clamp() 스케일 5개 이상
  9. tabular-nums, 자간 토큰, 말풍선 꼬리, z-index 계층
D. 레이아웃·인터랙션
 10. 모바일 하단 sticky CTA(고정·safe-area·1024px 숨김) + 본문 하단 여백
 11. 퀵리플라이 칩 4개(data-key)·44px 터치 타깃, 인라인 스크립트만, 응답 맵
E. 콘텐츠·배포
 12. 입력→결과 표 5행 이상, 본문 필수 문구, 안전고지 3종, CTA 반복
 13. robots/sitemap/canonical 일관, 내부 앵커, rel=noopener, 외부 링크 3종
 14. 외부 리소스는 Pretendard CDN만 허용

사용: python3 tools/validate.py
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"

fails: list[str] = []
warns: list[str] = []
oks: list[str] = []


def ok(msg: str) -> None:
    oks.append(msg)


def fail(msg: str) -> None:
    fails.append(msg)


def warn(msg: str) -> None:
    warns.append(msg)


def check(cond: bool, ok_msg: str, fail_msg: str) -> bool:
    if cond:
        ok(ok_msg)
    else:
        fail(fail_msg)
    return cond


class Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.attrs: dict[str, list[dict]] = {}
        self.scripts: list[tuple[str, str]] = []  # (type, text)
        self._in_script = False
        self._buf: list[str] = []
        self._script_type = ""
        self.text_parts: list[str] = []
        self._skip_text = False
        self.headings: list[tuple[str, str]] = []
        self._heading: str | None = None
        self._h_buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        d = {k: (v or "") for k, v in attrs}
        self.attrs.setdefault(tag, []).append(d)
        if tag == "script":
            self._in_script = True
            self._buf = []
            self._script_type = d.get("type", "")
        if tag in ("style", "script"):
            self._skip_text = True
        if tag in ("h1", "h2", "h3"):
            self._heading = tag
            self._h_buf = []
        if tag == "br":
            self.text_parts.append(" ")

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_script = False
            self.scripts.append((self._script_type, "".join(self._buf)))
        if tag in ("style", "script"):
            self._skip_text = False
        if tag == self._heading and self._heading:
            self.headings.append((self._heading, " ".join("".join(self._h_buf).split())))
            self._heading = None

    def handle_data(self, data):
        if self._in_script:
            self._buf.append(data)
            return
        if self._skip_text:
            return
        self.text_parts.append(data)
        if self._heading:
            self._h_buf.append(data)

    @property
    def text(self) -> str:
        return "".join(self.text_parts)


def norm(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("\u00a0", " ")
    return re.sub(r"\s+", "", s)


html = INDEX.read_text(encoding="utf-8")
c = Collector()
c.feed(html)
page_text = norm(c.text)

CSS = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
INLINE_JS = "\n".join(s for t, s in c.scripts if not t or "ld+json" not in t.lower())

# ── A. 구조·메타 ────────────────────────────────────────────────────────
title_txt = re.search(r"<title>(.*?)</title>", html, re.S).group(1).strip()
expected_title = "KBL봇 | 카카오톡에서 프로농구 점수·일정·순위 보는 팬 제작 챗봇"
check(title_txt == expected_title, f"title 일치({len(title_txt)}자)", f"title 불일치: {title_txt}")
check(len(title_txt) <= 70, "title 70자 이내", f"title 김: {len(title_txt)}자")

meta = {m.get("name") or m.get("property"): m.get("content", "") for m in c.attrs.get("meta", [])}
desc = meta.get("description", "")
if not 80 <= len(desc) <= 160:
    warn(f"description 길이 {len(desc)}자(권장 80~160)")
else:
    ok(f"description {len(desc)}자")

canon = [l for l in c.attrs.get("link", []) if l.get("rel") == "canonical"]
base = ""
if not canon:
    fail("canonical 링크 없음")
else:
    base = canon[0]["href"]
    ok(f"canonical: {base}")

for tag in ("og:type", "og:title", "og:description", "og:url", "og:image", "og:site_name", "og:locale", "og:image:alt"):
    if not meta.get(tag):
        fail(f"{tag} 누락")
if all(meta.get(t) for t in ("og:type", "og:title", "og:description", "og:url", "og:image", "og:image:alt")):
    ok("Open Graph 필수 태그 + 이미지 alt 확인")
for tag in ("twitter:card", "twitter:title", "twitter:description", "twitter:image"):
    if not meta.get(tag):
        fail(f"{tag} 누락")
if all(meta.get(t) for t in ("twitter:card", "twitter:title", "twitter:description", "twitter:image")):
    ok("Twitter 카드 태그 확인")

check(
    bool(meta.get("viewport")) and "width=device-width" in meta.get("viewport", ""),
    "viewport 모바일 설정 확인",
    "viewport 없음/부적절",
)
check((c.attrs.get("html") or [{}])[0].get("lang", "") == "ko", "html lang=ko", "html lang=ko 아님")
check(
    meta.get("theme-color", "").upper() == "#FFFFFF",
    "theme-color #FFFFFF(카카오 웹 화이트)",
    f"theme-color 부적절: {meta.get('theme-color')!r}",
)

h1s = [t for tag, t in c.headings if tag == "h1"]
check(len(h1s) == 1, f"h1 1개: {h1s[0] if h1s else None}", f"h1 개수 {len(h1s)}")
h2s = [t for tag, t in c.headings if tag == "h2"]
check(len(h2s) >= 4, f"h2 {len(h2s)}개(4개 이상)", f"h2 부족: {len(h2s)}개")

# ── B. 구조화 데이터 ───────────────────────────────────────────────────
ld_blocks = [(t, s) for t, s in c.scripts if "ld+json" in t.lower()]
if not ld_blocks:
    fail("JSON-LD 스크립트 없음")
else:
    ok(f"JSON-LD 블록 {len(ld_blocks)}개")

nodes = []
parsed_ok = True
for t, s in ld_blocks:
    try:
        data = json.loads(s)
    except json.JSONDecodeError as e:
        fail(f"JSON-LD 파싱 실패: {e}")
        parsed_ok = False
        continue
    if isinstance(data, dict) and "@graph" in data:
        nodes.extend(data["@graph"])
    elif isinstance(data, list):
        nodes.extend(data)
    else:
        nodes.append(data)
if parsed_ok:
    ok(f"JSON-LD 파싱 성공, 노드 {len(nodes)}개")

by_type: dict[str, list[dict]] = {}
for n in nodes:
    by_type.setdefault(n.get("@type"), []).append(n)

app = by_type.get("SoftwareApplication", [None])[0]
faq = by_type.get("FAQPage", [None])[0]
crumbs = by_type.get("BreadcrumbList", [None])[0]

if app is None:
    fail("SoftwareApplication 노드 없음")
else:
    ok("SoftwareApplication 노드 확인")
    for f in ("name", "applicationCategory", "operatingSystem", "description", "url", "inLanguage", "featureList"):
        if not app.get(f):
            fail(f"SoftwareApplication.{f} 누락")
    if all(app.get(f) for f in ("name", "applicationCategory", "operatingSystem", "description", "url", "inLanguage")):
        ok("SoftwareApplication 필수 필드 확인")
    if app.get("applicationCategory") == "SportsApplication":
        ok("applicationCategory=SportsApplication")
    same_as = app.get("sameAs", [])
    for u in (
        "https://pf.kakao.com/_pxgeWX",
        "https://www.instagram.com/kblbot_kr/",
        "https://www.threads.com/@kblbot_kr",
    ):
        if u not in same_as:
            fail(f"sameAs에 {u} 없음")
    if len(same_as) == 3:
        ok("sameAs 3개(카카오톡 채널·인스타·Threads) 확인")
    offers = app.get("offers") or {}
    check(
        offers.get("price") == "0",
        "offers price 0(무료) 확인",
        f"offers에 price 0 없음: {offers!r}",
    )
    for bad in ("aggregateRating", "review"):
        if bad in app:
            fail(f"SoftwareApplication에 {bad} 있음(리치 결과 정책 위반 소지)")

if faq is None:
    fail("FAQPage 노드 없음")
else:
    qs = faq.get("mainEntity", [])
    if len(qs) < 5:
        fail(f"FAQ 개수 {len(qs)}개(5개 이상 필요)")
    else:
        ok(f"FAQPage {len(qs)}문항 확인")
    bad_items = 0
    for q in qs:
        name = q.get("name", "")
        ans = q.get("acceptedAnswer", {}).get("text", "")
        if q.get("@type") != "Question" or not name or not ans:
            fail(f"FAQ 항목 형식 오류: {name!r}")
            bad_items += 1
            continue
        if norm(name) not in page_text:
            fail(f"FAQ 질문이 본문에 없음: {name}")
        if norm(ans) not in page_text:
            fail(f"FAQ 답변이 본문에 없음: {name}")
    if not bad_items and all(
        norm(q.get("name", "")) in page_text and norm(q.get("acceptedAnswer", {}).get("text", "")) in page_text
        for q in qs
    ):
        ok(f"FAQ {len(qs)}문항 모두 본문 텍스트와 일치")

if crumbs is None:
    fail("BreadcrumbList 노드 없음")
else:
    items = crumbs.get("itemListElement", [])
    ok(f"BreadcrumbList {len(items)}단계") if len(items) == 4 else fail(f"Breadcrumb 단계 {len(items)}개(4개 필요)")

if "aggregateRating" in html:
    fail("HTML 어딘가에 aggregateRating 문자열 존재")
else:
    ok("aggregateRating 없음(정책 위반 방지)")

# ── C. 카카오톡 웹 스타일 토큰 ─────────────────────────────────────────
tokens = {
    "--bg:#FFFFFF": "화이트 바탕",
    "--bg-section:#F7F8FA": "소프트 그레이 섹션",
    "--bg-talk:#BACEE0": "톡 캔버스",
    "--kakao:#FEE500": "카카오 옐로우",
    "--ink:#191919": "딥차콜",
}
missing_tokens = [label for token, label in tokens.items() if token not in CSS.replace(" ", "")]
check(not missing_tokens, f"컬러 토큰 5종 확인({', '.join(tokens.values())})", f"컬러 토큰 누락: {missing_tokens}")

font_links = [l for l in c.attrs.get("link", []) if "pretendard" in (l.get("href") or "").lower()]
check(
    len(font_links) == 1 and "pretendardvariable" in font_links[0]["href"],
    f"Pretendard Variable CDN 1건: {font_links[0]['href'] if font_links else None}",
    f"Pretendard CDN 링크 이상: {font_links}",
)
preconnect = [l for l in c.attrs.get("link", []) if l.get("rel") == "preconnect"]
check(
    any("cdn.jsdelivr.net" in (l.get("href") or "") for l in preconnect),
    "Pretendard CDN preconnect 확인",
    "cdn.jsdelivr.net preconnect 없음",
)
check(
    '"Pretendard Variable", Pretendard, -apple-system, BlinkMacSystemFont' in CSS
    and "system-ui, sans-serif" in CSS,
    "Pretendard + 시스템 폴백 스택 확인",
    "폰트 폴백 스택 누락",
)

clamps = len(re.findall(r"clamp\(", CSS))
check(clamps >= 5, f"clamp() 스케일 {clamps}곳", f"clamp() 부족: {clamps}곳")

tnums = CSS.count("tabular-nums")
check(tnums >= 3, f"tabular-nums {tnums}곳(숫자 정렬)", "tabular-nums 부족")
check(
    "-0.03em" in CSS and "-0.02em" in CSS and "--track:-0.02em" in CSS.replace(" ", ""),
    "자간 규격(-0.02em 기본, 제목 -0.03em) 확인",
    "자간 토큰 누락",
)
check(
    ".bubble--bot::before" in CSS and ".bubble--me::before" in CSS,
    "말풍선 꼬리(::before) 봇·사용자 확인",
    "말풍선 꼬리 스타일 누락",
)
check(
    "--z-sticky:40" in CSS.replace(" ", "") and "--z-header:50" in CSS.replace(" ", ""),
    "z-index 계층 토큰(헤더 50 / sticky 40) 확인",
    "z-index 계층 토큰 누락",
)

# ── D. 레이아웃·인터랙션 ───────────────────────────────────────────────
sticky_css = re.search(r"\.sticky-cta\s*\{(.*?)\}", CSS, re.S)
check(
    bool(sticky_css) and "position:fixed" in sticky_css.group(1),
    "모바일 하단 sticky CTA position:fixed 확인",
    "sticky CTA 고정 규칙 없음",
)
check(
    "env(safe-area-inset-bottom)" in CSS,
    "safe-area-inset-bottom 안전 영역 확보",
    "safe-area 안전 영역 누락",
)
check(
    re.search(r"@media\s*\(min-width:1024px\)\s*\{\s*\.sticky-cta\s*\{\s*display:none", CSS) is not None,
    "1024px 이상에서 sticky CTA 숨김",
    "데스크톱 sticky CTA 숨김 규칙 없음",
)
check(
    re.search(r"body\s*\{\s*padding-bottom:calc\(76px \+ env\(safe-area-inset-bottom\)\)", CSS) is not None,
    "본문 하단 여백 76px+safe-area 확보",
    "본문 하단 여백 규칙 없음",
)

chips = re.findall(r'<button class="chip" type="button" data-key="([^"]+)"', html)
check(
    chips == ["#SK", "#순위", "#오늘경기", "#승부예측"],
    f"퀵리플라이 칩 4개 확인: {chips}",
    f"칩 구성 다름: {chips}",
)
chip_css = re.search(r"\.chip\s*\{(.*?)\}", CSS, re.S)
check(
    bool(chip_css) and "min-height:44px" in chip_css.group(1) and "min-width:44px" in chip_css.group(1),
    "칩 터치 타깃 44x44px 확인",
    "칩 44px 터치 타깃 누락",
)
check(
    'aria-live="polite"' in html and "data-talk-log" in html,
    "톡 응답 영역 aria-live 확인",
    "톡 응답 영역 aria-live 없음",
)
ext_scripts = [s for s in c.attrs.get("script", []) if s.get("src")]
check(not ext_scripts, "인라인 스크립트만 사용(외부 스크립트 0)", f"외부 스크립트: {ext_scripts}")
check(
    "addEventListener" in INLINE_JS and INLINE_JS.count("'#") >= 4,
    "칩 클릭 리스너·응답 맵 4종 확인",
    "칩 클릭 스크립트/응답 맵 이상",
)

# ── E. 콘텐츠·배포 ─────────────────────────────────────────────────────
cmd_block = re.search(r'<section id="commands".*?</section>', html, re.S)
rows = len(re.findall(r"<tr>", cmd_block.group(0))) - 1 if cmd_block else 0
check(rows >= 5, f"입력→결과 표 {rows}행", f"입력→결과 표 행 부족: {rows}")
labels = len(re.findall(r'data-label="', cmd_block.group(0))) if cmd_block else 0
check(labels >= rows * 2, f"모바일 카드 스택용 data-label {labels}개", "data-label 부족(모바일 표 가독성)")

must = [
    "크블 보다가 스코어·순위 매번 찾아보기 귀찮아서 직접 만든 카톡 봇",
    "KBL봇은 카카오톡에서 프로농구(KBL)의 경기 스코어, 일정, 순위, 승부예측을 조회할 수 있는 비공식 팬 제작 챗봇입니다.",
    "한국프로농구연맹(KBL) 및 각 구단과 무관합니다.",
    "#팀이름",
    "링크가 안 열리면 카톡에서 ‘KBL봇’ 검색",
]
for m in must:
    (ok if norm(m) in page_text else fail)(f"본문 문구 확인: {m[:34]}")

safety = ["비공식", "예시", "지연"]
missing_safety = [s for s in safety if s not in page_text]
check(not missing_safety, "안전고지 3종(비공식·예시·지연) 본문 확인", f"안전고지 누락: {missing_safety}")

cta_count = len(re.findall(r'href="https://pf\.kakao\.com/_pxgeWX"', html))
check(cta_count >= 4, f"카카오 채널 CTA {cta_count}곳(상·중·하단·sticky)", f"CTA 부족: {cta_count}곳")

robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
sm_url = re.search(r"^Sitemap:\s*(\S+)$", robots, re.M)
if not sm_url:
    fail("robots.txt에 Sitemap 지시 없음")
else:
    ok(f"robots.txt Sitemap: {sm_url.group(1)}")
    if base and not sm_url.group(1).startswith(base.rsplit("/", 1)[0]):
        fail("robots Sitemap URL이 canonical과 다른 호스트")
check(
    re.search(r"^User-agent:\s*\*$", robots, re.M) is not None and re.search(r"^Allow:\s*/$", robots, re.M) is not None,
    "robots.txt 전체 허용 규칙 확인",
    "robots.txt 허용 규칙 이상",
)

try:
    tree = ET.parse(ROOT / "sitemap.xml")
    locs = [e.text.strip() for e in tree.getroot().iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    if base and locs == [base]:
        ok(f"sitemap.xml 유효, loc 1건: {locs[0]}")
    else:
        fail(f"sitemap loc 불일치: {locs} vs {base}")
except ET.ParseError as e:
    fail(f"sitemap.xml 파싱 실패: {e}")

ids = {
    d.get("id")
    for tag in ("div", "section", "main", "a", "p", "dl", "h2", "h3")
    for d in c.attrs.get(tag, [])
    if d.get("id")
}
anchors = {d.get("href") for d in c.attrs.get("a", []) if (d.get("href") or "").startswith("#")}
missing = sorted(a for a in anchors if a[1:] not in ids)
if missing:
    fail(f"끊어진 내부 앵커: {missing}")
else:
    ok(f"내부 앵커 {len(anchors)}개 모두 대상 존재")

blank = [d for d in c.attrs.get("a", []) if d.get("target") == "_blank"]
check(
    all("noopener" in (d.get("rel") or "") for d in blank),
    f"target=_blank {len(blank)}개 모두 rel=noopener",
    "target=_blank에 rel=noopener 누락",
)

out_links = sorted({d.get("href") for d in c.attrs.get("a", []) if (d.get("href") or "").startswith("http")})
expected_out = {
    "https://pf.kakao.com/_pxgeWX",
    "https://www.instagram.com/kblbot_kr/",
    "https://www.threads.com/@kblbot_kr",
}
check(set(out_links) == expected_out, f"외부 링크 3종 정확: {out_links}", f"외부 링크 구성 다름: {out_links}")

ALLOWED_EXT = {
    "https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css",
    "https://cdn.jsdelivr.net",
}
ext = []
for tag in ("script", "link", "img", "iframe", "source"):
    for d in c.attrs.get(tag, []):
        if d.get("rel") in ("canonical", "alternate"):
            continue
        u = d.get("src") or d.get("href") or ""
        if u.startswith("http://") or u.startswith("https://") or u.startswith("//"):
            ext.append((tag, u))
unexpected = [e for e in ext if e[1] not in ALLOWED_EXT]
check(
    not unexpected,
    f"외부 리소스는 Pretendard CDN {len(ext)}건뿐",
    f"허용되지 않은 외부 리소스: {unexpected}",
)

# ── 리포트 ──────────────────────────────────────────────────────────────
print(f"BASE URL: {base or '(canonical 없음)'}\n")
print(f"통과 {len(oks)}건")
for o in oks:
    print("  [OK]  ", o)
if warns:
    print(f"\n주의 {len(warns)}건")
    for w in warns:
        print("  [WARN]", w)
if fails:
    print(f"\n실패 {len(fails)}건")
    for f in fails:
        print("  [FAIL]", f)
    sys.exit(1)
print(f"\n모든 검사 통과({len(oks)}건)")
