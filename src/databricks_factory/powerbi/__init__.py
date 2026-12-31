"""Power BI migration hardening utilities (provenance, layout context, DAX, Power Query M, lineage, taxonomy)."""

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
from databricks_factory.powerbi.homologation_taxonomy import (
    HomologationInput,
    HomologationRecord,
    HomologationState,
    build_coverage_matrix,
    classify_indicator_homologation,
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
from databricks_factory.powerbi.powerquery_m import (
    DerivedColumnSpec,
    PowerQueryCalendarPlan,
    compile_powerquery_calendar,
    evaluate_powerquery_calendar,
)

__all__ = [
    "DerivedColumnSpec",
    "Diagnostic",
    "HomologationInput",
    "HomologationRecord",
    "HomologationState",
    "LineageEdge",
    "MeasureFilter",
    "PowerQueryCalendarPlan",
    "ReferenceIssue",
    "ReferenceValidationResult",
    "Relationship",
    "ReportReference",
    "SemanticModel",
    "SourceOriginMapping",
    "TableSchema",
    "TopNSpec",
    "TranslationResult",
    "TypedLineageGraph",
    "VisualContext",
    "VisualLineageSummary",
    "build_coverage_matrix",
    "build_typed_lineage_graph",
    "classify_indicator_homologation",
    "compile_powerquery_calendar",
    "evaluate_powerquery_calendar",
    "extract_var_bindings",
    "translate_dax_measure",
    "validate_report_references",
]
