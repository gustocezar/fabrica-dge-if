"""TDD tests for Rodada 6 A3: Power Query M calendar must accumulate filters, honor List.Dates count, and block unknown steps."""

from __future__ import annotations

from datetime import UTC, date, datetime

from databricks_factory.powerbi.powerquery_m import (
    compile_powerquery_calendar,
    evaluate_powerquery_calendar,
)


def test_r6_a3_accumulates_multiple_table_selectrows_filters():
    m_code = """
let
    Inicio = #date(2026, 1, 1),
    Fonte = List.Dates(Inicio, 30, #duration(1, 0, 0, 0)),
    Tabela = Table.FromList(Fonte, Splitter.SplitByNothing(), {"Data"}),
    AteHoje = Table.SelectRows(Tabela, each [Data] <= Date.From(DateTime.LocalNow())),
    DesdeHoje = Table.SelectRows(AteHoje, each [Data] >= Date.From(DateTime.LocalNow()))
in
    DesdeHoje
"""
    plan = compile_powerquery_calendar(m_code)
    assert plan.status == "translated"
    assert plan.sql is not None
    assert "cal_date <= CURRENT_DATE()" in plan.sql
    assert "cal_date >= CURRENT_DATE()" in plan.sql
    assert " AND " in plan.sql

    rows = evaluate_powerquery_calendar(m_code, reference_now=datetime(2026, 1, 15, 12, 0, tzinfo=UTC))
    assert [r["Data"] for r in rows] == [date(2026, 1, 15)]


def test_r6_a3_list_dates_explicit_count_ignores_unrelated_date_variable():
    """List.Dates(Inicio, 10, ...) with another date declared (e.g. 2030-12-31) MUST generate 10 days, not up to 2030."""
    m_code = """
let
    Inicio = #date(2026, 1, 1),
    DataReferencia = #date(2030, 12, 31),
    Fonte = List.Dates(Inicio, 10, #duration(1, 0, 0, 0)),
    Tabela = Table.FromList(Fonte, Splitter.SplitByNothing(), {"Data"})
in
    Tabela
"""
    plan = compile_powerquery_calendar(m_code)
    assert plan.status == "translated"
    assert plan.start_date == date(2026, 1, 1)
    assert plan.end_date == date(2026, 1, 10)
    assert plan.sql is not None
    assert "2030-12-31" not in plan.sql
    assert "DATE '2026-01-10'" in plan.sql

    rows = evaluate_powerquery_calendar(m_code)
    assert len(rows) == 10
    assert rows[0]["Data"] == date(2026, 1, 1)
    assert rows[-1]["Data"] == date(2026, 1, 10)


def test_r6_a3_unrecognized_list_dates_or_filter_step_is_pending():
    bad_duration_m = """
let
    Inicio = #date(2026, 1, 1),
    Fim = #date(2026, 1, 31),
    Fonte = List.Dates(Inicio, 5, #duration(7, 0, 0, 0)),
    Tabela = Table.FromList(Fonte, Splitter.SplitByNothing(), {"Data"})
in
    Tabela
"""
    plan_dur = compile_powerquery_calendar(bad_duration_m)
    assert plan_dur.status == "pending"
    assert plan_dur.sql is None
    assert plan_dur.unsupported_steps

    bad_filter_m = """
let
    Inicio = #date(2026, 1, 1),
    Fonte = List.Dates(Inicio, 10, #duration(1, 0, 0, 0)),
    Tabela = Table.FromList(Fonte, Splitter.SplitByNothing(), {"Data"}),
    FiltroComplexo = Table.SelectRows(Tabela, each Date.DayOfWeek([Data]) <> 0)
in
    FiltroComplexo
"""
    plan_flt = compile_powerquery_calendar(bad_filter_m)
    assert plan_flt.status == "pending"
    assert plan_flt.sql is None
    assert plan_flt.unsupported_steps
