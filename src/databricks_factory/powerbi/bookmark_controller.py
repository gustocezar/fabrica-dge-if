"""Bookmark State Controller & Dynamic Field Parameter Selector (P2.2).

Fixes two major Power BI UI migration gaps:
  1. Bookmarks were previously flattened into extra synthetic report pages instead of
     toggling visual visibility states inside the original page.
  2. Dynamic field parameter selectors were flattened into fixed static fields.
"""

from __future__ import annotations

import html
import json
from dataclasses import dataclass, field
from typing import Any


@dataclass
class VisualVisibilitySpec:
    visual_id: str
    page: str
    is_hidden: bool = False
    visibility_proven: bool = True


@dataclass
class BookmarkDefinition:
    bookmark_id: str
    display_name: str
    target_page: str
    show_visual_ids: list[str] = field(default_factory=list)
    hide_visual_ids: list[str] = field(default_factory=list)


@dataclass
class FieldParameterOption:
    key: str
    label: str
    field_ref: str


@dataclass
class FieldParameterSpec:
    param_id: str
    label: str
    bound_visual_ids: list[str] = field(default_factory=list)
    options: list[FieldParameterOption] = field(default_factory=list)
    default_key: str = ""


class PageStateController:
    """Manages page-local bookmark visibility toggles and dynamic field parameters."""

    def __init__(
        self,
        pages: list[str],
        active_page: str,
        visuals: list[VisualVisibilitySpec],
        bookmarks: list[BookmarkDefinition] | None = None,
        field_parameters: list[FieldParameterSpec] | None = None,
    ) -> None:
        self.pages = list(pages)
        self.active_page = active_page
        self._visuals: dict[str, VisualVisibilitySpec] = {
            v.visual_id: VisualVisibilitySpec(
                visual_id=v.visual_id,
                page=v.page,
                is_hidden=v.is_hidden,
                visibility_proven=v.visibility_proven,
            )
            for v in visuals
        }
        self.bookmarks: dict[str, BookmarkDefinition] = {b.bookmark_id: b for b in (bookmarks or [])}
        self.field_parameters: dict[str, FieldParameterSpec] = {
            fp.param_id: fp for fp in (field_parameters or [])
        }
        self.active_bookmark: str | None = None
        self._selected_param_keys: dict[str, str] = {}
        for fp in self.field_parameters.values():
            if fp.default_key:
                self._selected_param_keys[fp.param_id] = fp.default_key
            elif fp.options:
                self._selected_param_keys[fp.param_id] = fp.options[0].key

    def activate_bookmark(self, bookmark_id: str) -> dict[str, Any]:
        """Toggle visual visibility according to a bookmark WITHOUT creating any new page."""
        if bookmark_id not in self.bookmarks:
            raise KeyError(f"Unknown bookmark_id: {bookmark_id}")
        bm = self.bookmarks[bookmark_id]
        if bm.target_page not in self.pages:
            raise ValueError(f"Bookmark target_page '{bm.target_page}' is not a valid report page.")
        self.active_page = bm.target_page
        self.active_bookmark = bookmark_id

        for vid in bm.show_visual_ids:
            if vid in self._visuals:
                self._visuals[vid].is_hidden = False
        for vid in bm.hide_visual_ids:
            if vid in self._visuals:
                self._visuals[vid].is_hidden = True
        return self.snapshot()

    def select_field_parameter(self, param_id: str, option_key: str) -> FieldParameterOption:
        if param_id not in self.field_parameters:
            raise KeyError(f"Unknown field parameter: {param_id}")
        fp = self.field_parameters[param_id]
        for opt in fp.options:
            if opt.key == option_key:
                self._selected_param_keys[param_id] = option_key
                return opt
        raise KeyError(f"Unknown option '{option_key}' for field parameter '{param_id}'")

    def get_active_field(self, param_id: str) -> FieldParameterOption:
        if param_id not in self.field_parameters:
            raise KeyError(f"Unknown field parameter: {param_id}")
        fp = self.field_parameters[param_id]
        key = self._selected_param_keys.get(param_id, fp.default_key)
        for opt in fp.options:
            if opt.key == key:
                return opt
        raise KeyError(f"Active key '{key}' not found in options for '{param_id}'")

    def snapshot(self) -> dict[str, Any]:
        visible_ids: list[str] = []
        hidden_ids: list[str] = []
        unproven_hidden: list[str] = []
        for v in self._visuals.values():
            if v.page != self.active_page:
                continue
            if v.is_hidden:
                hidden_ids.append(v.visual_id)
                if not v.visibility_proven:
                    unproven_hidden.append(v.visual_id)
            else:
                visible_ids.append(v.visual_id)

        resolved_fields: dict[str, str] = {}
        for fp in self.field_parameters.values():
            active_opt = self.get_active_field(fp.param_id)
            for vid in fp.bound_visual_ids:
                resolved_fields[vid] = active_opt.field_ref

        return {
            "pages_count": len(self.pages),
            "active_page": self.active_page,
            "active_bookmark": self.active_bookmark,
            "visible_visual_ids": sorted(visible_ids),
            "hidden_visual_ids": sorted(hidden_ids),
            "unproven_hidden_visual_ids": sorted(unproven_hidden),
            "resolved_visual_fields": resolved_fields,
        }


def render_bookmark_controls_html(controller: PageStateController) -> str:
    """Render HTML state toggles for bookmarks and dynamic field selectors (never fake pages)."""
    bm_buttons = "\n".join(
        f'<button type="button" data-control-kind="bookmark-state" data-bookmark-id="{html.escape(bm.bookmark_id)}" '
        f'aria-pressed="{"true" if controller.active_bookmark == bm.bookmark_id else "false"}">'
        f"{html.escape(bm.display_name)}</button>"
        for bm in controller.bookmarks.values()
    )
    fp_selects: list[str] = []
    for fp in controller.field_parameters.values():
        opts = "".join(
            f'<option value="{html.escape(o.key)}" data-field-ref="{html.escape(o.field_ref)}">'
            f"{html.escape(o.label)}</option>"
            for o in fp.options
        )
        fp_selects.append(
            f'<label data-control-kind="field-parameter" data-param-id="{html.escape(fp.param_id)}">'
            f"{html.escape(fp.label)}<select>{opts}</select></label>"
        )
    return (
        '<div class="pbi-state-controls" data-pages-count="'
        + str(len(controller.pages))
        + '">\n'
        + bm_buttons
        + "\n"
        + "\n".join(fp_selects)
        + "\n</div>"
    )


def render_bookmark_controls_tsx(controller: PageStateController) -> str:
    """Render a React TSX component for bookmark state toggles and dynamic field parameters."""
    bms_json = json.dumps(
        [
            {
                "id": bm.bookmark_id,
                "label": bm.display_name,
                "show": bm.show_visual_ids,
                "hide": bm.hide_visual_ids,
            }
            for bm in controller.bookmarks.values()
        ],
        ensure_ascii=False,
    )
    fps_json = json.dumps(
        [
            {
                "id": fp.param_id,
                "label": fp.label,
                "defaultKey": fp.default_key,
                "options": [{"key": o.key, "label": o.label, "fieldRef": o.field_ref} for o in fp.options],
            }
            for fp in controller.field_parameters.values()
        ],
        ensure_ascii=False,
    )
    return f"""import React, {{ useState }} from "react";

const BOOKMARKS = {bms_json};
const FIELD_PARAMS = {fps_json};

export function BookmarkStateControls() {{
  const [activeBookmark, setActiveBookmark] = useState<string | null>(null);
  const [selectedFieldParams, setSelectedFieldParams] = useState<Record<string, string>>(
    Object.fromEntries(FIELD_PARAMS.map((fp) => [fp.id, fp.defaultKey]))
  );

  return (
    <div className="pbi-state-controls">
      <div role="group" aria-label="Estados de Bookmark">
        {{BOOKMARKS.map((bm) => (
          <button
            key={{bm.id}}
            type="button"
            data-control-kind="bookmark-state"
            aria-pressed={{activeBookmark === bm.id}}
            onClick={{() => setActiveBookmark(bm.id)}}
          >
            {{bm.label}}
          </button>
        ))}}
      </div>
      {{FIELD_PARAMS.map((fp) => (
        <label key={{fp.id}}>
          {{fp.label}}
          <select
            value={{selectedFieldParams[fp.id] ?? ""}}
            onChange={{(e) =>
              setSelectedFieldParams((prev) => ({{ ...prev, [fp.id]: e.target.value }}))
            }}
          >
            {{fp.options.map((opt) => (
              <option key={{opt.key}} value={{opt.key}}>{{opt.label}}</option>
            ))}}
          </select>
        </label>
      ))}}
    </div>
  );
}}
"""
