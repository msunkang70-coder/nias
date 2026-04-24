"""코스피200 야간선물 모니터링 — NIAS v2.0

KRX 자체운영 (2025.06~). 거래시간: 18:00 ~ 익일 06:00 (KST)
야간선물은 익일 코스피 방향의 강력한 선행 지표.

현재 구현 상태 (2026-04-23):
  - KIS Open API 연동은 **미구현**. `KIS_APP_KEY/SECRET`이 설정돼 있어도
    실제 호출은 하지 않고 fallback으로 넘어간다.
  - fallback은 yfinance `^KS200` (코스피200 지수) 종가 기반이다. 지수는
    야간 세션에 거래되지 않으므로, 18:00~06:00 사이에 읽으면 **당일
    15:30 정규장 종가**가 잡힌다. 즉 "야간 변동"이 아니라 "전일 대비"다.
  - 이 값을 실제 야간선물처럼 취급하면 잘못된 갭업/갭다운 알림이 나가므로
    ticker/name을 대리지표(Proxy)로 분리하고, 임계값 기반 CRITICAL/WARNING
    알림은 내보내지 않는다. 대시보드 참고용으로만 기록한다.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

from models.market_indicator import MarketIndicator, IndicatorCategory, ThresholdLevel
import config as cfg

logger = logging.getLogger(__name__)


def is_night_session() -> bool:
    """현재 야간선물 거래시간인지 확인 (18:00~06:00 KST)"""
    hour = datetime.now().hour
    return hour >= 18 or hour < 6


def collect_night_futures() -> Optional[MarketIndicator]:
    """야간선물 데이터 수집

    우선순위:
      1. KIS Open API (미구현 — 현재 항상 None 반환 후 fallback)
      2. yfinance `^KS200` 대리지표 (알림 없음, 대시보드 참고용)
    """
    if not is_night_session():
        logger.debug("[야간선물] 거래시간 아님 — 스킵")
        return None

    if cfg.KIS_APP_KEY and cfg.KIS_APP_SECRET:
        result = _collect_via_kis_api()
        if result is not None:
            return result
        # KIS 실패/미구현 시 대리지표로 fallthrough (기존: 여기서 None 반환하고 끝)

    return _collect_kospi200_proxy()


def _collect_via_kis_api() -> Optional[MarketIndicator]:
    """한국투자증권 Open API를 통한 야간선물 수집.

    현재 미구현 — 구현 전까지는 None을 반환해 호출부가 proxy로 넘어가도록 한다.
    구현 시 `mojito2` 또는 KIS REST API의 야간선물 시세 조회 엔드포인트 사용.
    """
    logger.info("[야간선물] KIS API 미구현 — 대리지표로 대체")
    return None


def _collect_kospi200_proxy() -> Optional[MarketIndicator]:
    """코스피200 지수 종가 기반 대리지표 (야간선물 아님).

    야간 세션에는 지수가 거래되지 않으므로 값은 당일 정규장 종가다.
    '야간 선행 지표'로 사용하기엔 부적절하므로 임계값 알림은 내보내지 않고,
    ThresholdLevel은 NORMAL로 고정해 대시보드 기록용으로만 쓴다.
    """
    try:
        import yfinance as yf

        ticker = yf.Ticker("^KS200")
        hist = ticker.history(period="2d")

        if hist.empty:
            return None

        current = float(hist["Close"].iloc[-1])
        prev = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else current
        change_pct = ((current - prev) / prev * 100) if prev != 0 else 0.0

        return MarketIndicator(
            ticker="KS200_PROXY",
            name="코스피200 지수 (야간선물 대리지표, 정규장 종가)",
            category=IndicatorCategory.NIGHT_FUTURES,
            current_value=round(current, 2),
            previous_close=round(prev, 2),
            change_pct=round(change_pct, 2),
            threshold_level=ThresholdLevel.NORMAL,
            market_implication=(
                "※ 실제 야간선물이 아닌 정규장 종가. 야간 흐름은 반영되지 않음."
            ),
        )

    except Exception as e:
        logger.warning(f"[야간선물] 대리지표 수집 실패: {e}")
        return None
