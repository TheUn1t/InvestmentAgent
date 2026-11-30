# Analysis and reporting contracts

The `prompts/` files are reference contracts for a potential future analysis
adapter. V1 does not load or execute prompts. Application code produces scores,
confidence, risk, ranking, allocation, validation and presentation from
synthetic evidence and the strategy configuration.

- [Workflow](workflow.md)
- [Scoring](scoring_instructions.md) and [portfolio rules](portfolio_instructions.md)
- [Output schema](output_schema.json) and [illustrative output](examples/sample_recommendation.json)

Important claims must reference their underlying evidence. Inputs, evidence,
interpretation, recommendations and actions have distinct roles. A future
adapter may explain evidence, but its responses are untrusted annotations and
cannot override deterministic calculations or constraints.
