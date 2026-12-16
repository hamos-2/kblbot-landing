#!/usr/bin/env python3
"""KBL봇 랜딩 페이지 반응형·인터랙션 감사.

뷰포트 360 / 390 / 768 / 1280에서
1. 가로 오버플로(documentElement.scrollWidth <= clientWidth, body 동일) 0건
2. 넘치는 요소 목록 수집(진단용)
3. 콘솔 에러·페이지 에러 0건
4. 퀵리플라이 칩 4개 존재·터치 타깃 44x44 이상·클릭 시 톡 말풍선 응답 전환
5. 모바일 하단 sticky CTA 표시(360·390·768) / 숨김(1280)
6. Pretendard 웹폰트 로드 여부

사용:
    LD_LIBRARY_PATH=/workspace/.cache/chromedeps/root/usr/lib/x86_64-linux-gnu \
        python3 tools/audit.py
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"

VIEWPORTS = [
    ("360", 360, 800),
    ("390", 390, 844),
    ("768", 768, 1024),
    ("1280", 1280, 900),
]

CHIPS = ["#SK", "#순위", "#오늘경기", "#승부예측"]

OVERFLOW_JS = """
() => {
  const d = document.documentElement;
  const b = document.body;
  return {
    docScroll: d.scrollWidth,
    docClient: d.clientWidth,
    bodyScroll: b.scrollWidth,
    bodyClient: b.clientWidth,
    offenders: (function () {
      const out = [];
      const w = d.clientWidth;
      document.querySelectorAll('body *').forEach(function (el) {
        const r = el.getBoundingClientRect();
        if (r.width === 0 && r.height === 0) return;
        if (r.right > w + 1 || r.left < -1) {
          out.push({
            tag: el.tagName.toLowerCase(),
            cls: (el.className && el.className.toString ? el.className.toString() : ''),
            right: Math.round(r.right),
            left: Math.round(r.left),
            w: Math.round(r.width)
          });
        }
      });
      return out.slice(0, 12);
    })()
  };
}
"""


def main() -> int:
    fails: list[str] = []
    report: dict = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--font-render-hinting=none"])

        for label, w, h in VIEWPORTS:
            page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            errors: list[str] = []
            page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
            page.goto(INDEX.as_uri(), wait_until="load")
            page.wait_for_timeout(600)

            ov = page.evaluate(OVERFLOW_JS)
            # 칩: 개수·터치 타깃
            chips = page.eval_on_selector_all(
                ".chip",
                """els => els.map(e => {
                    const r = e.getBoundingClientRect();
                    return {key: e.getAttribute('data-key'), w: Math.round(r.width), h: Math.round(r.height)};
                })""",
            )
            before = page.eval_on_selector_all(".msg", "els => els.length")
            page.click('.chip[data-key="#SK"]')
            page.wait_for_timeout(700)
            after = page.eval_on_selector_all(".msg", "els => els.length")
            last_bot = page.eval_on_selector_all(
                ".msg--bot .bubble--bot", "els => els.length ? els[els.length-1].textContent.trim() : ''"
            )
            active = page.eval_on_selector_all(".chip.is-active", "els => els.map(e => e.getAttribute('data-key'))")
            sticky_visible = page.eval_on_selector(
                ".sticky-cta", "e => getComputedStyle(e).display !== 'none'"
            )
            font_ok = page.evaluate(
                """() => {
                    if (!document.fonts) return null;
                    try { return document.fonts.check('700 16px "Pretendard Variable"'); } catch (e) { return null; }
                }"""
            )

            res = {
                "viewport": f"{w}x{h}",
                "docScroll": ov["docScroll"],
                "docClient": ov["docClient"],
                "bodyScroll": ov["bodyScroll"],
                "bodyClient": ov["bodyClient"],
                "offenders": ov["offenders"],
                "console_errors": errors,
                "chips": chips,
                "messages_before": before,
                "messages_after": after,
                "last_bot": last_bot,
                "active_chip": active,
                "sticky_visible": sticky_visible,
                "pretendard_loaded": font_ok,
            }
            report[label] = res

            if ov["docScroll"] > ov["docClient"]:
                fails.append(f"[{label}] 가로 오버플로 {ov['docScroll']} > {ov['docClient']}")
            if ov["bodyScroll"] > ov["bodyClient"]:
                fails.append(f"[{label}] body 가로 오버플로 {ov['bodyScroll']} > {ov['bodyClient']}")
            if errors:
                fails.append(f"[{label}] 콘솔 에러 {len(errors)}건: {errors[:3]}")
            keys = [c["key"] for c in chips]
            if keys != CHIPS:
                fails.append(f"[{label}] 칩 구성 다름: {keys}")
            small = [c for c in chips if c["w"] < 44 or c["h"] < 44]
            if small:
                fails.append(f"[{label}] 44px 미만 터치 타깃: {small}")
            if after <= before:
                fails.append(f"[{label}] 칩 클릭 후 말풍선이 늘지 않음 ({before} → {after})")
            if not last_bot or last_bot in ("…", "") or "SK 나이츠" not in last_bot:
                fails.append(f"[{label}] 칩 응답 텍스트 이상: {last_bot!r}")
            if active != ["#SK"]:
                fails.append(f"[{label}] 선택 칩 상태 이상: {active}")
            expect_sticky = w < 1024
            if sticky_visible != expect_sticky:
                fails.append(f"[{label}] sticky CTA 표시={sticky_visible} (기대 {expect_sticky})")

            page.close()

        browser.close()

    print(json.dumps(report, ensure_ascii=False, indent=2))
    print()
    if fails:
        print(f"실패 {len(fails)}건")
        for f in fails:
            print("  [FAIL]", f)
        return 1
    print(f"전 항목 통과: 뷰포트 {len(VIEWPORTS)}개 · 오버플로 0 · 콘솔 에러 0 · 칩 동작 확인")
    return 0


if __name__ == "__main__":
    sys.exit(main())
