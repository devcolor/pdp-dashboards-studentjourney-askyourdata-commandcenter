"""What each college has told us about how its numbers should read: its targets and its words.

Targets come from discovery calls; wording follows each college's own language. Both apply when a
dashboard is filtered to that one organization; otherwise the defaults do.
"""

# Example College B's strategic-plan targets, in percent: first-year credit completion
# 60% → 65%, gateway math and English completion in year 1 24% → 60%.
TARGETS: dict[str, dict[str, float]] = {
    "EXAMPLE_B": {"credit_completion": 65, "gateway_completion": 60},
}

# The name each measure goes by. A college that uses its own words for a measure (for example
# "Continued Belonging" for retention) lists them in ORGANIZATION_TERMS.
DEFAULT_TERMS: dict[str, str] = {
    "credit_completion": "Credit completion",
    "gateway_completion": "Gateway course completion",
    "persistence": "Persistence",
    "retention": "Retention",
    "continued_elsewhere": "Continued elsewhere",
    "time_to_credential": "Time to credential",
}
ORGANIZATION_TERMS: dict[str, dict[str, str]] = {
    "EXAMPLE_A": {},
}


def get_targets(organization: str | None) -> dict[str, float]:
    return TARGETS.get(organization or "", {})


def get_terms(organization: str | None) -> dict[str, str]:
    return {**DEFAULT_TERMS, **ORGANIZATION_TERMS.get(organization or "", {})}
