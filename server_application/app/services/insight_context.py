"""Public metric definitions shared by metadata-only Claude review and matching."""

from app.services import chart_catalog as catalog


def catalog_context() -> dict:
    return {
        "measures": {
            key: {"label": value.label, "definition": value.definition, "kind": value.kind}
            for key, value in catalog.MEASURES.items()
        },
        "groupings": {
            key: {"label": value.label, "note": value.note}
            for key, value in catalog.GROUPINGS.items()
        },
    }
