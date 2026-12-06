---
status: accepted
---
# Keep Prompt Border as the Context Rail's composer owner

OMP 19 removes the custom-editor seam that motivated ADR-0001, but still allows only one selected composer shape. Prompt Border owns its border and inside Context Rail together through a registered shape and composer hooks, so a separately selected rail shape cannot replace the border (or vice versa). Above- and below-composer rail placement may use widgets without changing that ownership. Use supported public APIs; any behavior they cannot preserve requires an explicit decision rather than silent degradation.

## Considered Options

- **Keep one Prompt Border owner** — selected; preserves inside-rail composition and independent rail configuration.
- **Split border and rail into separate shape owners** — rejected; shape selection is not compositional and the last selected shape would displace the other.
