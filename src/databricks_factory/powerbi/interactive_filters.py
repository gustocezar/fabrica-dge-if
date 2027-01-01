"""Combinable Multi-Slicer State & Editable Date Range Engine (P2.1).

Eliminates two field UI regressions observed in generated Power BI HTML replicas:
  1. Single-slicer lock ("Um filtro por vez: escolher outro limpa o anterior"):
     `InteractiveFilterState` maintains an independent selection map across all slicers so
     selecting a second slicer preserves every active selection on other slicers.
  2. Permanent/uneditable initial date ranges:
     `DateRangeFilter` keeps `initial_start`/`initial_end` as defaults while allowing
     interactive editing (`update_date_range`), validating `start <= end`, and resetting cleanly.
"""

from __future__ import annotations

import html
import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any


@dataclass
class SlicerDefinition:
    slicer_id: str
    field: str
    label: str
    options: list[str] = field(default_factory=list)
    multi_select: bool = True


@dataclass
class DateRangeFilter:
    field: str
    initial_start: date | None = None
    initial_end: date | None = None
    current_start: date | None = None
    current_end: date | None = None
    editable: bool = True

    def __post_init__(self) -> None:
        if self.current_start is None:
            self.current_start = self.initial_start
        if self.current_end is None:
            self.current_end = self.initial_end


@dataclass
class InteractiveFilterState:
    slicers: list[SlicerDefinition] = field(default_factory=list)
    date_filter: DateRangeFilter | None = None
    active_slicers: dict[str, list[str]] = field(default_factory=dict)

    def _get_slicer(self, slicer_id: str) -> SlicerDefinition:
        for s in self.slicers:
            if s.slicer_id == slicer_id:
                return s
        raise KeyError(f"Unknown slicer_id: {slicer_id}")

    def apply_slicer_selection(self, slicer_id: str, values: list[str]) -> dict[str, list[str]]:
        """Update one slicer WITHOUT clearing any other active slicer."""
        slicer = self._get_slicer(slicer_id)
        cleaned = [str(v) for v in values if str(v)]
        if not cleaned:
            self.active_slicers.pop(slicer.slicer_id, None)
        else:
            self.active_slicers[slicer.slicer_id] = cleaned if slicer.multi_select else [cleaned[0]]
        return dict(self.active_slicers)

    def update_date_range(self, start: date | None, end: date | None) -> DateRangeFilter:
        if self.date_filter is None:
            raise ValueError("No date_filter configured on this InteractiveFilterState.")
        if not self.date_filter.editable:
            raise ValueError("Date filter is explicitly locked by report configuration.")
        if start is not None and end is not None and start > end:
            raise ValueError(f"Invalid date range: start ({start.isoformat()}) > end ({end.isoformat()}).")
        self.date_filter.current_start = start
        self.date_filter.current_end = end
        return self.date_filter

    def reset_to_initial(self) -> None:
        self.active_slicers.clear()
        if self.date_filter is not None:
            self.date_filter.current_start = self.date_filter.initial_start
            self.date_filter.current_end = self.date_filter.initial_end


def _coerce_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def filter_dataset_rows(rows: list[dict[str, Any]], state: InteractiveFilterState) -> list[dict[str, Any]]:
    """Filter rows by intersecting ALL active slicers and the current editable date range."""
    slicer_field_map = {s.slicer_id: s.field for s in state.slicers}
    result: list[dict[str, Any]] = []
    for row in rows:
        keep = True
        for sid, selected in state.active_slicers.items():
            if not selected:
                continue
            fld = slicer_field_map.get(sid, sid)
            if str(row.get(fld, "")) not in selected:
                keep = False
                break
        if not keep:
            continue

        if state.date_filter is not None:
            row_date = _coerce_date(row.get(state.date_filter.field))
            if row_date is not None:
                if state.date_filter.current_start is not None and row_date < state.date_filter.current_start:
                    continue
                if state.date_filter.current_end is not None and row_date > state.date_filter.current_end:
                    continue

        result.append(row)
    return result


def render_interactive_filter_bar_html(state: InteractiveFilterState) -> str:
    """Render an HTML+JS filter bar supporting simultaneous slicers and editable date inputs with wired event listeners."""
    controls: list[str] = []
    if state.date_filter is not None:
        s_val = state.date_filter.current_start.isoformat() if state.date_filter.current_start else ""
        e_val = state.date_filter.current_end.isoformat() if state.date_filter.current_end else ""
        controls.append(
            '<div class="pbi-date-range" data-filter-field="'
            + html.escape(state.date_filter.field)
            + '">'
            + f'<label>Início <input type="date" id="pbi-date-start" value="{html.escape(s_val)}"></label>'
            + f'<label>Fim <input type="date" id="pbi-date-end" value="{html.escape(e_val)}"></label>'
            + "</div>"
        )

    for slicer in state.slicers:
        if not slicer.options:
            continue
        opts = "".join(
            f'<option value="{html.escape(opt)}">{html.escape(opt)}</option>' for opt in slicer.options
        )
        multi = " multiple" if slicer.multi_select else ""
        controls.append(
            f'<label class="pbi-slicer" data-slicer-id="{html.escape(slicer.slicer_id)}">'
            f"{html.escape(slicer.label)}"
            f'<select data-slicer-id="{html.escape(slicer.slicer_id)}" data-field="{html.escape(slicer.field)}"{multi}>{opts}</select>'
            "</label>"
        )

    has_controls = bool(controls)
    init_json = json.dumps(
        {
            "initialDateStart": (
                state.date_filter.initial_start.isoformat()
                if state.date_filter and state.date_filter.initial_start
                else None
            ),
            "initialDateEnd": (
                state.date_filter.initial_end.isoformat()
                if state.date_filter and state.date_filter.initial_end
                else None
            ),
            "dateField": state.date_filter.field if state.date_filter else None,
        },
        ensure_ascii=False,
    )
    if not has_controls:
        return (
            '<section class="pbi-filter-bar pbi-filter-bar-empty" data-mode="combinable-multi-slicer">\n'
            '<p class="pbi-filter-empty-note">Sem dados consultados para popular filtros interativos.</p>\n'
            "<script>\n"
            f"const PBI_FILTER_DEFAULTS = {init_json};\n"
            "const selectedSlicers = {};\n"
            "</script>\n"
            "</section>"
        )

    return (
        '<section class="pbi-filter-bar" data-mode="combinable-multi-slicer">\n'
        + "\n".join(controls)
        + '\n<button type="button" id="pbi-reset-filters">Restaurar filtros iniciais</button>\n'
        + '<span id="pbi-filter-status" aria-live="polite"></span>\n'
        + "<script>\n"
        + "(function() {\n"
        + f"  const PBI_FILTER_DEFAULTS = {init_json};\n"
        + "  const selectedSlicers = {};\n"
        + "  function updateSlicer(slicerId, values) {\n"
        + "    if (!values || values.length === 0) { delete selectedSlicers[slicerId]; }\n"
        + "    else { selectedSlicers[slicerId] = values; }\n"
        + "  }\n"
        + "  function syncFilterState() {\n"
        + "    const startEl = document.getElementById('pbi-date-start');\n"
        + "    const endEl = document.getElementById('pbi-date-end');\n"
        + "    const statusEl = document.getElementById('pbi-filter-status');\n"
        + "    const dateStart = startEl ? startEl.value : null;\n"
        + "    const dateEnd = endEl ? endEl.value : null;\n"
        + "    const activeCount = Object.keys(selectedSlicers).length;\n"
        + "    if (statusEl) {\n"
        + "      statusEl.textContent = activeCount > 0 ? `${activeCount} filtro(s) ativo(s)` : 'Filtros padrão ativos';\n"
        + "    }\n"
        + "    document.querySelectorAll('tr[data-row-fields]').forEach((tr) => {\n"
        + "      try {\n"
        + "        const row = JSON.parse(tr.getAttribute('data-row-fields') || '{}');\n"
        + "        let visible = true;\n"
        + "        for (const [sid, vals] of Object.entries(selectedSlicers)) {\n"
        + "          const sel = document.querySelector(`select[data-slicer-id=\"${sid}\"]`);\n"
        + "          const fld = sel ? sel.getAttribute('data-field') : sid;\n"
        + "          if (vals.length > 0 && !vals.includes(String(row[fld] ?? ''))) { visible = false; break; }\n"
        + "        }\n"
        + "        if (visible && PBI_FILTER_DEFAULTS.dateField && row[PBI_FILTER_DEFAULTS.dateField]) {\n"
        + "          const d = String(row[PBI_FILTER_DEFAULTS.dateField]).slice(0, 10);\n"
        + "          if (dateStart && d < dateStart) visible = false;\n"
        + "          if (dateEnd && d > dateEnd) visible = false;\n"
        + "        }\n"
        + "        tr.style.display = visible ? '' : 'none';\n"
        + "      } catch (_err) {}\n"
        + "    });\n"
        + "    document.dispatchEvent(new CustomEvent('pbi:filters-changed', { detail: { selectedSlicers: { ...selectedSlicers }, dateStart, dateEnd } }));\n"
        + "  }\n"
        + "  document.querySelectorAll('.pbi-slicer select').forEach((sel) => {\n"
        + "    sel.addEventListener('change', () => {\n"
        + "      const sid = sel.getAttribute('data-slicer-id') || sel.getAttribute('data-field') || '';\n"
        + "      const vals = Array.from(sel.selectedOptions).map((o) => o.value).filter(Boolean);\n"
        + "      updateSlicer(sid, vals);\n"
        + "      syncFilterState();\n"
        + "    });\n"
        + "  });\n"
        + "  const startEl = document.getElementById('pbi-date-start');\n"
        + "  const endEl = document.getElementById('pbi-date-end');\n"
        + "  if (startEl) startEl.addEventListener('change', syncFilterState);\n"
        + "  if (endEl) endEl.addEventListener('change', syncFilterState);\n"
        + "  const resetBtn = document.getElementById('pbi-reset-filters');\n"
        + "  if (resetBtn) {\n"
        + "    resetBtn.addEventListener('click', () => {\n"
        + "      Object.keys(selectedSlicers).forEach((k) => delete selectedSlicers[k]);\n"
        + "      document.querySelectorAll('.pbi-slicer select').forEach((sel) => {\n"
        + "        Array.from(sel.options).forEach((o) => { o.selected = false; });\n"
        + "      });\n"
        + "      if (startEl) startEl.value = PBI_FILTER_DEFAULTS.initialDateStart || '';\n"
        + "      if (endEl) endEl.value = PBI_FILTER_DEFAULTS.initialDateEnd || '';\n"
        + "      syncFilterState();\n"
        + "    });\n"
        + "  }\n"
        + "  window.PBI_FILTER_STATE = { selectedSlicers, updateSlicer, syncFilterState };\n"
        + "})();\n"
        + "</script>\n"
        + "</section>"
    )


def render_interactive_filter_bar_tsx(state: InteractiveFilterState) -> str:
    """Render a React TSX component supporting simultaneous slicers and editable date ranges."""
    s_init = (
        f'"{state.date_filter.initial_start.isoformat()}"'
        if state.date_filter and state.date_filter.initial_start
        else '""'
    )
    e_init = (
        f'"{state.date_filter.initial_end.isoformat()}"'
        if state.date_filter and state.date_filter.initial_end
        else '""'
    )
    slicers_json = json.dumps(
        [
            {
                "slicerId": s.slicer_id,
                "field": s.field,
                "label": s.label,
                "options": s.options,
                "multiSelect": s.multi_select,
            }
            for s in state.slicers
        ],
        ensure_ascii=False,
    )
    return f"""import React, {{ useState }} from "react";

const SLICERS = {slicers_json};

export function InteractiveFilterBar({{ onChange }}: {{ onChange?: (state: unknown) => void }}) {{
  const [selectedSlicers, setSelectedSlicers] = useState<Record<string, string[]>>({{}});
  const [dateStart, setDateStart] = useState<string>({s_init});
  const [dateEnd, setDateEnd] = useState<string>({e_init});

  const toggleSlicerValue = (slicerId: string, values: string[]) => {{
    setSelectedSlicers((prev) => {{
      const next = {{ ...prev, [slicerId]: values }};
      onChange?.({{ selectedSlicers: next, dateStart, dateEnd }});
      return next;
    }});
  }};

  const resetFilters = () => {{
    setSelectedSlicers({{}});
    setDateStart({s_init});
    setDateEnd({e_init});
    onChange?.({{ selectedSlicers: {{}}, dateStart: {s_init}, dateEnd: {e_init} }});
  }};

  return (
    <section className="pbi-filter-bar" data-mode="combinable-multi-slicer">
      <label>
        Início
        <input type="date" value={{dateStart}} onChange={{(e) => setDateStart(e.target.value)}} />
      </label>
      <label>
        Fim
        <input type="date" value={{dateEnd}} onChange={{(e) => setDateEnd(e.target.value)}} />
      </label>
      {{SLICERS.map((s) => (
        <label key={{s.slicerId}}>
          {{s.label}}
          <select
            multiple={{s.multiSelect}}
            value={{selectedSlicers[s.slicerId] ?? []}}
            onChange={{(e) =>
              toggleSlicerValue(
                s.slicerId,
                Array.from(e.target.selectedOptions).map((opt) => opt.value)
              )
            }}
          >
            {{s.options.map((opt) => (
              <option key={{opt}} value={{opt}}>{{opt}}</option>
            ))}}
          </select>
        </label>
      ))}}
      <button type="button" onClick={{resetFilters}}>Restaurar filtros iniciais</button>
    </section>
  );
}}
"""
