"""스케줄러 시간대 중복이 없는지 검증.

과거 bug: market_hours `hour=9-15`와 after_market `hour=15-22`가
15시대에 동일 _run_news 핸들러를 이중 발화.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import MagicMock

from scheduler.pipeline_scheduler import PipelineScheduler


def _fire_times(trigger, start: datetime, count: int) -> list[datetime]:
    times = []
    t = start
    for _ in range(count):
        t = trigger.get_next_fire_time(None, t)
        if t is None:
            break
        times.append(t)
        t = t + timedelta(seconds=1)
    return times


def _build_scheduler() -> PipelineScheduler:
    ps = PipelineScheduler(
        run_news_pipeline=MagicMock(),
        run_indicator_monitor=MagicMock(),
        run_night_futures=MagicMock(),
        run_daily_report=MagicMock(),
        flush_alerts=MagicMock(),
        run_maintenance=MagicMock(),
    )
    ps.setup()
    return ps


def test_market_hours_stops_at_1530_after_hours_starts_at_1535():
    """장중/장후 경계가 15:30 / 15:35로 분리돼 있어야 한다."""
    ps = _build_scheduler()
    jobs = {j.id: j for j in ps.scheduler.get_jobs()}

    start = datetime(2026, 4, 23, 14, 59, 0)
    mh = _fire_times(jobs["market_hours"].trigger, start, 20)
    am = _fire_times(jobs["after_market"].trigger, start, 20)

    # 같은 날 14:59~16:30 범위만 확인
    def same_day_before(hr, mn):
        return [t for t in mh if t.date() == start.date() and (t.hour, t.minute) <= (hr, mn)]

    mh_same_day = [t for t in mh if t.date() == start.date()]
    am_same_day = [t for t in am if t.date() == start.date()]

    # market_hours 마지막 발화는 15:30
    assert mh_same_day[-1].strftime("%H:%M") == "15:30"
    # after_market 첫 발화는 15:35
    assert am_same_day[0].strftime("%H:%M") == "15:35"
    # 두 잡이 같은 분에 동시 발화하는 경우가 없어야 한다
    overlap = set((t.hour, t.minute) for t in mh_same_day) & set((t.hour, t.minute) for t in am_same_day)
    assert overlap == set(), f"장중/장후 겹침: {overlap}"


def test_job_defaults_prevent_overlap_accumulation():
    """coalesce/max_instances/misfire_grace_time이 설정돼 있어야 한다."""
    ps = _build_scheduler()
    defaults = ps.scheduler._job_defaults
    assert defaults["coalesce"] is True
    assert defaults["max_instances"] == 1
    assert defaults["misfire_grace_time"] >= 60


def test_maintenance_job_registered():
    """일일 유지보수 잡이 등록돼 있어야 한다."""
    ps = _build_scheduler()
    ids = {j.id for j in ps.scheduler.get_jobs()}
    assert "maintenance" in ids
