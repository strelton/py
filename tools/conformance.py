#!/usr/bin/env python3
import argparse
import ast
import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME_ROOT = ROOT / "packages" / "strelton" / "src"
SKIP_DIRS = {
    ".git",
    ".secrets",
    ".venv",
    "venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    ".uv",
    ".mypy_cache",
    ".ruff_cache",
}
FORBIDDEN_NAME_TOKENS = ("test", "spec", "mock")
FORBIDDEN_CALL_NAMES = {"eval", "exec"}
FORBIDDEN_CALL_ATTRS = {("pickle", "loads"), ("pickle", "load")}
FORBIDDEN_MODULES = {"subprocess"}


def iter_python_files(base: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(base.rglob("*.py")):
        try:
            parts = path.relative_to(ROOT).parts
        except ValueError:
            parts = path.parts
        if any(part in SKIP_DIRS for part in parts):
            continue
        files.append(path)
    return files


def is_runtime(path: Path) -> bool:
    try:
        path.relative_to(RUNTIME_ROOT)
        return True
    except ValueError:
        return False


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def check_path_names(path: Path) -> list[str]:
    problems: list[str] = []
    try:
        parts = path.relative_to(ROOT).parts
    except ValueError:
        parts = path.parts
    for part in parts:
        low = part.lower()
        for token in FORBIDDEN_NAME_TOKENS:
            if token in low:
                problems.append(
                    f"{rel(path)}: forbidden name token {token!r} in path component {part!r}"
                )
                break
    return problems


def check_comments(path: Path) -> list[str]:
    problems: list[str] = []
    with path.open("rb") as handle:
        try:
            tokens = list(tokenize.tokenize(handle.readline))
        except (tokenize.TokenError, IndentationError, SyntaxError) as exc:
            return [f"{rel(path)}: tokenize error: {exc}"]
    for token in tokens:
        if token.type != tokenize.COMMENT:
            continue
        if token.start[0] == 1 and token.string.startswith("#!"):
            continue
        problems.append(f"{rel(path)}:{token.start[0]}: comment token {token.string!r}")
    return problems


def check_docstrings(path: Path, tree: ast.AST) -> list[str]:
    problems: list[str] = []
    containers = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    for node in ast.walk(tree):
        if not isinstance(node, containers):
            continue
        body = getattr(node, "body", [])
        if not body:
            continue
        first = body[0]
        if (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
        ):
            problems.append(f"{rel(path)}:{first.lineno}: docstring")
    return problems


def imported_top_names(tree: ast.AST) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                continue
            if node.module:
                names.add(node.module.split(".")[0])
    return names


def check_forbidden_calls(path: Path, tree: ast.AST) -> list[str]:
    problems: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id in FORBIDDEN_CALL_NAMES:
            problems.append(f"{rel(path)}:{node.lineno}: forbidden call {func.id}()")
        if (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and (func.value.id, func.attr) in FORBIDDEN_CALL_ATTRS
        ):
            problems.append(
                f"{rel(path)}:{node.lineno}: forbidden call {func.value.id}.{func.attr}()"
            )
    for name in sorted(imported_top_names(tree) & FORBIDDEN_MODULES):
        problems.append(f"{rel(path)}: forbidden module import {name!r} in runtime package")
    return problems


def check_imports(path: Path, tree: ast.AST) -> list[str]:
    problems: list[str] = []
    stdlib = getattr(sys, "stdlib_module_names", frozenset())
    for node in ast.walk(tree):
        modules: list[str] = []
        if isinstance(node, ast.Import):
            modules = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                continue
            if node.module:
                modules = [node.module.split(".")[0]]
        for name in modules:
            if name in stdlib or name in {"strelton", "__future__"}:
                continue
            problems.append(
                f"{rel(path)}:{node.lineno}: third-party import {name!r} in runtime package"
            )
    return problems


def collect_all(tree: ast.Module) -> set[str] | None:
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__all__":
                    try:
                        value = ast.literal_eval(node.value)
                    except (ValueError, SyntaxError):
                        return None
                    if isinstance(value, (list, tuple)):
                        return {str(item) for item in value}
    return None


def is_public(name: str) -> bool:
    return not name.startswith("_")


def check_public_api(path: Path, tree: ast.Module) -> list[str]:
    problems: list[str] = []
    exported = collect_all(tree)
    public_defs = [
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and is_public(node.name)
    ]
    public_assigns = [
        target.id
        for node in tree.body
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name) and is_public(target.id) and target.id != "__all__"
    ]
    public_assigns += [
        node.target.id
        for node in tree.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and is_public(node.target.id)
    ]
    if (public_defs or public_assigns) and exported is None:
        problems.append(f"{rel(path)}: missing __all__ for public symbols")
        exported = set()
    if exported is None:
        return problems
    for node in public_defs:
        if node.name not in exported:
            problems.append(
                f"{rel(path)}:{node.lineno}: public symbol {node.name!r} missing from __all__"
            )
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.returns is None:
                problems.append(
                    f"{rel(path)}:{node.lineno}: public function {node.name!r} "
                    "missing return annotation"
                )
            for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
                if arg.arg in {"self", "cls"}:
                    continue
                if arg.annotation is None:
                    problems.append(
                        f"{rel(path)}:{node.lineno}: public function {node.name!r} "
                        f"argument {arg.arg!r} untyped"
                    )
    for name in public_assigns:
        if name not in exported:
            problems.append(f"{rel(path)}: public name {name!r} missing from __all__")
    return problems


def check_file(path: Path) -> list[str]:
    problems = check_path_names(path)
    problems += check_comments(path)
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
    except (SyntaxError, UnicodeDecodeError) as exc:
        problems.append(f"{rel(path)}: parse error: {exc}")
        return problems
    problems += check_docstrings(path, tree)
    if is_runtime(path):
        problems += check_forbidden_calls(path, tree)
        problems += check_imports(path, tree)
        problems += check_public_api(path, tree)
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="conformance")
    parser.add_argument("paths", nargs="*")
    args = parser.parse_args(argv)
    bases = [Path(p).resolve() for p in args.paths] if args.paths else [ROOT]
    files: list[Path] = []
    for base in bases:
        if base.is_file():
            files.append(base)
        else:
            files.extend(iter_python_files(base))
    problems: list[str] = []
    for path in files:
        problems.extend(check_file(path))
    for problem in problems:
        print(problem)
    print(f"conformance: {len(files)} files, {len(problems)} problems")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
