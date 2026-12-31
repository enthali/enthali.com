---
name: syspilot.web-graph
description: >
  Content-graph validation and web impact analysis for a Markdown website:
  frontmatter references, hard references in text, and Impact-list checks
  against a branch diff.
---

# Web Graph

Run from the repository root (Python 3.11 or newer, standard library only):

```
python .syspilot/profiles/web-dev/skills/syspilot.web-graph/scripts/graph.py validate
python .syspilot/profiles/web-dev/skills/syspilot.web-graph/scripts/graph.py impact <id> [<id> ...]
python .syspilot/profiles/web-dev/skills/syspilot.web-graph/scripts/graph.py check --base development --impact <contract.md>
```

`--root` and `--ontology` override the repository root and the ontology file. The default ontology is `.syspilot/profiles/web-dev/ontology/web-ontology.toml`.

## Nodes

Every Markdown file under `content_roots` is parsed. A file with `id` or `type` in its frontmatter is a node. Frontmatter is a flat subset of YAML: `key: value` and single-line lists `key: [a, b]`. Anything else is reported as an error.

- `id`: lowercase letters, digits, and hyphens; unique.
- `type`: a type declared in the ontology.
- Reference fields declared for the type (for example `relates_to`, `assets`, `project`). Targets must exist and have an allowed type.
- `url` (optional): the site path, for example `/projekte/jarvis/`. Other files that contain it count as hard references. The hub's url `/` is not used as a text token, because it would match every page.
- Scalar fields `title` and `description` are accepted on every type (ontology `scalar_fields`). Any other undeclared field is an error.
- Assets: a sidecar `<name>.asset.md` with `type: asset` and `file: <path relative to the sidecar>`.

## validate

Reports parse errors, duplicate or invalid ids, unknown types, undeclared fields, dangling references, disallowed target types, a missing or non-unique hub, orphans (nodes not reachable from the hub), unused assets, missing asset files, and invalid `url` values. Exit code 0 means no problems.

## impact

Starts from the files of the given ids and follows two kinds of edges until nothing new appears:

1. Graph edges backwards: nodes that reference an affected node.
2. Hard references: files whose text contains the affected file's path, its `url`, or, for an asset image, its file name.

Output is the Impact list (``- `path` `` lines) for the Technical Writer to paste into the Change Contract.

The closure is deliberately broad. Example: changing one feature also lists its project, the hub, and the project's other pages, because each of them references the project. Reviewers decide whether a listed file is really affected; the check only requires that nothing is missing.

## check

Runs `validate`, then computes the same closure from the files changed against `--base` (tracked changes and untracked files). Every file in that closure must appear in the `### Impact` section of `--impact`. The contract file and everything under `contract_roots` are not part of the closure. Exit code 1 means findings; 2 means invalid input.

## Limits

- Hard references are found by text search. Pages are matched by path or `url`; a page without `url` is matched by its path only.
- Asset images are matched by file name, so give assets specific names.
- The check reports missing entries. It does not report stale entries in the Impact list.
- Markdown files under `content_roots` without `id` or `type` are skipped silently; they are not graph nodes.
