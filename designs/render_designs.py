#!/usr/bin/env python3
"""KBL봇 랜딩 디자인 시안 4종 모바일 스크린샷 렌더러.

- designs/design_a.html ~ design_d.html 을 모바일 390x1100 뷰포트(DPR 2)로 열어
  designs/design_a.png ~ design_d.png 로 저장한다.
- 사용:
    LD_LIBRARY_PATH=/workspace/.cache/chromedeps/root/usr/lib/x86_64-linux-gnu \
        python3 designs/render_designs.py [a b c d]
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
KEYS = sys.argv[1:] or ["a", "b", "c", "d"]


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--font-render-hinting=none"])
        for key in KEYS:
            src = HERE / f"design_{key}.html"
            page = browser.new_page(
                viewport={"width": 390, "height": 1100}, device_scale_factor=2
            )
            page.goto(src.as_uri(), wait_until="load")
            page.wait_for_timeout(500)
            page.screenshot(path=str(HERE / f"design_{key}.png"), full_page=False)
            page.close()
            print(f"saved designs/design_{key}.png")
        browser.close()


if __name__ == "__main__":
    main()
