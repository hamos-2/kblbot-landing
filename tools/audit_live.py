#!/usr/bin/env python3
"""공개 배포된 KBL봇 랜딩 페이지 라이브 감사.

tools/audit.py와 같은 검사를 file:// 대신 실제 URL로 수행하고,
뷰포트별 스크린샷을 남긴다.

사용:
    LD_LIBRARY_PATH=/workspace/.cache/chromedeps/root/usr/lib/x86_64-linux-gnu \
        python3 tools/audit_live.py https://kblbot-kr.pages.dev/ out_dir
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

VIEWPORTS = [("360", 360, 800), ("390", 390, 844), ("768", 768, 1024), ("1280", 1280, 900)]
CHIPS = ["#SK", "#순위", "##오늘경기", "#승부예측"]
CHIPS = ["#SK", "#순위", "#오늘경기", "#승부예측"]

OVERFLOW_JS = """
() => {
  const d = document.documentElement, b = document.body;
  return {docScroll: d.scrollWidth, docClient: d.clientWidth,
          bodyScroll: b.scrollWidth, bodyClient: b.clientWidth};
}
"""


def main() -> int:
    url = sys.argv[1] if len(sys.argv) > 1 else "https://kblbot-kr.pages.dev/"
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "/workspace/tmp/kbl-live")
    out.mkdir(parents=True, exist_ok=True)
    fails, report = [], {}

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--font-render-hinting=none"])
        for label, w, h in VIEWPORTS:
            page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            errors, responses = [], []
            page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
            page.on("response", lambda r: responses.append((r.status, r.url)) if r.status >= 400 else None)
            page.goto(url, wait_until="load")
            page.wait_for_timeout(900)

            ov = page.evaluate(OVERFLOW_JS)
            chips = page.eval_on_selector_all(
                ".chip",
                "els => els.map(e => {const r = e.getBoundingClientRect(); return {key: e.getAttribute('data-key'), w: Math.round(r.width), h: Math.round(r.height)};})",
            )
            before = page.eval_on_selector_all(".msg", "els => els.length")
            page.click('.chip[data-key="#SK"]')
            page.wait_for_timeout(700)
            after = page.eval_on_selector_all(".msg", "els => els.length")
            last_bot = page.eval_on_selector_all(".msg--bot .bubble--bot", "els => els.length ? els[els.length-1].textContent.trim() : ''")
            sticky = page.eval_on_selector(".sticky-cta", "e => getComputedStyle(e).display !== 'none'")
            font_ok = page.evaluate("""() => { if (!document.fonts) return null; try { return document.fonts.check('700 16px "Pretendard Variable"'); } catch (e) { return null; } }""")
            title = page.title()
            shot = str(out / f"live_{label}.png")
            page.screenshot(path=shot, full_page=(label == "390"))

            report[label] = {"viewport": f"{w}x{h}", "title": title, "overflow": ov, "http_errors": responses,
                             "console_errors": errors, "chips": chips, "messages": [before, after],
                             "last_bot": last_bot, "sticky_visible": sticky, "pretendard_loaded": font_ok, "screenshot": shot}

            if ov["docScroll"] > ov["docClient"] or ov["bodyScroll"] > ov["bodyClient"]:
                fails.append(f"[{label}] 가로 오버플로 {ov}")
            if errors:
                fails.append(f"[{label}] 콘솔 에러 {errors[:3]}")
            if responses:
                fails.append(f"[{label}] 4xx/5xx 응답 {responses[:3]}")
            if [c["key"] for c in chips] != CHIPS:
                fails.append(f"[{label}] 칩 구성 다름 {[c['key'] for c in chips]}")
            if after <= before or "SK 나이츠" not in (last_bot or ""):
                fails.append(f"[{label}] 칩 응답 이상 ({before}→{after}, {last_bot!r})")
            if sticky != (w < 1024):
                fails.append(f"[{label}] sticky CTA={sticky} (기대 {w < 1024})")
            if not title.startswith("KBL봇"):
                fails.append(f"[{label}] 타이틀 이상: {title!r}")
            page.close()
        browser.close()

    print(json.dumps(report, ensure_ascii=False, indent=2))
    print()
    if fails:
        print(f"실패 {len(fails)}건")
        for f in fails:
            print("  [FAIL]", f)
        return 1
    print("전 항목 통과: 뷰포트 4개 · 오버플로 0 · 콘솔 에러 0 · 4xx 0 · 칩 동작 · sticky CTA")
    return 0


if __name__ == "__main__":
    sys.exit(main())
