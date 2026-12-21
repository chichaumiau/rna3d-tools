# Changelog

## 0.1.0

- Package the Assemble2 NUCLSQ Java solver as a standalone JDK 17 CLI.
- Run against immutable control and restraint inputs and preserve the
  cycle residuals, reports, shift history and terminal coordinates.
- Handle exact convergence and reject invalid or degenerate inputs without
  publishing partial output.
- Verify the result against closed-form and independently reconstructed
  coordinate cases.
- Reconstruct the terminal coordinates once and retain the full cycle
  diagnostics. Paired tests measured a 1.81x end-to-end speedup.
