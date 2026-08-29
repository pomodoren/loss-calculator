# Related projects

The repository is split into three deliberately bounded projects:

- `loss-calculator/` contains the calculation library, CLI, and reference docs.
- `exposure-playground/` contains runnable examples, scenario inputs, generated outputs, and the
  country registry.
- `oxm-web/` contains the PostGIS-backed map and scenario dashboard.

The root `Makefile` retains convenience commands for running all three while they share this
workspace.
