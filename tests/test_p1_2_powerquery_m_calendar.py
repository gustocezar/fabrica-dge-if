"""TDD tests for P1.2: Power Query M Dynamic Calendar & Transformation Engine."""

from __future__ import annotations

from datetime import UTC, date, datetime

from databricks_factory.powerbi.powerquery_m import (
    compile_powerquery_calendar,
    evaluate_powerquery_calendar,
)

SAMPLE_CALENDAR_M = """
let
    StartDate = #date(2026, 1, 1),
    EndDate = #date(2026, 12, 31),
    DayCount = Duration.Days(EndDate - StartDate) + 1,
    Source = List.Dates(StartDate, DayCount, #duration(1, 0, 0, 0)),
    ToTable = Table.FromList(Source, Splitter.SplitByNothing(), {"Date"}),
    TypedDate = Table.TransformColumnTypes(ToTable, {{"Date", type date}}),
    UpToToday = Table.SelectRows(TypedDate, each [Date] <= Date.From(DateTime.LocalNow())),
    AddYear = Table.AddColumn(UpToToday, "Year", each Date.Year([Date]), Int64.Type),
    AddMonth = Table.AddColumn(AddYear, "Month", each Date.Month([Date]), Int64.Type),
    AddDay = Table.AddColumn(AddMonth, "Day", each Date.Day([Date]), Int64.Type),
    AddQuarter = Table.AddColumn(AddDay, "Quarter", each Date.QuarterOfYear([Date]), Int64.Type),
    AddMonthStart = Table.AddColumn(AddQuarter, "MonthStart", each Date.StartOfMonth([Date]), type date),
    AddYearMonth = Table.AddColumn(AddMonthStart, "YearMonth", each Date.ToText([Date], "yyyy-MM"), type text)
in
    AddYearMonth
"""


def test_p1_2_localnow_cutoff_is_dynamic_never_hardcoded():
    plan = compile_powerquery_calendar(SAMPLE_CALENDAR_M)
    assert plan.status == "translated"
    assert plan.uses_dynamic_local_now is True
    assert plan.sql is not None
    assert "CURRENT_DATE()" in plan.sql
    # Never hardcodes today's date as a static literal cutoff
    assert "<= CURRENT_DATE()" in plan.sql

    rows_march = evaluate_powerquery_calendar(
        SAMPLE_CALENDAR_M,
        reference_now=datetime(2026, 3, 15, 10, 0, tzinfo=UTC),
    )
    rows_nov = evaluate_powerquery_calendar(
        SAMPLE_CALENDAR_M,
        reference_now=datetime(2026, 11, 20, 18, 30, tzinfo=UTC),
    )
    assert rows_march[0]["Date"] == date(2026, 1, 1)
    assert rows_march[-1]["Date"] == date(2026, 3, 15)
    assert len(rows_march) == 74
    assert rows_nov[-1]["Date"] == date(2026, 11, 20)
    assert len(rows_nov) == 324


def test_p1_2_strict_less_than_boundary_and_derived_columns_types():
    strict_m = SAMPLE_CALENDAR_M.replace("<= Date.From(DateTime.LocalNow())", "< Date.From(DateTime.LocalNow())")
    rows = evaluate_powerquery_calendar(
        strict_m,
        reference_now=datetime(2026, 1, 5, 9, 0, tzinfo=UTC),
    )
    # 2026-01-01 .. 2026-01-04 (2026-01-05 excluded)
    assert [r["Date"] for r in rows] == [date(2026, 1, d) for d in range(1, 5)]
    last = rows[-1]
    assert last["Year"] == 2026 and isinstance(last["Year"], int)
    assert last["Month"] == 1 and isinstance(last["Month"], int)
    assert last["Day"] == 4 and isinstance(last["Day"], int)
    assert last["Quarter"] == 1 and isinstance(last["Quarter"], int)
    assert last["MonthStart"] == date(2026, 1, 1) and isinstance(last["MonthStart"], date)
    assert last["YearMonth"] == "2026-01" and isinstance(last["YearMonth"], str)

    plan = compile_powerquery_calendar(strict_m)
    assert plan.status == "translated"
    assert plan.sql is not None
    assert "< CURRENT_DATE()" in plan.sql
    assert "YEAR(cal_date) AS `Year`" in plan.sql
    assert "MONTH(cal_date) AS `Month`" in plan.sql
    assert "DAY(cal_date) AS `Day`" in plan.sql
    assert "QUARTER(cal_date) AS `Quarter`" in plan.sql
    assert "DATE_TRUNC('MONTH', cal_date) AS `MonthStart`" in plan.sql
    assert "DATE_FORMAT(cal_date, 'yyyy-MM') AS `YearMonth`" in plan.sql


def test_p1_2_unsupported_m_step_marked_pending_never_silently_dropped():
    bad_m = """
let
    StartDate = #date(2026, 1, 1),
    EndDate = #date(2026, 1, 31),
    Source = List.Dates(StartDate, 31, #duration(1, 0, 0, 0)),
    ToTable = Table.FromList(Source, Splitter.SplitByNothing(), {"Date"}),
    WithApi = Table.InvokeCustomFunction(ToTable, "FetchHoliday", each Web.Contents("https://example.invalid/holidays"))
in
    WithApi
"""
    plan = compile_powerquery_calendar(bad_m)
    assert plan.status == "pending"
    assert plan.sql is None
    assert any("Table.InvokeCustomFunction" in s or "Web.Contents" in s for s in plan.unsupported_steps)
