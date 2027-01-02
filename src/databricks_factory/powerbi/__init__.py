"""Power BI migration hardening utilities (provenance, layout context, DAX, Power Query M, lineage, taxonomy, UI)."""

from databricks_factory.powerbi.bookmark_controller import (
    BookmarkDefinition,
    FieldParameterOption,
    FieldParameterSpec,
    PageStateController,
    VisualVisibilitySpec,
    render_bookmark_controls_html,
    render_bookmark_controls_tsx,
)
from databricks_factory.powerbi.data_binder import (
    bind_consulted_data,
)
from databricks_factory.powerbi.data_show import (
    DATA_SHOW_CATALOG,
    list_data_show_templates,
    route_agentic_intent,
)
from databricks_factory.powerbi.dax_assisted_planner import (
    build_assisted_dax_plan,
    build_assisted_plans_for_translations,
)
from databricks_factory.powerbi.dax_translator import (
    Diagnostic,
    MeasureFilter,
    Relationship,
    SemanticModel,
    TableSchema,
    TopNSpec,
    TranslationResult,
    VisualContext,
    extract_var_bindings,
    translate_dax_measure,
)
from databricks_factory.powerbi.echarts_codegen import (
    build_echarts_metadata_summary,
    render_echarts_dashboard_tsx,
)
from databricks_factory.powerbi.homologation_taxonomy import (
    HomologationInput,
    HomologationRecord,
    HomologationState,
    build_coverage_matrix,
    classify_indicator_homologation,
)
from databricks_factory.powerbi.interactive_filters import (
    DateRangeFilter,
    InteractiveFilterState,
    SlicerDefinition,
    filter_dataset_rows,
    render_interactive_filter_bar_html,
    render_interactive_filter_bar_tsx,
)
from databricks_factory.powerbi.lineage_validator import (
    LineageEdge,
    ReferenceIssue,
    ReferenceValidationResult,
    ReportReference,
    SourceOriginMapping,
    TypedLineageGraph,
    VisualLineageSummary,
    build_typed_lineage_graph,
    validate_report_references,
)
from databricks_factory.powerbi.matrix_pagination import (
    build_hierarchical_matrix,
    evaluate_data_readiness,
    paginate_dataset,
    render_matrix_html,
)
from databricks_factory.powerbi.powerquery_m import (
    DerivedColumnSpec,
    PowerQueryCalendarPlan,
    compile_powerquery_calendar,
    evaluate_powerquery_calendar,
)
from databricks_factory.powerbi.powerquery_uc_mapper import (
    extract_m_queries_from_archive,
    extract_uc_suggestions_from_m_queries,
    suggest_uc_mappings_from_archive,
)

__all__ = [
    "DATA_SHOW_CATALOG",
    "BookmarkDefinition",
    "DateRangeFilter",
    "DerivedColumnSpec",
    "Diagnostic",
    "FieldParameterOption",
    "FieldParameterSpec",
    "HomologationInput",
    "HomologationRecord",
    "HomologationState",
    "InteractiveFilterState",
    "LineageEdge",
    "MeasureFilter",
    "PageStateController",
    "PowerQueryCalendarPlan",
    "ReferenceIssue",
    "ReferenceValidationResult",
    "Relationship",
    "ReportReference",
    "SemanticModel",
    "SlicerDefinition",
    "SourceOriginMapping",
    "TableSchema",
    "TopNSpec",
    "TranslationResult",
    "TypedLineageGraph",
    "VisualContext",
    "VisualLineageSummary",
    "VisualVisibilitySpec",
    "bind_consulted_data",
    "build_assisted_dax_plan",
    "build_assisted_plans_for_translations",
    "build_coverage_matrix",
    "build_echarts_metadata_summary",
    "build_hierarchical_matrix",
    "build_typed_lineage_graph",
    "classify_indicator_homologation",
    "compile_powerquery_calendar",
    "evaluate_data_readiness",
    "evaluate_powerquery_calendar",
    "extract_m_queries_from_archive",
    "extract_uc_suggestions_from_m_queries",
    "extract_var_bindings",
    "filter_dataset_rows",
    "list_data_show_templates",
    "paginate_dataset",
    "render_bookmark_controls_html",
    "render_bookmark_controls_tsx",
    "render_echarts_dashboard_tsx",
    "render_interactive_filter_bar_html",
    "render_interactive_filter_bar_tsx",
    "render_matrix_html",
    "route_agentic_intent",
    "suggest_uc_mappings_from_archive",
    "translate_dax_measure",
    "validate_report_references",
]
