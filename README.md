# KBL봇 랜딩 페이지 (kblbot-landing)

`🏀 KBL봇`(카카오톡 채널 `pf.kakao.com/_pxgeWX`)의 검색·AI 인용용 공개 정적 랜딩 페이지입니다.
빌드 도구 없이 파일 그대로 올리는 구성이며, 외부 요청은 **Pretendard Variable 웹폰트 CDN 1건**뿐입니다(스크립트·이미지 외부 요청 0건).

## 디자인 시스템 (카카오톡 웹페이지 스타일)

`vooy-01`(UI/UX 토큰) + `keyring-01`(CRO·카피·SEO/GEO) 설계를 통합한 개편판입니다. 카카오의 스타일만 차용했고 로고·상표 이미지는 쓰지 않습니다.

| 항목 | 값 |
| --- | --- |
| 컬러 | 화이트 `#FFFFFF` 바탕 / 소프트 그레이 `#F7F8FA` 섹션 / 톡 캔버스 `#BACEE0` / 카카오 옐로우 `#FEE500` / 딥차콜 `#191919` |
| 폰트 | `Pretendard Variable`(jsDelivr CDN) → Pretendard → `-apple-system` → `Apple SD Gothic Neo` → `Noto Sans KR` → `system-ui` |
| 타이포 | H1 `clamp(1.75rem, 1.2rem + 2.6vw, 2.75rem)` / H2 `clamp(1.375rem, 1.1rem + 1.4vw, 2rem)` / 본문 `clamp(.9375rem, .9rem + .2vw, 1.0625rem)`, 자간 `-0.02em`(제목 `-0.03em`), 숫자 `tabular-nums` |
| 레이어 | 헤더 sticky `z-index:50` → 콘텐츠 `z-index:1` → 모바일 하단 바 `z-index:40` (토큰 `--z-header/--z-sticky`) |
| 반응형 | 360 / 390 / 768 / 1024+ 브레이크포인트, 컨테이너 `min(100% - 2*--pad, 1120px)`(--pad 16→20→28→40px), 히어로 1단(모바일)→2단(768+) |
| 버튼 | 카카오 프라이머리 52~54px 높이(hover `#FFEB3B`, active `#F2D900`, focus-visible 3px 초점 링), 퀵리플라이 칩 44×44px 이상 |
| 모바일 CTA | 하단 고정 바(`position:fixed` + `env(safe-area-inset-bottom)`), 1024px 이상에서 숨김, 본문 하단 여백 `76px + safe-area` |
| 표 | 640px 미만에서 카드 스택으로 전환(`data-label` 사용, 가로 스크롤 없음) |

## 파일

| 파일 | 역할 |
| --- | --- |
| `index.html` | 랜딩 본문. 토큰·컴포넌트 CSS와 JSON-LD(SoftwareApplication·FAQPage·BreadcrumbList), 칩 인터랙션 인라인 스크립트 포함 |
| `robots.txt` | 전체 허용 + 검색·AI 크롤러 명시(GPTBot·ClaudeBot·PerplexityBot·Yeti 등) + Sitemap |
| `sitemap.xml` | 단일 URL 사이트맵 |
| `llms.txt` | AI 검색용 요약(정의·입력→결과 표·FAQ·링크) |
| `assets/favicon.svg` | 파비콘(인라인 SVG, 추가 요청 없음) |
| `assets/og.png` | Open Graph 이미지 1200×630 (`assets/og-source.html`로 생성, 카카오 톡 목업 포함) |
| `preview_mobile_fold.png` | 모바일 390×844 첫 화면(검수용, 배포 대상 아님) |
| `preview_mobile.png` | 모바일 390px 전체 스크린샷(검수용) |
| `preview_desktop.png` | 데스크톱 1280×900 전체 스크린샷(검수용) |
| `tools/render.py` | 위 미리보기·OG 이미지 재생성 |
| `tools/validate.py` | 배포 전 검증(56개 항목, 실패 시 exit 1) |
| `tools/audit.py` | Playwright 반응형·인터랙션 감사(360/390/768/1280, 오버플로·콘솔 에러·칩 클릭·sticky 표시) |
| `tools/set_base_url.py` | 기준 URL(호스트) 일괄 교체 |

## 기준 URL

현재 `index.html`(canonical·og:url·og:image·JSON-LD)·`sitemap.xml`·`robots.txt`·`llms.txt`에 들어간
기준 URL은 **`https://kblbot-kr.pages.dev/`** (Cloudflare Pages 프로젝트 `kblbot-kr` 전제)입니다.

호스트가 달라지면 아래처럼 한 번에 바꾸고 검증을 다시 돌립니다.

```bash
python3 tools/set_base_url.py https://hamos-2.github.io/kblbot-landing
python3 tools/validate.py
```

## 검증·미리보기 재생성

```bash
# 이 작업 환경: playwright chromium이 시스템 라이브러리 없이 뜨도록 로컬에 풀어 둔 경로
export LD_LIBRARY_PATH=/workspace/.cache/chromedeps/root/usr/lib/x86_64-linux-gnu
python3 tools/validate.py   # 56개 항목 검사, 실패 시 exit 1
python3 tools/audit.py      # 4개 뷰포트 오버플로 0·콘솔 에러 0·칩 클릭 동작
python3 tools/render.py     # preview_*.png, assets/og.png
```

## 배포

공개 저장소: `https://github.com/hamos-2/kblbot-landing` (public, `main`)

### A. Cloudflare Pages (루트 도메인, 배포 대상)

프로젝트 이름을 `kblbot-kr`로 만들면 `https://kblbot-kr.pages.dev/`가 루트 경로로 잡혀
canonical·sitemap·JSON-LD가 `https://kblbot-kr.pages.dev/` 그대로 맞습니다.

저장소에는 개발·검수 파일이 함께 있으므로, 배포 디렉터리는 `build_public.sh`가 만드는 `dist/`를 씁니다.

1. Cloudflare 대시보드 → Workers & Pages → Create → Pages → Connect to Git → `hamos-2/kblbot-landing` 선택
2. Framework preset `None`, Build command `sh build_public.sh`, Build output directory `dist`
3. Zero Trust Access는 걸지 않음(누구나 열람하는 공개 페이지)
4. Deploy 후 `https://kblbot-kr.pages.dev/` 확인, 이후 `robots.txt`·`sitemap.xml`·`llms.txt`·`assets/og.png` 200 확인
5. (선택) Search Console·네이버 서치어드바이저에 `sitemap.xml` 제출

### B. GitHub Pages (대체, 대시보드 클릭 없이 CLI로 가능)

URL이 `https://hamos-2.github.io/kblbot-landing/`(하위 경로)가 되므로 기준 URL을 위처럼 바꿔야 합니다.

```bash
# 1) 공개 저장소 생성 후 푸시 (index.html·robots.txt·sitemap.xml·llms.txt·assets/)
gh repo create hamos-2/kblbot-landing --public --source=. --push
# 2) Pages 활성화(main 브랜치 루트)
gh api -X POST repos/hamos-2/kblbot-landing/pages \
  -f "source[branch]=main" -f "source[path]=/"
```

`hamos-2.github.io` 루트는 아직 아무것도 게시되지 않아(404) 하위 경로 충돌은 없습니다.

## 사실 근거

- 기능: `hamos-2/DJ-KBL-bot` README(오늘 경기·`#KT vs LG` 검색·실시간 스코어)와 카카오 채널 소개 문구
  (`톡으로 우리팀 실시간 스코어·일정·승부예측까지! KBL 만능챗봇`) 기준
- 카카오 채널: `https://pf.kakao.com/_pxgeWX` (200, 채널명 `KBL봇`)
- 순위·뉴스·주요장면·응원하기 투표는 작업 지시서에 확정된 기능으로 기재
- 화면 속 경기·스코어는 전부 예시이며, 입력→결과 표의 예시 문구도 실제 경기 결과가 아님
