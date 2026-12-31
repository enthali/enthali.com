#!/usr/bin/env python3
"""Content-graph checks and impact analysis for the web-dev profile.

Standard library only; needs Python 3.11 or newer for tomllib.

  validate                          check the graph in the working tree
  impact <id> [<id> ...]            print the Impact list for the given node ids
  check --base <ref> --impact FILE  validate, then compare the branch diff with
                                    the ### Impact list in FILE
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_ONTOLOGY = Path(".syspilot/profiles/web-dev/ontology/web-ontology.toml")
ID_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]*")
KEY_PATTERN = re.compile(r"([A-Za-z_][A-Za-z0-9_]*):(.*)")
IMPACT_ITEM = re.compile(r"- `([^`]+)`")


class GraphError(Exception):
    """Input that cannot be read as part of the graph or the contract."""


@dataclass
class Node:
    id: str
    type: str
    file: str
    refs: dict[str, list[str]] = field(default_factory=dict)
    url: str | None = None
    asset_file: str | None = None


@dataclass
class Graph:
    hub: str
    nodes: dict[str, Node] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    reverse: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    by_file: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    tokens: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))


def unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_value(raw: str, where: str) -> str | list[str]:
    raw = raw.strip()
    if raw.startswith("["):
        if not raw.endswith("]"):
            raise GraphError(f"{where}: list must fit on one line")
        return [unquote(item.strip()) for item in raw[1:-1].split(",") if item.strip()]
    return unquote(raw)


def parse_frontmatter(text: str, where: str) -> dict[str, str | list[str]] | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        raise GraphError(f"{where}: frontmatter is not closed")
    data: dict[str, str | list[str]] = {}
    for index in range(1, end):
        line = lines[index]
        if not line.strip():
            continue
        match = KEY_PATTERN.fullmatch(line)
        if match is None:
            raise GraphError(f"{where}:{index + 1}: only 'key: value' and 'key: [a, b]' are supported")
        data[match.group(1)] = parse_value(match.group(2), f"{where}:{index + 1}")
    return data


def as_list(value: str | list[str]) -> list[str]:
    if isinstance(value, list):
        return [item for item in value if item]
    return [value] if value else []


def resolve_asset(root: Path, sidecar: Path, rel: str, value: object, problems: list[str]) -> str | None:
    if not isinstance(value, str) or not value:
        problems.append(f"{rel}: asset needs a file field")
        return None
    target = (sidecar.parent / value).resolve()
    if not target.is_file():
        problems.append(f"{rel}: asset file not found: {value}")
        return None
    try:
        return target.relative_to(root).as_posix()
    except ValueError:
        problems.append(f"{rel}: asset file lies outside the repository: {value}")
        return None


def build_node(root: Path, path: Path, rel: str, front: dict, ontology: dict, problems: list[str]) -> Node | None:
    types = ontology["types"]
    scalar_fields = set(ontology.get("scalar_fields", []))
    node_id, node_type = front.get("id"), front.get("type")
    if not isinstance(node_id, str) or not ID_PATTERN.fullmatch(node_id):
        problems.append(f"{rel}: id must use lowercase letters, digits, and hyphens")
        return None
    if not isinstance(node_type, str) or node_type not in types:
        problems.append(f"{rel}: unknown type {node_type!r}")
        return None
    node = Node(id=node_id, type=node_type, file=rel)
    allowed = types[node_type].get("refs", {})
    for key, value in front.items():
        if key in ("id", "type") or key in scalar_fields or (key == "file" and node_type == "asset"):
            continue
        if key == "url":
            if isinstance(value, str) and value.startswith("/"):
                node.url = value
            else:
                problems.append(f"{rel}: url must be a site path such as /projekte/x/")
        elif key in allowed:
            node.refs[key] = as_list(value)
        else:
            problems.append(f"{rel}: field {key!r} is not allowed on type {node_type!r}")
    if node_type == "asset":
        node.asset_file = resolve_asset(root, path, rel, front.get("file"), problems)
    return node


def index_graph(graph: Graph) -> None:
    for node in graph.nodes.values():
        graph.by_file[node.file].append(node.id)
        # The root URL "/" occurs in almost every text, so it is not used as a hard-reference token.
        if node.url and node.url != "/":
            graph.tokens[node.file].add(node.url)
        if node.asset_file:
            graph.by_file[node.asset_file].append(node.id)
            graph.tokens[node.asset_file].add(Path(node.asset_file).name)
        for targets in node.refs.values():
            for target in targets:
                if target in graph.nodes:
                    graph.reverse[target].add(node.id)


def load_graph(root: Path, ontology: dict) -> Graph:
    graph = Graph(hub=ontology["hub"])
    for content_root in ontology["content_roots"]:
        base = root / content_root
        if not base.is_dir():
            graph.problems.append(f"content root not found: {content_root}")
            continue
        for path in sorted(base.rglob("*.md")):
            rel = path.relative_to(root).as_posix()
            try:
                front = parse_frontmatter(path.read_text(encoding="utf-8"), rel)
            except (OSError, UnicodeDecodeError) as error:
                graph.problems.append(f"{rel}: cannot read: {error}")
                continue
            except GraphError as error:
                graph.problems.append(str(error))
                continue
            if front is None or not ({"id", "type"} & front.keys()):
                continue
            node = build_node(root, path, rel, front, ontology, graph.problems)
            if node is None:
                continue
            if node.id in graph.nodes:
                graph.problems.append(f"{rel}: duplicate id {node.id!r} (also in {graph.nodes[node.id].file})")
                continue
            graph.nodes[node.id] = node
    index_graph(graph)
    return graph


def reachable_from(graph: Graph) -> set[str]:
    if graph.hub not in graph.nodes:
        return set()
    seen = {graph.hub}
    queue = deque([graph.hub])
    while queue:
        for targets in graph.nodes[queue.popleft()].refs.values():
            for target in targets:
                if target in graph.nodes and target not in seen:
                    seen.add(target)
                    queue.append(target)
    return seen


def validate_graph(graph: Graph, types: dict) -> list[str]:
    problems = list(graph.problems)
    hub = graph.nodes.get(graph.hub)
    if hub is None or hub.type != "hub":
        problems.append(f"hub {graph.hub!r} is missing or is not of type 'hub'")
    hubs = sorted(node.file for node in graph.nodes.values() if node.type == "hub")
    if len(hubs) > 1:
        problems.append(f"more than one hub node: {', '.join(hubs)}")
    for node in graph.nodes.values():
        allowed = types[node.type].get("refs", {})
        for key, targets in node.refs.items():
            for target in targets:
                if target not in graph.nodes:
                    problems.append(f"{node.file}: {key} -> {target}: no node has this id")
                elif graph.nodes[target].type not in allowed[key]:
                    problems.append(
                        f"{node.file}: {key} -> {target}: type {graph.nodes[target].type!r} is not allowed here"
                    )
    reachable = reachable_from(graph)
    for node in graph.nodes.values():
        if node.type == "asset":
            if not graph.reverse.get(node.id):
                problems.append(f"{node.file}: asset is not used by any node")
        elif hub is not None and node.id not in reachable:
            problems.append(f"{node.file}: not reachable from the hub (orphan)")
    return problems


def reverse_closure(ids: list[str], reverse: dict[str, set[str]]) -> set[str]:
    seen = set(ids)
    queue = deque(ids)
    while queue:
        for source in reverse.get(queue.popleft(), ()):
            if source not in seen:
                seen.add(source)
                queue.append(source)
    return seen


def mentions(text: str, token: str) -> bool:
    # A site path ends with "/" and may be followed by index.html, but not by a longer path:
    # "/projekte/x/" matches "https://host/projekte/x/index.html", not "/projekte/x/seite/".
    left = r"(?<![\w-])" if re.match(r"\w", token[0]) else ""
    if token.endswith("/"):
        right = r"(?:index\.html?)?(?![\w/-])"
    elif re.match(r"\w", token[-1]):
        right = r"(?![\w-])"
    else:
        right = ""
    return re.search(f"{left}{re.escape(token)}{right}", text) is not None


def affected_files(seeds: set[str], graph: Graph, corpus: dict[str, str]) -> set[str]:
    affected: set[str] = set()
    queue = deque(sorted(seeds))
    while queue:
        rel = queue.popleft()
        if rel in affected:
            continue
        affected.add(rel)
        for node_id in reverse_closure(graph.by_file.get(rel, []), graph.reverse):
            queue.append(graph.nodes[node_id].file)
        tokens = {rel, *graph.tokens.get(rel, ())}
        for other, text in corpus.items():
            if other != rel and other not in affected and any(mentions(text, token) for token in tokens):
                queue.append(other)
    return affected


def git(root: Path, *args: str) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", check=False
    )
    if result.returncode != 0:
        raise GraphError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return [line for line in result.stdout.splitlines() if line]


def load_corpus(root: Path, excluded_roots: list[str]) -> dict[str, str]:
    excluded = tuple(f"{item.rstrip('/')}/" for item in excluded_roots)
    corpus: dict[str, str] = {}
    for rel in git(root, "ls-files", "--cached", "--others", "--exclude-standard"):
        if rel.startswith(excluded):
            continue
        try:
            corpus[rel] = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    return corpus


def read_impact(path: Path) -> set[str]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as error:
        raise GraphError(f"cannot read {path}: {error}") from error
    start = next((i for i, line in enumerate(lines) if line.strip() == "### Impact"), None)
    if start is None:
        raise GraphError(f"{path}: no '### Impact' section")
    listed: set[str] = set()
    for line in lines[start + 1:]:
        if line.startswith("#"):
            break
        match = IMPACT_ITEM.fullmatch(line.strip())
        if match:
            listed.add(match.group(1))
    return listed


def report(problems: list[str]) -> int:
    for problem in problems:
        print(problem)
    if problems:
        print(f"{len(problems)} problem(s)")
        return 1
    print("OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root (default: current directory)")
    parser.add_argument("--ontology", type=Path, help=f"ontology file (default: {DEFAULT_ONTOLOGY.as_posix()} under the root)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate", help="check the graph in the working tree")
    impact = commands.add_parser("impact", help="print the Impact list for node ids")
    impact.add_argument("ids", nargs="+")
    check = commands.add_parser("check", help="compare the branch diff with an Impact list")
    check.add_argument("--base", required=True, help="git ref to compare against, e.g. development")
    check.add_argument("--impact", required=True, type=Path, help="Change Contract with a ### Impact section")
    args = parser.parse_args(argv)

    try:
        root = args.root.resolve()
        ontology_path = args.ontology.resolve() if args.ontology else root / DEFAULT_ONTOLOGY
        ontology = tomllib.loads(ontology_path.read_text(encoding="utf-8"))
        graph = load_graph(root, ontology)
        if args.command == "validate":
            return report(validate_graph(graph, ontology["types"]))

        corpus = load_corpus(root, ontology.get("contract_roots", []))
        if args.command == "impact":
            seeds: set[str] = set()
            for node_id in args.ids:
                if node_id not in graph.nodes:
                    raise GraphError(f"no node with id {node_id!r}")
                node = graph.nodes[node_id]
                seeds.add(node.file)
                if node.asset_file:
                    seeds.add(node.asset_file)
            for rel in sorted(affected_files(seeds, graph, corpus)):
                print(f"- `{rel}`")
            return 0

        contract_path = args.impact.resolve()
        contract = contract_path.relative_to(root).as_posix()
        corpus.pop(contract, None)
        contract_roots = tuple(f"{item.rstrip('/')}/" for item in ontology.get("contract_roots", []))
        changed = set(git(root, "diff", "--name-only", "--relative", args.base))
        changed |= set(git(root, "ls-files", "--others", "--exclude-standard"))
        changed = {rel for rel in changed if rel != contract and not rel.startswith(contract_roots)}
        required = affected_files(changed, graph, corpus) - {contract}
        problems = validate_graph(graph, ontology["types"])
        problems += [f"not in the Impact list: {rel}" for rel in sorted(required - read_impact(contract_path))]
        return report(problems)
    except (OSError, KeyError, ValueError, tomllib.TOMLDecodeError, GraphError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
