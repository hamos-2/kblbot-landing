#!/bin/sh
# Cloudflare Pages 빌드용: 배포 대상 정적 파일만 dist/ 로 추린다.
# (tools/, designs/, preview_*.png, README.md, assets/og-source.html 등 개발·검수 파일 제외)
set -e
rm -rf dist
mkdir -p dist/assets
cp index.html 404.html robots.txt sitemap.xml llms.txt dist/
cp assets/favicon.svg assets/og.png dist/assets/
echo "build_public.sh: dist/ $(find dist -type f | wc -l) files"
find dist -type f | sort
