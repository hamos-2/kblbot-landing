#!/usr/bin/env python3
"""랜딩 페이지의 기준 URL(호스트)을 한 번에 바꾼다.

index.html(canonical, og:url, og:image, JSON-LD @id/url/image), sitemap.xml,
robots.txt(Sitemap), llms.txt에 박힌 호스트를 모두 같은 값으로 교체한다.

사용:
    python3 tools/set_base_url.py https://kblbot-kr.pages.dev
    python3 tools/set_base_url.py https://hamos-2.github.io/kblbot-landing

인자 없이 실행하면 현재 기준 URL만 보여준다.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ["index.html", "sitemap.xml", "robots.txt", "llms.txt"]
PATTERN = re.compile(r"https://[a-z0-9.-]+(?:/[A-Za-z0-9_./-]*)?(?=/?[\"'<\s]|$)")


def current_base() -> str:
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<link rel="canonical" href="([^"]+)"', html)
    return m.group(1) if m else "(없음)"


def main() -> None:
    if len(sys.argv) < 2:
        print("현재 기준 URL:", current_base())
        return

    new = sys.argv[1].rstrip("/") + "/"
    if not new.startswith("https://"):
        sys.exit("https:// 로 시작하는 URL을 넣어 주세요.")
    old = current_base()
    if old == "(없음)":
        sys.exit("canonical을 찾지 못했습니다.")

    changed = []
    for name in FILES:
        p = ROOT / name
        text = p.read_text(encoding="utf-8")
        # 파일마다 바뀔 수 있는 URL 형태: 루트(<base>)와 하위 경로(<base>assets/...)
        count = text.count(old)
        if count:
            text = text.replace(old, new)
            p.write_text(text, encoding="utf-8")
            changed.append(f"{name}: {count}곳")

    print(f"{old} -> {new}")
    for c in changed:
        print("  ", c)
    if not changed:
        print("  바뀐 곳 없음")


if __name__ == "__main__":
    main()
