#!/usr/bin/env python3
"""KBL봇 랜딩 페이지 미리보기 렌더러.

- index.html을 모바일 390px 뷰포트(DPR 2)로 열어 전체 페이지 스크린샷을 저장한다.
  결과: preview_mobile.png (780px 폭), preview_mobile_fold.png (첫 화면만)
- 데스크톱 1280px 뷰포트 스크린샷도 함께 저장한다. 결과: preview_desktop.png
- assets/og-source.html을 1200x630으로 렌더해 assets/og.png를 만든다.

사용:
    LD_LIBRARY_PATH=/workspace/.cache/chromedeps/root/usr/lib/x86_64-linux-gnu \\
        python3 tools/render.py

렌더에 필요한 chromium 라이브러리는 .cache/chromedeps에 로컬로 풀어 두었다
(시스템 패키지 설치 없이 playwright chromium headless shell을 띄우기 위함).
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"
OG_SRC = ROOT / "assets" / "og-source.html"


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--font-render-hinting=none"])

        # 모바일 390px
        page = browser.new_page(
            viewport={"width": 390, "height": 844}, device_scale_factor=2
        )
        page.goto(INDEX.as_uri(), wait_until="load")
        page.wait_for_timeout(400)
        page.screenshot(path=str(ROOT / "preview_mobile.png"), full_page=True)
        page.screenshot(path=str(ROOT / "preview_mobile_fold.png"), full_page=False)
        print("saved preview_mobile.png / preview_mobile_fold.png")

        # 데스크톱 1280px (검수용)
        desk = browser.new_page(
            viewport={"width": 1280, "height": 900}, device_scale_factor=1
        )
        desk.goto(INDEX.as_uri(), wait_until="load")
        desk.wait_for_timeout(300)
        desk.screenshot(path=str(ROOT / "preview_desktop.png"), full_page=True)
        print("saved preview_desktop.png")

        # OG 이미지 1200x630
        og = browser.new_page(
            viewport={"width": 1200, "height": 630}, device_scale_factor=1
        )
        og.goto(OG_SRC.as_uri(), wait_until="load")
        og.wait_for_timeout(300)
        og.screenshot(path=str(ROOT / "assets" / "og.png"), full_page=False)
        print("saved assets/og.png")

        browser.close()


if __name__ == "__main__":
    main()
