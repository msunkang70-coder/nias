"""야간선물 대리지표 동작 검증.

과거 bug: KIS API TODO + `^KS200` 종가로 "갭다운 예상" 허위 알림.
이제: 대리지표로 명확히 분리, 알림 임계값 미적용.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch


def test_proxy_ticker_is_distinct():
    """proxy는 `KOSPI200N`이 아닌 `KS200_PROXY` 티커를 써야 한다."""
    from models.market_indicator import MarketIndicator, IndicatorCategory, ThresholdLevel
    import collectors.night_futures_collector as nfc

    mock_hist = MagicMock()
    mock_hist.empty = False
    mock_hist.__getitem__ = lambda self, k: MagicMock(iloc=[100.0, 102.0])
    mock_hist.__len__ = lambda self: 2

    with patch.object(nfc, "is_night_session", return_value=True):
        fake_yf = MagicMock()
        fake_yf.Ticker.return_value.history.return_value = mock_hist
        with patch.dict("sys.modules", {"yfinance": fake_yf}):
            ind = nfc.collect_night_futures()

    assert ind is not None
    assert ind.ticker == "KS200_PROXY"
    assert ind.ticker != "KOSPI200N"
    assert ind.category == IndicatorCategory.NIGHT_FUTURES
    assert ind.threshold_level == ThresholdLevel.NORMAL
    assert not ind.is_alert_worthy, "proxy는 알림 대상이 되면 안 된다"


def test_night_futures_rule_ignores_proxy():
    """`야간선물_급변` 알림 룰은 proxy 티커에는 발화하지 않아야 한다."""
    from models.market_indicator import MarketIndicator, IndicatorCategory, ThresholdLevel
    from notifiers.alert_engine import AlertEngine

    proxy = MarketIndicator(
        ticker="KS200_PROXY",
        name="proxy",
        category=IndicatorCategory.NIGHT_FUTURES,
        current_value=100.0,
        previous_close=95.0,
        change_pct=5.26,
        threshold_level=ThresholdLevel.NORMAL,
    )

    engine = AlertEngine()
    rule = next((r for r in engine.rules if r.name == "야간선물_급변"), None)
    assert rule is not None
    assert rule.condition(proxy) is False, "proxy는 야간선물_급변 룰에 매칭되면 안 된다"
