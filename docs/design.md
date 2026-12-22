# Engineering decisions
- **Semantic layer:** explicit metric definitions avoid ambiguous business calculations. Every metric currently uses completed orders.
- **Compilation boundary:** identifiers derive only from a catalog, filter values are bound parameters. Arbitrary SQL never enters the execution method.
- **Defense in depth:** read-only connection plus query-only mode, authorizer and instruction budget limit unintended query effects. This is defense-in-depth for a trusted local demonstration, not a security-certified sandbox.
- **Money:** store sums as integer cents; convert display results to USD. AVG is rounded for display.
- **Extensions:** version the semantic layer, add real identity-based table policies, separately benchmark rule-vs-LLM plans, implement visualization and support multi-turn disambiguation.
