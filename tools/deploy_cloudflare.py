#!/usr/bin/env python3
"""Cloudflare Pages 직접 업로드 배포 스크립트 (wrangler 없이 API만 사용).

사용:
    CLOUDFLARE_API_TOKEN=... python3 tools/deploy_cloudflare.py [--project kblbot-kr] [--dir dist]

동작:
 1) 계정 ID 조회
 2) Pages 프로젝트 생성(없을 때만) — production_branch=main
 3) dist/ 파일 해시(BLAKE3(base64 + 확장자) 앞 32자) 계산
 4) upload-token 발급 → check-missing → assets/upload
 5) deployments 생성(manifest) → 배포 상태 폴링
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
import time
from pathlib import Path

import requests
from blake3 import blake3

API = "https://api.cloudflare.com/client/v4"


def headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def cf(method: str, path: str, token: str, **kw) -> dict:
    r = requests.request(method, API + path, headers=headers(token), timeout=120, **kw)
    try:
        body = r.json()
    except ValueError:
        body = {"success": False, "errors": [{"message": r.text[:300]}]}
    if not r.ok or not body.get("success"):
        raise RuntimeError(f"{method} {path} -> HTTP {r.status_code}: {json.dumps(body.get('errors'), ensure_ascii=False)[:800]}")
    return body


def file_hash(path: Path) -> str:
    contents = path.read_bytes()
    return blake3(base64.b64encode(contents) + path.suffix.lstrip(".").encode()).hexdigest()[:32]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="kblbot-kr")
    ap.add_argument("--dir", default="dist")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--commit-message", default="KBL봇 랜딩 페이지 배포")
    args = ap.parse_args()

    token = os.environ["CLOUDFLARE_API_TOKEN"]
    root = Path(args.dir).resolve()
    files = sorted(p for p in root.rglob("*") if p.is_file())
    if not files:
        print(f"배포할 파일이 없습니다: {root}", file=sys.stderr)
        return 1

    accounts = cf("GET", "/accounts", token)["result"]
    if not accounts:
        print("토큰으로 접근 가능한 계정이 없습니다.", file=sys.stderr)
        return 1
    account_id = accounts[0]["id"]
    print(f"계정: {accounts[0].get('name')} ({account_id})")

    # 프로젝트 생성(이미 있으면 그대로 사용)
    try:
        project = cf("POST", f"/accounts/{account_id}/pages/projects", token,
                     json={"name": args.project, "production_branch": args.branch})["result"]
        print(f"프로젝트 생성: {project['name']}")
    except RuntimeError as e:
        msg = str(e)
        if "already exists" in msg.lower() or "8000007" in msg or "duplicate" in msg.lower():
            project = cf("GET", f"/accounts/{account_id}/pages/projects/{args.project}", token)["result"]
            print(f"기존 프로젝트 사용: {project['name']}")
        else:
            raise

    # Pages 매니페스트 키는 선행 슬래시를 포함해야 라우팅된다 (예: "/index.html")
    manifest = {"/" + str(p.relative_to(root)).replace(os.sep, "/"): file_hash(p) for p in files}
    print(f"파일 {len(manifest)}개 해시 계산 완료")

    jwt = cf("GET", f"/accounts/{account_id}/pages/projects/{args.project}/upload-token", token)["result"]["jwt"]

    def bucket_call(path: str, payload: dict) -> dict:
        r = requests.post(API + path, headers={"Authorization": f"Bearer {jwt}", "Content-Type": "application/json"},
                          data=json.dumps(payload), timeout=120)
        body = r.json()
        if not r.ok or not body.get("success"):
            raise RuntimeError(f"{path} -> HTTP {r.status_code}: {json.dumps(body.get('errors'), ensure_ascii=False)[:800]}")
        return body

    hashes = list(manifest.values())
    missing = bucket_call("/pages/assets/check-missing", {"hashes": hashes})["result"]
    print(f"업로드 필요: {len(missing)}/{len(hashes)}")

    payload = []
    by_hash = {file_hash(p): p for p in files}
    for h in missing:
        p = by_hash[h]
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        payload.append({
            "key": h,
            "value": base64.b64encode(p.read_bytes()).decode(),
            "metadata": {"contentType": ctype},
            "base64": True,
        })
    if payload:
        bucket_call("/pages/assets/upload", payload)
        print(f"에셋 업로드 완료: {len(payload)}개")

    # 반드시 multipart/form-data 로 보내야 한다(files=(None, value) 는 파일이 아닌 폼 필드)
    form = {
        "manifest": (None, json.dumps(manifest)),
        "branch": (None, args.branch),
        "commit_message": (None, args.commit_message),
        "commit_dirty": (None, "false"),
    }
    r = requests.post(
        f"{API}/accounts/{account_id}/pages/projects/{args.project}/deployments",
        headers=headers(token),
        files=form,
        timeout=180,
    )
    body = r.json()
    if not r.ok or not body.get("success"):
        raise RuntimeError(f"deployment 생성 실패: HTTP {r.status_code}: {json.dumps(body.get('errors'), ensure_ascii=False)[:800]}")
    dep = body["result"]
    print(f"배포 생성: id={dep['id']} url={dep.get('url')}")

    dep_id = dep["id"]
    for attempt in range(20):
        time.sleep(min(2 ** attempt, 10))
        cur = cf("GET", f"/accounts/{account_id}/pages/projects/{args.project}/deployments/{dep_id}", token)["result"]
        stage = (cur.get("latest_stage") or {})
        print(f"  [{attempt + 1}] stage={stage.get('name')} status={stage.get('status')}")
        if stage.get("name") == "deploy" and stage.get("status") in ("success", "failure"):
            print(json.dumps({
                "deployment_id": cur["id"],
                "url": cur.get("url"),
                "aliases": cur.get("aliases"),
                "environment": cur.get("environment"),
                "project": args.project,
                "account_id": account_id,
                "stage": stage,
            }, ensure_ascii=False, indent=2))
            return 0 if stage.get("status") == "success" else 1

    print("배포 상태를 확인하지 못했습니다. 대시보드에서 확인이 필요합니다.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
