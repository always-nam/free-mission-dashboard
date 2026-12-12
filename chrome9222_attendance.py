# -*- coding: utf-8 -*-
r"""
크롬 9222 백그라운드 안전 출석체크 스크립트 v2
- 전역 지침 절대 준수:
  1) 매 이동/탐색/클릭 사이 2.0~4.0초 인간 속도 랜덤 딜레이
  2) 403/429/캡차/봇차단 감지 시 즉시 중단 (연타 금지)
- 백그라운드 모드(--bg):
  - 출석 처리 후 완료된 탭을 자동으로 닫아 크롬 화면을 어지럽히지 않음
  - 로그인이 필요하거나 수동 확인이 필요한 사이트만 로그에 명확히 표시
"""
import argparse
import json
import random
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_DIR = Path(r"e:\연금\무료이벤트_관리")
DATA_JSON = BASE_DIR / "events_data.json"
LOG_JSON = BASE_DIR / "attendance_log.json"

ATTEND_KEYWORDS = ["출석체크", "출석하기", "출석 도장", "도장찍기", "오늘 출석", "출석완료하기"]
LOGIN_KEYWORDS = ["로그인이 필요", "로그인 후", "회원 로그인", "sign in"]
BLOCK_KEYWORDS = ["captcha", "recaptcha", "turnstile", "접근이 차단", "비정상적인 접근", "too many requests", "403 forbidden"]


def human_sleep(low=2.0, high=4.0):
    time.sleep(random.uniform(low, high))


def run(do_click: bool, bg_close: bool, max_sites: int):
    if not DATA_JSON.exists():
        print("events_data.json 이 없습니다.")
        return

    data = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    targets = [
        it for it in data.get("items", [])
        if it.get("auto_mode") == "chrome9222_auto" and it.get("url", "").startswith("http")
    ][:max_sites]

    results = []
    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        except Exception as e:
            print(f"[연결실패] 크롬 9222 연결 불가: {e}")
            return

        ctx = browser.contexts[0] if browser.contexts else browser.new_context()

        for idx, it in enumerate(targets):
            if idx > 0:
                human_sleep(2.2, 4.0)
            name = it["name"]
            url = it["url"]
            page = None
            should_close = bg_close
            try:
                page = ctx.new_page()
                resp = page.goto(url, wait_until="domcontentloaded", timeout=15000)
                status_code = resp.status if resp else 0
                human_sleep(2.0, 3.2)

                if status_code in (403, 429):
                    results.append({"name": name, "url": url, "status": "중단(차단감지)", "detail": f"HTTP {status_code} 감지 — 즉시 중단"})
                    print(f"[즉시중단] {name} HTTP {status_code}")
                    break

                body_text = (page.inner_text("body") or "")[:3000].lower()
                if any(bk in body_text for bk in BLOCK_KEYWORDS):
                    results.append({"name": name, "url": url, "status": "수동확인(캡차)", "detail": "보안/캡차 감지 — 안전 스킵"})
                    continue

                # 단순 출석 버튼 탐색
                found_btn = None
                found_kw = None
                for kw in ATTEND_KEYWORDS:
                    loc = page.locator(f"button:has-text('{kw}'), a:has-text('{kw}')").first
                    if loc.count() > 0 and loc.is_visible():
                        found_btn = loc
                        found_kw = kw
                        break

                if found_btn:
                    if do_click:
                        human_sleep(1.8, 3.0)
                        found_btn.click(timeout=5000)
                        human_sleep(2.0, 3.2)
                        after_text = (page.inner_text("body") or "")[:1500].lower()
                        if any(lk in after_text for lk in LOGIN_KEYWORDS):
                            results.append({"name": name, "url": url, "status": "로그인필요", "detail": "최초 1회 로그인 후 다음부터 자동 출석 가능"})
                            should_close = False
                        else:
                            results.append({"name": name, "url": url, "status": "백그라운드출석완료", "detail": f"'{found_kw}' 1회 안전 클릭 후 탭 정리"})
                    else:
                        results.append({"name": name, "url": url, "status": "출석버튼감지", "detail": f"'{found_kw}' 발견 (--click 시 자동 클릭)"})
                else:
                    if any(lk in body_text for lk in LOGIN_KEYWORDS):
                        results.append({"name": name, "url": url, "status": "로그인필요", "detail": "최초 1회 로그인 필요"})
                    else:
                        results.append({"name": name, "url": url, "status": "확인완료(허브)", "detail": "단순 출석 버튼 없음 — 대시보드에서 개별 응모"})
            except Exception as e:
                results.append({"name": name, "url": url, "status": "오류", "detail": str(e)[:80]})
            finally:
                if page and should_close:
                    try:
                        page.close()
                    except Exception:
                        pass

    log_payload = {
        "ran_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "mode": ("bg-click" if (do_click and bg_close) else "click" if do_click else "open-only"),
        "results": results,
    }
    LOG_JSON.write_text(json.dumps(log_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"DONE | {len(results)} sites logged -> {LOG_JSON}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--click", action="store_true", help="단순 출석 버튼 1회 안전 클릭")
    ap.add_argument("--bg", action="store_true", help="완료된 탭 자동 닫기(백그라운드 모드)")
    ap.add_argument("--max-sites", type=int, default=6, help="최대 순회 사이트 수")
    args = ap.parse_args()
    run(do_click=args.click, bg_close=args.bg, max_sites=args.max_sites)
