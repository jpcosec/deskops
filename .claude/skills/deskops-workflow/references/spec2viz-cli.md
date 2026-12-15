# spec2viz (retired) — remission to specir

spec2viz is retired. Its command reference no longer lives here: diagrams now live with specir
(rendering, catalog composition/export) and sldb (validating specs, syncing specs/notations/
catalogs into a store, generating specs from a graph).

Read instead, in the specir repo (sibling checkout `../specir`):

- `skills/use-specir/SKILL.md` — the skill: who owns what, CLI taxonomy, Python API (`specir.visual`).
- `docs/spec2viz/correspondencia-cli.md` — every old spec2viz command and its equivalent.

| Old | Now |
|---|---|
| diagram render / lint / schema | `specir diagram render <spec.yml> --out <dir>`, `specir diagram lint`, `specir diagram schema` |
| diagram validate | `sldb notations validate <spec.yml>` (specir has no validate command) |
| catalog build | `specir catalog compose --config <catalog.yml> --store <store>`, and `specir catalog export --config <catalog.yml> --store <store> --out <dir>` for a static site |
| catalog sync / validate | `sldb notations sync --catalog <vistas.yml> [--check]` |
| diagram generate / from-graph | `sldb notations from-graph` |

Run `specir about` and `specir <group> <command> --help` to confirm flags.
