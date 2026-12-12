# -*- coding: utf-8 -*-
r"""
남대표님 초고효율 전용 수집기 + 네이밍/슬로건 아이디어 초안 자동 생성기
1) 좌담회/FGI/맛테스트(현금 3~15만원) 전용 수집
2) 네이밍/슬로건/표어/한줄 아이디어 공모전(상금 10~300만원) 전용 수집
3) 수집된 공모전 제목에서 핵심 키워드를 뽑아 10개 맞춤 초안(idea_drafts) 자동 사전 생성
- 전역 지침 준수: 요청 간 2.0~3.5초 랜덤 딜레이, 403/429 시 즉시 스킵
"""
import random
import re
import time
from datetime import datetime
from urllib.parse import urljoin

import requests

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
}

CONTEST_TEXT_KEYWORDS = [
    "네이밍", "슬로건", "명칭", "표어", "캐치프레이즈", "아이디어",
    "한줄", "문구", "이름", "공모", "제안", "수기", "카피", "브랜드명",
]

FGI_KEYWORDS = [
    "좌담회", "fgi", "인터뷰", "맛테스트", "시음", "시식", "모니터",
    "설문", "비대면", "화상", "사례비", "리서치", "패널", "체험",
]


def extract_topic_keyword(title: str) -> str:
    """공모전 제목에서 핵심 주제어 추출"""
    cleaned = re.sub(r"\[[^\]]*\]|\([^\)]*\)", " ", title)
    cleaned = re.sub(r"(202\d년?|제\d+회|공모전|공모|이벤트|모집|접수|마감|슬로건|네이밍|명칭|표어|아이디어)", " ", cleaned)
    tokens = [w.strip() for w in re.split(r"[\s,·/|]+", cleaned) if len(w.strip()) >= 2]
    return " ".join(tokens[:2]) if tokens else "미래 혁신"


def generate_idea_drafts(title: str) -> list:
    """공모전 제목 기반 즉시 응모용 네이밍·슬로건 초안 10개 + 기획의도 생성"""
    kw = extract_topic_keyword(title)
    is_naming = any(k in title for k in ["네이밍", "명칭", "이름", "브랜드명"])
    if is_naming:
        return [
            f"① [직관형] {kw} ON (온) — 언제나 켜져 있고 모두에게 열려 있는 {kw}의 새로운 시작",
            f"② [신뢰형] {kw} 플러스(+) — 기존 가치에 미래와 공감을 더한 확장형 브랜드명",
            f"③ [감성형] 다온 {kw} — '좋은 모든 것이 다 온다'는 순우리말과 {kw}의 결합",
            f"④ [트렌드형] {kw} 링크(Link) — 사람과 지역·내일을 하나로 잇는 연결 플랫폼",
            f"⑤ [임팩트형] {kw} 픽(PICK) — 누구나 가장 먼저 선택하는 대표 {kw}",
            f"⑥ [미래형] 넥스트 {kw} — 다음 세대를 여는 혁신적 {kw} 비전",
            f"⑦ [친근형] 모두의 {kw} — 남녀노소 누구나 쉽게 누리는 열린 공간",
            f"⑧ [간결형] {kw} 톡(Talk) — 소통하고 공감하는 살아있는 브랜드",
            f"⑨ [가치형] 이음 {kw} — 어제와 내일, 나와 이웃을 따뜻하게 잇는 이름",
            f"⑩ [프리미엄형] 더({kw}) — 기본을 넘어 한 단계 높은 품격을 담은 네이밍",
        ]
    return [
        f"① [임팩트형] 오늘을 바꾸는 {kw}, 내일을 여는 우리의 약속!",
        f"② [공감형] 작은 실천이 만드는 큰 변화, 함께하는 {kw}",
        f"③ [리듬형] 더 가깝게, 더 새롭게, 모두의 {kw}!",
        f"④ [미래형] 상상이 현실이 되는 곳, 내일이 기대되는 {kw}",
        f"⑤ [신뢰형] 기본에 충실하게, 미래에 당당하게 — 믿음으로 잇는 {kw}",
        f"⑥ [감성형] 당신의 일상에 따뜻한 숨결을 더하다, {kw}",
        f"⑦ [참여형] 내가 만들고 우리가 누리는 행복한 {kw}",
        f"⑧ [간결형] 내일을 켜다, {kw}로 빛나다!",
        f"⑨ [가치형] 멈추지 않는 도전, 함께 자라는 {kw}의 내일",
        f"⑩ [선언형] 지금 여기서 시작되는 새로운 기준, {kw}!",
    ]


def collect_high_value(existing_urls: set, existing_titles: set):
    """좌담회(현금) + 네이밍/슬로건 공모전 전용 안전 수집"""
    sources = [
        {"name": "콘테스트코리아", "kind": "contest", "url": "https://www.contestkorea.com/sub/list.php?int_gbn=1&Txt_bcode=030510001"},
        {"name": "위비티(공모전)", "kind": "contest", "url": "https://www.wevity.com/?c=find&s=1&gub=1&cidx=20"},
        {"name": "알바단지(좌담회)", "kind": "fgi", "url": "https://albadanji.com/"},
    ]
    collected = []
    logs = []
    now_str = datetime.now().strftime("%m/%d %H:%M")

    for idx, src in enumerate(sources):
        if idx > 0:
            time.sleep(random.uniform(2.0, 3.5))
        try:
            resp = requests.get(src["url"], headers=HEADERS, timeout=10)
            if resp.status_code in (403, 429):
                logs.append(f"[중단] {src['name']} HTTP {resp.status_code} (차단 방지 즉시 스킵)")
                continue
            if resp.status_code != 200:
                logs.append(f"[스킵] {src['name']} HTTP {resp.status_code}")
                continue

            # 한글 인코딩 자동 보정
            if resp.encoding and resp.encoding.lower() == "iso-8859-1":
                resp.encoding = resp.apparent_encoding or "utf-8"

            matches = re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', resp.text, re.S | re.I)
            added = 0
            for href, raw_text in matches:
                text = re.sub(r"<[^>]+>", " ", raw_text)
                text = re.sub(r"\s+", " ", text).strip()
                if len(text) < 8 or len(text) > 95:
                    continue
                if any(b in text for b in ["로그인", "회원가입", "이용약관", "개인정보", "전체보기", "공지사항", "이전", "다음"]):
                    continue

                full_url = urljoin(src["url"], href)
                if not full_url.startswith("http"):
                    continue
                if full_url in existing_urls or text in existing_titles:
                    continue

                low = text.lower()
                if src["kind"] == "contest":
                    if not any(k in low for k in CONTEST_TEXT_KEYWORDS):
                        continue
                    existing_urls.add(full_url)
                    existing_titles.add(text)
                    collected.append({
                        "id": f"hv_c_{int(time.time())}_{len(collected)+1}",
                        "platform": "웹(PC)",
                        "track": "트랙2: 허브·웹출석",
                        "cat": f"네이밍/슬로건({src['name']})",
                        "name": text,
                        "method": "AI 초안 10선 중 선택 → 5분 응모",
                        "reward": "상금 10만~300만원 / 상품권",
                        "cycle": "신규공모",
                        "auto_mode": "semi_auto",
                        "priority_today": True,
                        "signup": "none",
                        "est_min": 5,
                        "est_krw": 10000,
                        "est_label": "AI 5분 응모 · 당첨 시 10만~300만",
                        "guide_type": "contest_idea",
                        "idea_drafts": generate_idea_drafts(text),
                        "is_new": True,
                        "url": full_url,
                        "note": f"{now_str} 전용수집 + AI초안 10개 생성",
                    })
                    added += 1
                else:
                    if not any(k in low for k in FGI_KEYWORDS):
                        continue
                    existing_urls.add(full_url)
                    existing_titles.add(text)
                    collected.append({
                        "id": f"hv_f_{int(time.time())}_{len(collected)+1}",
                        "platform": "웹(PC)",
                        "track": "트랙1: 현금화·금융",
                        "cat": f"좌담회전용({src['name']})",
                        "name": text,
                        "method": "비대면/대면 좌담회 신청 (현금 사례비)",
                        "reward": "현금 3~15만원",
                        "cycle": "신규좌담회",
                        "auto_mode": "semi_auto",
                        "priority_today": True,
                        "signup": "required",
                        "est_min": 3,
                        "est_krw": 15000,
                        "est_label": "선정 시 현금 3~15만원 (기대 1.5만)",
                        "guide_type": "survey",
                        "is_new": True,
                        "url": full_url,
                        "note": f"{now_str} 좌담회 전용수집",
                    })
                    added += 1

                if added >= 15:
                    break
            logs.append(f"[전용수집] {src['name']} → 신규 {added}건 확보")
        except Exception as e:
            logs.append(f"[오류] {src['name']} → {type(e).__name__}: {str(e)[:60]}")

    return collected, logs


if __name__ == "__main__":
    items, logs = collect_high_value(set(), set())
    print(f"TEST_HIGH_VALUE | count={len(items)}")
    for l in logs:
        print(" ", l)
    for it in items[:3]:
        print("  SAMPLE:", it["cat"], "|", it["name"])
