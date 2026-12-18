---
atoms:
- id: atom-protoatoms-are-free-atoms-captured-before-typing
  role: documents
- id: atom-typing-a-protoatom-keeps-a-redirect-stub
  role: documents
- id: atom-atom-folder-axis-is-one-configurable-tag-namespace
  role: documents
- id: atom-atom-lifecycle-includes-validate-and-delete-with-inbound-reference-guard
  role: documents
- id: atom-atom-lifecycle-is-complete-create-from-source-split-merge
  role: documents
---
# Atoms

Source atoms are declared in the YAML frontmatter.

## What an atom is

An atom represents a curated raw answer to a single knowledge question, written as one stable unit. 

*(Note: The rule restricting atoms to exactly one 5WH1+ question, chosen from `what, why, how, how_not, when, where, for_whom`, is enforced by the `AtomDoc` model in code.)*

You create an atom with `deskops add atom`.

```bash
$ deskops add atom --title "Example knowledge" \
  --five-wh-one-plus what \
  --answer "This is the answer." \
  --tags topic:atoms

Created atom atom-example-knowledge
Path: <repo>/desk/atoms/atom-example-knowledge.md
```

A domain tag such as `domain:manual.docs` needs a written crossroad for every level of its path, and `deskops list atoms --axis-value <value>` filters atoms by the folder-axis namespace. `docs/operator-manual.md` ("Namespaces and the domain parents") has tested examples.

## Tag namespaces and the folder axis

Atoms use namespaced semantic tags for retrieval and grouping (`namespace:value`). The namespaces are controlled but extensible. 

When creating tags, you must use a namespace the desk's store declares in `.sldb/store.yaml` (`tag_namespaces`, such as `system`, `topic`, `layer` or `domain`). Each entry carries what it means for who tags as SKOS notes: `definition`, `scope_note` (when to use it and when not) and `examples`. `sldb tags namespaces` lists them.

### Who checks the namespaces and the domain parents

sldb does, as its rule family `builtin:tag_namespace:<name>` (sldb `docs/architecture/tags.md`). The namespaces live only in `.sldb/store.yaml` (`tag_namespaces`): `domain` is anchored by `CrossroadDoc.path` with `value: bare` (the crossroad of path `a.b` anchors `domain:a.b`), the flat namespaces (`host`, `workspace`, `artifact`, `source`) are not hierarchical, and `tag_models: [AtomDoc, ProtoAtomDoc, TaskDoc]` limits the checks to those models. `deskops init` declares the package's namespaces (`tag_namespaces` of `deskops/data/desk_declaration.yaml`); `deskops atoms add-namespace` adds one with its notes. A desk that still has the old `desk/atoms/tag-namespaces.yaml` gets its entries merged into the declaration, as SKOS notes, by `deskops desk update --apply`; the file is kept, because a repo may build from it, and its notes keep winning on each update. `deskops desk update` reports `- Tag namespace declaration: .sldb/store.yaml is not up to date` while the declaration differs.

- `deskops atoms validate` reports sldb's findings in the same words as before: `Unknown atom tag namespace '<ns>' for tag '<tag>'.` and `no written crossroad for domain path '<path>'`. They come from `sldb.api.tag_check`, so only documents the store tracks have them: a file written by hand is checked once `deskops desk update --apply` tracks it. `sldb stores check` and `deskops doctor` report the same findings.
- Creating an atom or a protoatom with an undeclared namespace or a domain without its crossroad is refused by sldb before anything is written (`on_write`): `Refused by the store's rules:` and each finding with its fix (exit 1). Creating a crossroad still checks its parent in deskops first (`Write the parent first: no written crossroad for <paths>. ...`).
- A desk without a store (`deskops desk install`), or whose store declares no namespaces, checks neither namespaces nor domain parents.

Desks can declare one tag namespace as the physical folder axis for atoms by setting `atom_folder_axis` in `desk/config.json`. The default is `null`, keeping atoms in a flat layout under `desk/atoms/`; the scaffolded `desk/config.json` does not set it. The value must be a namespace the store declares.
- Only the axis namespace decides folder placement; all other tags are preserved but do not affect paths.
- An atom with exactly one `axis:<value>` tag is placed under `desk/atoms/<value-as-folders>/` (e.g. dot-notation values like `mepu.licitaciones` become `mepu/licitaciones/`); the folder is sldb's `tag_folder`. A tag value with an empty segment (`a..b`, `a.`) is refused by the atom model, so it never reaches the folder.
- An atom with multiple values of the axis namespace is rejected with an explicit error to maintain deterministic physical placement.
- Atoms without an axis tag stay flat.

### Adding a tag namespace

If existing namespaces do not cover the required knowledge grouping, you can add a new namespace to the registry. The namespace must match `^[a-z][a-z0-9_]*$`.

```bash
$ deskops atoms add-namespace myns \
  --meaning "What this namespace means" \
  --use-when "When to use it" \
  --do-not-use-when "When to use an existing one instead" \
  --example "myns:example"

Added atom tag namespace myns
Path: <repo>/.sldb/store.yaml
```

## Lifecycle operations

The atom lifecycle is complete with support for validation, deletion, splitting, and merging.

### Validation
`deskops atoms validate` checks atom integrity and lifecycle safety.

```bash
$ deskops atoms validate --all

Atom: atom-example-knowledge
Path: desk/atoms/atoms/atom-example-knowledge.md
- valid
```

### Deletion with inbound-reference guard
`deskops atoms delete` removes an atom and untracks it from the store, but only when no inbound references exist. 

```bash
$ deskops atoms delete atom-example-knowledge

Deleted atom atom-example-knowledge
Path: desk/atoms/atoms/atom-example-knowledge.md
Store untracked: yes
```
*(Use `--force` to delete even when inbound references exist.)*

### Split, Merge, and Create-from-source
- **Split**: Divides one atom into new atoms while keeping the original as a redirect stub (provenance-safe rerouting, inbound-reference guard).
- **Merge**: Merges a source atom into an existing target atom, rewriting inbound references and preserving provenance.
- **Create-from-source**: Creates an atom from a pill, graph finding, or diagram source, maintaining exact provenance back to the source surface.

These mutating operations run directly and block on ambiguity unless forced.
