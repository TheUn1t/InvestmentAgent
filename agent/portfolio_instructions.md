# Portfolio rules

Rank eligible candidates by normalized priority: `(score / 100) × (confidence /
100) × portfolio_fit × risk_adjustment`. Apply position and sector headroom
against the post-contribution total (including cash), and reserve and
per-security contribution limits against new capital. Block additional
exposure where a limit would be exceeded; report inherited breaches without
selling. Retain unfunded or rounded-down residual in cash. Explain each
purchase and reconcile exact monetary amounts before accepting the plan.

See [implementation decisions](../docs/implementation-decisions.md) for fit,
the ETF exposure bucket and allocation algorithm.
