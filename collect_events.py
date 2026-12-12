# -*- coding: utf-8 -*-
r"""
남대표님 무료 이벤트 마스터 DB 누적 수집기 v2
- 다다익선 누적 모드: 기존 수집된 유효 이벤트를 유지하며 신규 이벤트를 계속 추가(NEW 표시)
- 모든 항목에 예상 소요시간(est_min), 예상 기대이익(est_krw, est_label), 가입 필요 여부(signup),
  이벤트 성격(guide_type) 메타데이터 포함
- 전역 지침 준수: 외부 요청 간 2.0~3.5초 인간 속도 딜레이, 403/429 즉시 중단
"""
import csv
import json
import random
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import requests
from collect_high_value import collect_high_value, generate_idea_drafts

BASE_DIR = Path(r"e:\연금\무료이벤트_관리")
BASE_DIR.mkdir(parents=True, exist_ok=True)
DATA_JSON = BASE_DIR / "events_data.json"
CSV_PATH = BASE_DIR / "무료이벤트_목록.csv"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
}

# signup: "owned"(보유계정) | "required"(가입필요) | "none"(비회원/가입불필요)
# guide_type: "finance_app" | "web_attend" | "hub_raffle" | "sns_comment" | "survey" | "review_trial" | "walk_app"
# 실질 연금형 고효율 선별 (하루 종일 흔들어 100원 버는 저효율 만보기·10원 노가다 제외)
CORE_ITEMS = [
    # === 트랙1: 초고효율 현금 (좌담회·UX테스트·고단가 설문 — 건당 3,000원~15만원) ===
    {"id": "w_albadanji", "platform": "웹(PC)", "track": "트랙1: 현금화·금융", "cat": "좌담회(현금)", "name": "알바단지 (소비자 좌담회·맛 테스트 — 건당 3~15만원)", "method": "비대면/대면 1~2시간 좌담회 신청", "reward": "현금 3~15만원 즉시지급", "cycle": "매일신규", "auto_mode": "semi_auto", "priority_today": True, "signup": "required", "est_min": 3, "est_krw": 15000, "est_label": "선정 시 3~15만원 (기대 1.5만원)", "guide_type": "survey", "url": "https://albadanji.com", "note": "시급 효율 최강 · 월 2~3건만 돼도 15~30만원"},
    {"id": "w_embrain", "platform": "웹(PC)", "track": "트랙1: 현금화·금융", "cat": "좌담회/설문", "name": "엠브레인 패널파워 (고액 좌담회·온라인 설문)", "method": "좌담회 신청 + 고단가 설문", "reward": "현금 3~10만원 / 설문 1~3천원", "cycle": "수시", "auto_mode": "semi_auto", "priority_today": True, "signup": "required", "est_min": 5, "est_krw": 8000, "est_label": "좌담회 3~10만 / 설문 1~3천원", "guide_type": "survey", "url": "https://search.naver.com/search.naver?query=엠브레인+패널파워", "note": "국내 최대 리서치 · 좌담회 물량 최다"},
    {"id": "w_invight", "platform": "웹(PC)", "track": "트랙1: 현금화·금융", "cat": "UX테스트/설문", "name": "인바이트 (고단가 설문·사용성 테스트·미스터리쇼퍼)", "method": "사용성 테스트·고단가 리서치", "reward": "건당 3,000원~5만원 (네이버페이)", "cycle": "수시", "auto_mode": "semi_auto", "priority_today": True, "signup": "required", "est_min": 5, "est_krw": 5000, "est_label": "건당 3,000원~5만원", "guide_type": "survey", "url": "https://search.naver.com/search.naver?query=인바이트+설문", "note": "네이버페이 1:1 교환 · 단가 최상"},
    {"id": "w_hrc", "platform": "웹(PC)", "track": "트랙1: 현금화·금융", "cat": "여론조사(현금)", "name": "한국리서치 마스터샘플 (카톡 고단가 설문·좌담회)", "method": "카톡 알림톡 오면 바로 응답", "reward": "100% 현금 계좌입금", "cycle": "수시", "auto_mode": "semi_auto", "priority_today": True, "signup": "required", "est_min": 5, "est_krw": 3000, "est_label": "건당 1,500~5,000원 현금", "guide_type": "survey", "url": "https://search.naver.com/search.naver?query=한국리서치+마스터샘플", "note": "공신력 높고 현금 정산 빠름"},
    {"id": "w_surveylink", "platform": "웹(PC)", "track": "트랙1: 현금화·금융", "cat": "좌담회/시사회", "name": "서베이링크 (좌담회·영화 시사회·체험단)", "method": "좌담회·시사회 패널 신청", "reward": "현금/네이버페이/무료시사회", "cycle": "수시", "auto_mode": "semi_auto", "priority_today": False, "signup": "required", "est_min": 4, "est_krw": 3000, "est_label": "좌담회·시사회 체감 3천~5만원", "guide_type": "survey", "url": "https://search.naver.com/search.naver?query=서베이링크", "note": "시사회·좌담회 연계"},
    {"id": "m_skt", "platform": "모바일(앱)", "track": "트랙1: 현금화·금융", "cat": "SKT 보유혜택", "name": "SKT T멤버십 · 에이닷 (매주 T day 무료·반값 쿠폰)", "method": "T day 선착순 쿠폰 다운로드", "reward": "식음료·배달·편의점 3천~1만원 할인", "cycle": "매주", "auto_mode": "manual_app", "priority_today": True, "signup": "owned", "est_min": 2, "est_krw": 5000, "est_label": "회당 실이득 3,000~10,000원", "guide_type": "finance_app", "url": "", "note": "보유 통신사 · 10원 출석 대신 T day만 챙겨도 월 2~4만원"},
    {"id": "m_ibk", "platform": "모바일(앱)", "track": "트랙1: 현금화·금융", "cat": "IBK 보유혜택", "name": "IBK i-ONE Bank (고금리 특판·연말 경품 이벤트)", "method": "이벤트 탭 특판·경품 응모", "reward": "우대금리/상품권 추첨", "cycle": "수시/시즌", "auto_mode": "manual_app", "priority_today": True, "signup": "owned", "est_min": 2, "est_krw": 3000, "est_label": "특판·경품 체감 3,000원+", "guide_type": "finance_app", "url": "", "note": "보유 은행 · 고금리·시즌 상품권만 공략"},
    {"id": "m_hyundai", "platform": "모바일(앱)", "track": "트랙1: 현금화·금융", "cat": "현대 보유혜택", "name": "현대카드 앱 / M몰 (100원 럭키드로우·캐시백)", "method": "M몰 럭키드로우·이벤트 응모", "reward": "고가 경품/캐시백", "cycle": "수시", "auto_mode": "manual_app", "priority_today": True, "signup": "owned", "est_min": 2, "est_krw": 2000, "est_label": "고가 래플 기대값 2,000원+", "guide_type": "finance_app", "url": "https://www.hyundaicard.com", "note": "보유 카드 · 럭키드로우 위주"},
    {"id": "m_kbank", "platform": "모바일(앱)", "track": "트랙1: 현금화·금융", "cat": "케이뱅크 보유", "name": "케이뱅크 (시즌 현금상자·체크인 캐시백 최대 5천원)", "method": "이벤트 탭 현금 미션·캐시백", "reward": "현금/캐시백 최대 5,000원+", "cycle": "매월/시즌", "auto_mode": "manual_app", "priority_today": True, "signup": "owned", "est_min": 2, "est_krw": 2000, "est_label": "월 최대 5,000원+ 캐시백", "guide_type": "finance_app", "url": "", "note": "보유 은행 · 고액 시즌 이벤트 중심"},
    {"id": "m_monimo", "platform": "모바일(앱)", "track": "트랙1: 현금화·금융", "cat": "삼성 보유", "name": "삼성 모니모 (월간 스페셜 젤리·고액 미션)", "method": "이달의 미션·개근 스페셜 젤리", "reward": "현금 100% 계좌출금", "cycle": "매일/매월", "auto_mode": "manual_app", "priority_today": False, "signup": "owned", "est_min": 1, "est_krw": 500, "est_label": "월 합산 약 3,000~10,000원", "guide_type": "finance_app", "url": "", "note": "스페셜 젤리 위주로 10초 컷"},
    {"id": "m_toss", "platform": "모바일(앱)", "track": "트랙1: 현금화·금융", "cat": "토스 보유", "name": "토스 (브랜드 캐시백·고액 이벤트·행운복권)", "method": "혜택 탭 고액 캐시백·이벤트만 선별", "reward": "현금 즉시 계좌출금", "cycle": "수시", "auto_mode": "manual_app", "priority_today": False, "signup": "owned", "est_min": 1, "est_krw": 500, "est_label": "고액 미션 선별 시 월 5천~2만원", "guide_type": "finance_app", "url": "", "note": "10원 클릭 스킵, 고액 캐시백만"},
    {"id": "m_kakaopay", "platform": "모바일(앱)", "track": "트랙1: 현금화·금융", "cat": "카카오페이 보유", "name": "카카오페이 (대형 페스티벌 쿠폰·고액 미션)", "method": "혜택 탭 브랜드 할인·이벤트", "reward": "카카오페이포인트·쿠폰", "cycle": "수시", "auto_mode": "manual_app", "priority_today": False, "signup": "owned", "est_min": 1, "est_krw": 500, "est_label": "시즌 쿠폰 체감 2,000원+", "guide_type": "finance_app", "url": "", "note": "대형 프로모션 위주"},
    {"id": "m_shinhan", "platform": "모바일(앱)", "track": "트랙1: 현금화·금융", "cat": "신한 보유", "name": "신한 슈퍼SOL · SOL페이 (카드 캐시백·고액 이벤트)", "method": "이벤트 탭 캐시백·경품 응모", "reward": "마이신한포인트/캐시백", "cycle": "수시", "auto_mode": "manual_app", "priority_today": False, "signup": "owned", "est_min": 1, "est_krw": 500, "est_label": "이벤트·캐시백 월 5천원+", "guide_type": "finance_app", "url": "", "note": "보유 카드 · 큰 이벤트 위주"},

    # === 트랙3: 생활비 직접 방어 연금 (블로그·인스타 무료 체험단·협찬 — 건당 2~10만원 상당) ===
    {"id": "w_repick", "platform": "웹(PC)", "track": "트랙3: 고단가설문·체험단", "cat": "체험단통합", "name": "리픽 REPICK (전국 무료 체험단 통합 검색)", "method": "블로그·인스타 배송/맛집 체험단 신청", "reward": "무료 식사·생필품 2~10만원 상당", "cycle": "매일신규", "auto_mode": "semi_auto", "priority_today": True, "signup": "none", "est_min": 5, "est_krw": 10000, "est_label": "선정 시 2~10만원 (월 20~50만 방어)", "guide_type": "review_trial", "url": "https://tryrepick.com", "note": "블로그+인스타 보유로 최강 생활비 연금"},
    {"id": "w_revu", "platform": "웹(PC)", "track": "트랙3: 고단가설문·체험단", "cat": "대형체험단", "name": "레뷰 (국내 최대 무료 제품·맛집 체험단)", "method": "배송형 제품·방문형 식사권 신청", "reward": "무료 제품·식사권 3~10만원", "cycle": "매일신규", "auto_mode": "semi_auto", "priority_today": True, "signup": "required", "est_min": 5, "est_krw": 10000, "est_label": "선정 시 3~10만원 상당", "guide_type": "review_trial", "url": "https://search.naver.com/search.naver?query=레뷰+체험단", "note": "캠페인 수 최다"},
    {"id": "w_popomon", "platform": "웹(PC)", "track": "트랙3: 고단가설문·체험단", "cat": "인스타협찬", "name": "포포몬 / 태그바이 (인스타·릴스 협찬·원고료)", "method": "인스타 계정 연동 후 제품 협찬 신청", "reward": "무료 제품 + 원고료 3~10만원", "cycle": "매일신규", "auto_mode": "semi_auto", "priority_today": True, "signup": "required", "est_min": 5, "est_krw": 12000, "est_label": "선정 시 3~10만원 (현금 원고료 포함)", "guide_type": "review_trial", "url": "https://popomon.com", "note": "인스타 보유자 핵심 수익원"},
    {"id": "w_dinner", "platform": "웹(PC)", "track": "트랙3: 고단가설문·체험단", "cat": "맛집/제품", "name": "디너의여왕 (레스토랑·뷰티·제품 무료 체험)", "method": "선정 확률 높은 캠페인 우선 신청", "reward": "무료 식사·제품 3~8만원", "cycle": "매일신규", "auto_mode": "semi_auto", "priority_today": False, "signup": "required", "est_min": 4, "est_krw": 8000, "est_label": "선정 시 3~8만원 상당", "guide_type": "review_trial", "url": "https://search.naver.com/search.naver?query=디너의여왕", "note": "초보자도 당첨 가이드 제공"},
    {"id": "w_gangnam", "platform": "웹(PC)", "track": "트랙3: 고단가설문·체험단", "cat": "맛집/뷰티", "name": "강남맛집 (수도권 맛집·뷰티 무료 방문)", "method": "블로그 방문형 체험단 신청", "reward": "무료 식사·이용권 3~6만원", "cycle": "매일신규", "auto_mode": "semi_auto", "priority_today": False, "signup": "required", "est_min": 4, "est_krw": 8000, "est_label": "선정 시 3~6만원 식사권", "guide_type": "review_trial", "url": "https://search.naver.com/search.naver?query=강남맛집+체험단", "note": "식비 방어 최강"},
    {"id": "w_reviewnote", "platform": "웹(PC)", "track": "트랙3: 고단가설문·체험단", "cat": "배송체험단", "name": "리뷰노트 (집으로 받는 무료 생필품·뷰티)", "method": "배송형 무료 제품 신청", "reward": "무료 제품 2~5만원", "cycle": "매일신규", "auto_mode": "semi_auto", "priority_today": False, "signup": "required", "est_min": 3, "est_krw": 6000, "est_label": "선정 시 2~5만원 생필품", "guide_type": "review_trial", "url": "https://search.naver.com/search.naver?query=리뷰노트+체험단", "note": "외출 없이 집으로 배송"},
    {"id": "w_4blog", "platform": "웹(PC)", "track": "트랙3: 고단가설문·체험단", "cat": "초보체험단", "name": "포블로그 / 미블 (경쟁률 낮은 알짜 체험단)", "method": "중소 브랜드 배송/방문형 신청", "reward": "무료 제품·식사권 2~5만원", "cycle": "매일신규", "auto_mode": "semi_auto", "priority_today": False, "signup": "required", "est_min": 4, "est_krw": 7000, "est_label": "선정률 높음 · 2~5만원 상당", "guide_type": "review_trial", "url": "https://search.naver.com/search.naver?query=포블로그+체험단", "note": "초기 포트폴리오 쌓기 최적"},

    # === 트랙2: 고액 경품 허브 + 크롬 9222 백그라운드 자동 출석 ===
    {"id": "w_eventhouse", "platform": "웹(PC)", "track": "트랙2: 허브·웹출석", "cat": "고액경품허브", "name": "이벤트하우스 (당첨자 100명+ / 고액 경품 필터)", "method": "당첨확률 높은 경품만 골라 1분 응모", "reward": "상품권·가전·치킨·커피", "cycle": "매일신규", "auto_mode": "semi_auto", "priority_today": True, "signup": "none", "est_min": 5, "est_krw": 2000, "est_label": "10건 응모 기대값 약 2,000원+", "guide_type": "hub_raffle", "url": "https://eventhouse.kr", "note": "목록 보기 가입 불필요 · 매일 자동 수집"},
    {"id": "w_jupjup", "platform": "웹(PC)", "track": "트랙2: 허브·웹출석", "cat": "초간편경품", "name": "줍줍 (클릭 3번 공짜 경품 모음)", "method": "초간편 무료 추첨 집중 응모", "reward": "기프티콘·상품권·경품", "cycle": "매일신규", "auto_mode": "semi_auto", "priority_today": True, "signup": "none", "est_min": 3, "est_krw": 1500, "est_label": "간편 응모 기대값 약 1,500원+", "guide_type": "hub_raffle", "url": "https://jupjup.app", "note": "목록 보기 가입 불필요"},
    {"id": "w_moapick", "platform": "웹(PC)", "track": "트랙2: 허브·웹출석", "cat": "공공/지자체", "name": "모아픽 (공공기관·지자체 설문/퀴즈 경품)", "method": "경쟁률 낮은 공공·지자체 경품 응모", "reward": "상품권·기프티콘(당첨률 상)", "cycle": "매일신규", "auto_mode": "semi_auto", "priority_today": True, "signup": "none", "est_min": 4, "est_krw": 2000, "est_label": "공공기관 당첨률 높음 · 기대 2,000원", "guide_type": "hub_raffle", "url": "https://moapick24.com", "note": "비회원 네이버폼 참여 다수"},
    {"id": "w_gyeongsalsa", "platform": "웹(PC)", "track": "트랙2: 허브·웹출석", "cat": "경품커뮤니티", "name": "다음카페 경살사 (회원 실시간 알짜 경품)", "method": "당첨자 많은 고액 이벤트 실시간 응모", "reward": "백화점상품권·가전·기프티콘", "cycle": "실시간", "auto_mode": "semi_auto", "priority_today": True, "signup": "required", "est_min": 5, "est_krw": 2500, "est_label": "알짜 선별 기대값 약 2,500원+", "guide_type": "hub_raffle", "url": "https://search.naver.com/search.naver?query=다음카페+경살사", "note": "국내 최대 경품 정보 카페"},
    {"id": "w_namhae_dec", "platform": "웹(PC)", "track": "트랙2: 허브·웹출석", "cat": "12월고효율SNS", "name": "남해군 보물초 시금치 축제 SNS 댓글 (~12/17)", "method": "인스타/블로그 30초 댓글 참여", "reward": "모바일 상품권 1만원 (100명)", "cycle": "~12/17", "auto_mode": "semi_auto", "priority_today": True, "signup": "owned", "est_min": 1, "est_krw": 1000, "est_label": "100명 추첨 · 1분 기대값 1,000원", "guide_type": "sns_comment", "url": "https://search.naver.com/search.naver?query=남해군+남해보물초+시금치+축제+SNS+이벤트", "note": "지자체 이벤트는 당첨률 높음"},
    {"id": "w_philippine_dec", "platform": "웹(PC)", "track": "트랙2: 허브·웹출석", "cat": "12월대박경품", "name": "필리핀항공 인스타 'Tag & Go' 항공권 (~1/10)", "method": "팔로우·친구태그·프로필폼 인증", "reward": "마닐라 왕복 항공권 2매", "cycle": "~01/10", "auto_mode": "semi_auto", "priority_today": True, "signup": "owned", "est_min": 2, "est_krw": 2000, "est_label": "대형 경품 · 기대값 약 2,000원", "guide_type": "sns_comment", "url": "https://search.naver.com/search.naver?query=필리핀항공+인스타그램+Tag+Go+이벤트", "note": "한 방이 큰 항공권 경품"},
    {"id": "w_kiwi", "platform": "웹(PC)", "track": "트랙2: 허브·웹출석", "cat": "9222자동출석", "name": "키위서베이 (크롬 9222 백그라운드 출석 + 설문)", "method": "PC 9222 백그라운드 출석 자동화", "reward": "현금/상품권 (개근 보너스)", "cycle": "매일", "auto_mode": "chrome9222_auto", "priority_today": False, "signup": "required", "est_min": 0, "est_krw": 100, "est_label": "자동화 0분 · 월 개근 보너스", "guide_type": "web_attend", "url": "https://kiwisurvey.kr", "note": "손 안 대고 백그라운드 자동화 대상"},
    {"id": "w_rafflepan", "platform": "웹(PC)", "track": "트랙2: 허브·웹출석", "cat": "9222자동+래플", "name": "래플판 (9222 백그라운드 출석 + 고액 래플)", "method": "웹 출석 자동 + SNS 경품 응모", "reward": "네이버페이/기프티콘/한정판", "cycle": "매일신규", "auto_mode": "chrome9222_auto", "priority_today": False, "signup": "required", "est_min": 1, "est_krw": 500, "est_label": "출석+래플 기대값 500원+", "guide_type": "web_attend", "url": "https://rafflepan.com", "note": "매일 신규 경품 자동 수집 소스"},
    {"id": "w_naverpay", "platform": "웹(PC)", "track": "트랙2: 허브·웹출석", "cat": "9222자동+혜택", "name": "네이버페이 혜택 (9222 로그인 세션 혜택)", "method": "고액 적립·스탬프 이벤트만 선별", "reward": "네이버페이 포인트", "cycle": "매일", "auto_mode": "chrome9222_auto", "priority_today": False, "signup": "owned", "est_min": 1, "est_krw": 300, "est_label": "선별 적립 약 300원+", "guide_type": "web_attend", "url": "https://new-m.pay.naver.com/benefit", "note": "네이버 로그인 유지 시 즉시 적립"},
    {"id": "w_eventskr", "platform": "웹(PC)", "track": "트랙2: 허브·웹출석", "cat": "경품허브", "name": "이벤트코리아 (기업·SNS 대형 프로모션)", "method": "기업 이벤트 필터 응모", "reward": "기프티콘·상품권·가전", "cycle": "매일신규", "auto_mode": "semi_auto", "priority_today": False, "signup": "none", "est_min": 4, "est_krw": 1000, "est_label": "기대값 약 1,000원", "guide_type": "hub_raffle", "url": "https://www.events.kr", "note": "매일 자동 수집 소스"},
    {"id": "w_contest", "platform": "웹(PC)", "track": "트랙2: 허브·웹출석", "cat": "공모전/네이밍", "name": "콘테스트코리아 (초간단 네이밍·슬로건 공모전)", "method": "1줄 슬로건·이름 짓기 응모", "reward": "상금 10만~300만원", "cycle": "수시신규", "auto_mode": "semi_auto", "priority_today": True, "signup": "none", "est_min": 5, "est_krw": 5000, "est_label": "AI로 아이디어 작성 · 당첨 시 수십만원", "guide_type": "hub_raffle", "url": "https://www.contestkorea.com", "note": "AI 참모와 함께 슬로건 10개 내면 초고효율!"},
    {"id": "w_panelnow", "platform": "웹(PC)", "track": "트랙1: 현금화·금융", "cat": "설문(소액출금)", "name": "패널나우 (빠른 현금 설문 · 2천원 즉시 출금)", "method": "단기 설문 참여", "reward": "현금(수수료 무료 계좌출금)", "cycle": "수시", "auto_mode": "semi_auto", "priority_today": False, "signup": "required", "est_min": 3, "est_krw": 1000, "est_label": "건당 500~2,000원 현금", "guide_type": "survey", "url": "https://search.naver.com/search.naver?query=패널나우", "note": "현금화 속도 최상"},

    # === 트랙4: 선택형 생활비 방어 (필요할 때만 챙기는 실속 앱) ===
    {"id": "m_hpoint", "platform": "모바일(앱)", "track": "트랙4: 만보기·생활방어", "cat": "현대백화점", "name": "H.Point (현대 계열 쇼핑 전 포인트·쿠폰)", "method": "쿠폰·고액 이벤트 위주", "reward": "H포인트(현금처럼 사용)", "cycle": "수시", "auto_mode": "manual_app", "priority_today": False, "signup": "owned", "est_min": 1, "est_krw": 300, "est_label": "월 체감 3,000~10,000원", "guide_type": "walk_app", "url": "", "note": "현대카드/백화점 연동"},
    {"id": "m_9988", "platform": "모바일(앱)", "track": "트랙4: 만보기·생활방어", "cat": "지자체연금", "name": "손목닥터 9988 (서울 대상 · 연 최대 10만원)", "method": "자동 걸음 연동 → 서울페이 전환", "reward": "서울페이 연 최대 10만원", "cycle": "자동연동", "auto_mode": "manual_app", "priority_today": False, "signup": "required", "est_min": 0, "est_krw": 300, "est_label": "연 최대 10만원 (서울시민/재직자)", "guide_type": "walk_app", "url": "", "note": "광고 노가다 없는 공공 건강 연금"},
    {"id": "m_dutyfree", "platform": "모바일(앱)", "track": "트랙4: 만보기·생활방어", "cat": "출국전필수", "name": "신세계·신라·현대면세점 앱 (출국 전 적립금)", "method": "해외출국 예정 월에 집중 적립", "reward": "면세점 적립금 수만원", "cycle": "출국전", "auto_mode": "manual_app", "priority_today": False, "signup": "required", "est_min": 2, "est_krw": 2000, "est_label": "출국 시 체감 2~10만원 절약", "guide_type": "walk_app", "url": "", "note": "평소엔 스킵, 출국 2주 전 집중 공략"},
]


def classify_live_event(title: str):
    """제목 기반 자동 추정: 이벤트 성격, 가입여부, 예상시간, 기대이익"""
    t = title.lower()
    if any(k in t for k in ["인스타", "댓글", "팔로우", "태그", "블로그", "sns", "공유"]):
        return "sns_comment", "owned", 2, 500, "SNS 추첨 기대값 약 500원"
    if any(k in t for k in ["출석", "출첵", "룰렛"]):
        return "web_attend", "required", 1, 100, "출석 적립/추첨 약 100원"
    if any(k in t for k in ["설문", "만족도", "조사", "퀴즈"]):
        return "survey", "none", 3, 700, "비회원 설문·퀴즈 기대값 약 700원"
    if any(k in t for k in ["체험단", "샘플", "시사회"]):
        return "review_trial", "required", 4, 2500, "선정 시 1~3만원 (기대 2,500원)"
    return "hub_raffle", "none", 2, 400, "무료 추첨 기대값 약 400원"


def safe_scrape_hubs(existing_urls: set, existing_titles: set):
    targets = [
        {"source": "이벤트하우스", "url": "https://eventhouse.kr/", "platform": "웹(PC)"},
        {"source": "줍줍", "url": "https://jupjup.app/", "platform": "웹(PC)"},
        {"source": "모아픽", "url": "https://moapick24.com/", "platform": "웹(PC)"},
        {"source": "이벤트코리아", "url": "https://www.events.kr/", "platform": "웹(PC)"},
        {"source": "래플판", "url": "https://rafflepan.com/", "platform": "웹(PC)"},
    ]
    new_events = []
    logs = []
    now_str = datetime.now().strftime("%m/%d %H:%M")

    for idx, t in enumerate(targets):
        if idx > 0:
            time.sleep(random.uniform(2.0, 3.5))
        try:
            resp = requests.get(t["url"], headers=HEADERS, timeout=10)
            if resp.status_code in (403, 429):
                logs.append(f"[중단] {t['source']} HTTP {resp.status_code} (차단 방지 즉시 스킵)")
                continue
            if resp.status_code != 200:
                logs.append(f"[스킵] {t['source']} HTTP {resp.status_code}")
                continue

            matches = re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', resp.text, re.S | re.I)
            added = 0
            for href, raw_text in matches:
                text = re.sub(r"<[^>]+>", " ", raw_text)
                text = re.sub(r"\s+", " ", text).strip()
                if len(text) < 10 or len(text) > 90:
                    continue
                if any(bad in text for bad in ["로그인", "회원가입", "개인정보", "이용약관", "공지사항", "문의하기", "Copyright", "전체보기"]):
                    continue
                if not any(k in text for k in ["이벤트", "경품", "증정", "추첨", "기프티콘", "스타벅스", "커피", "상품권", "퀴즈", "출석", "응모", "무료", "할인", "쿠폰", "설문", "치킨", "네이버페이", "래플"]):
                    continue
                full_url = urljoin(t["url"], href)
                if not full_url.startswith("http"):
                    continue
                if full_url in existing_urls or text in existing_titles:
                    continue

                gtype, signup, emin, ekrw, elabel = classify_live_event(text)
                existing_urls.add(full_url)
                existing_titles.add(text)
                new_events.append({
                    "id": f"live_{int(time.time())}_{len(new_events)+1}",
                    "platform": t["platform"],
                    "track": "트랙2: 허브·웹출석",
                    "cat": f"실시간({t['source']})",
                    "name": text,
                    "method": "허브 바로가기 후 무료 응모",
                    "reward": "경품/기프티콘(상세확인)",
                    "cycle": "신규수집",
                    "auto_mode": "semi_auto",
                    "priority_today": True,
                    "signup": signup,
                    "est_min": emin,
                    "est_krw": ekrw,
                    "est_label": elabel,
                    "guide_type": gtype,
                    "is_new": True,
                    "url": full_url,
                    "note": f"{now_str} 자동 누적",
                })
                added += 1
                if added >= 20:
                    break
            logs.append(f"[성공] {t['source']} → 신규 {added}건 누적")
        except Exception as e:
            logs.append(f"[오류] {t['source']} → {type(e).__name__}: {str(e)[:60]}")

    return new_events, logs


def main():
    # 기존 누적 live / hv 이벤트 불러오기 (다다익선 누적 유지)
    prev_live = []
    if DATA_JSON.exists():
        try:
            old_data = json.loads(DATA_JSON.read_text(encoding="utf-8"))
            for it in old_data.get("items", []):
                iid = str(it.get("id", ""))
                if iid.startswith("live_") or iid.startswith("hv_"):
                    if "est_min" not in it:
                        gtype, signup, emin, ekrw, elabel = classify_live_event(it.get("name", ""))
                        it.update({"guide_type": gtype, "signup": signup, "est_min": emin, "est_krw": ekrw, "est_label": elabel})
                    if it.get("guide_type") == "contest_idea" and not it.get("idea_drafts"):
                        it["idea_drafts"] = generate_idea_drafts(it.get("name", ""))
                    it["is_new"] = False
                    prev_live.append(it)
        except Exception:
            pass

    existing_urls = {it.get("url", "") for it in CORE_ITEMS + prev_live if it.get("url")}
    existing_titles = {it.get("name", "") for it in CORE_ITEMS + prev_live}

    # 1) 좌담회(현금) + 네이밍/슬로건 공모전 전용 수집 (최우선)
    new_hv, hv_logs = collect_high_value(existing_urls, existing_titles)
    # 2) 일반 경품 허브 수집
    new_live, scrape_logs = safe_scrape_hubs(existing_urls, existing_titles)

    merged_live = (new_hv + new_live + prev_live)[:180]
    all_items = CORE_ITEMS + merged_live
    scrape_logs = hv_logs + scrape_logs

    payload = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "profile": {
            "carrier": "SKT",
            "finance": ["현대카드", "신한", "삼성", "IBK기업은행", "케이뱅크", "토스", "카카오페이"],
            "sns": ["네이버 블로그", "인스타그램"],
        },
        "scrape_logs": scrape_logs,
        "items": all_items,
    }
    DATA_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["구분", "트랙", "카테고리", "이벤트명", "가입여부", "예상시간(분)", "예상기대이익(원)", "이익설명", "자동화", "URL", "비고"])
        for it in all_items:
            w.writerow([
                it["platform"], it["track"], it["cat"], it["name"], it.get("signup", ""),
                it.get("est_min", 2), it.get("est_krw", 0), it.get("est_label", ""),
                it["auto_mode"], it["url"], it["note"]
            ])

    web_cnt = sum(1 for x in all_items if x["platform"] == "웹(PC)")
    mob_cnt = sum(1 for x in all_items if x["platform"] == "모바일(앱)")
    print(f"DONE | total={len(all_items)} (web={web_cnt}, mob={mob_cnt}, new_live={len(new_live)}, total_live={len(merged_live)})")
    for line in scrape_logs:
        print(" ", line)


if __name__ == "__main__":
    main()
