"""Deterministic AST Pre-Analyzer for Selenium Python source code."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TMP_DIR = PROJECT_ROOT / ".tmp"

LEGACY_FIND_PREFIXES = (
    "find_element_by_",
    "find_elements_by_",
)

BY_STRATEGIES = {
    "ID",
    "XPATH",
    "LINK_TEXT",
    "PARTIAL_LINK_TEXT",
    "NAME",
    "TAG_NAME",
    "CLASS_NAME",
    "CSS_SELECTOR",
}


def _get_dotted_name(node: ast.AST) -> str:
    """Resolve an AST Name/Attribute chain into a dotted string."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _get_dotted_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    if isinstance(node, ast.Call):
        return _get_dotted_name(node.func)
    return ""


def _extract_str_literal(node: ast.AST) -> str | None:
    """Return string value if AST node is a string Constant."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _extract_by_pair(arg0: ast.AST, arg1: ast.AST, line: int) -> dict[str, Any] | None:
    """Extract {strategy, value, line} if arg0 looks like By.<STRATEGY> and arg1 is a literal string."""
    dotted = _get_dotted_name(arg0)
    strategy = dotted.split(".")[-1] if dotted else ""
    if strategy in BY_STRATEGIES or dotted.startswith("By."):
        value = _extract_str_literal(arg1)
        if value is not None:
            return {"strategy": f"By.{strategy}", "value": value, "line": line}
    return None


class _SeleniumASTVisitor(ast.NodeVisitor):
    """Collect imports, Selenium pattern counts, locators, and assertions."""

    def __init__(self) -> None:
        self.imports: list[str] = []
        self.has_pytest = False
        self.patterns: dict[str, int] = {
            "webdriver_wait_count": 0,
            "action_chains_count": 0,
            "select_count": 0,
            "switch_to_count": 0,
            "execute_script_count": 0,
            "sleep_count": 0,
        }
        self.locators: list[dict[str, Any]] = []
        self._seen_locator_keys: set[tuple[str, str, int]] = set()
        self.assertions_count = 0

    def _add_locator(self, item: dict[str, Any] | None) -> None:
        if not item:
            return
        key = (item["strategy"], item["value"], item["line"])
        if key not in self._seen_locator_keys:
            self._seen_locator_keys.add(key)
            self.locators.append(item)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.imports.append(alias.name)
            if alias.name == "pytest" or alias.name.startswith("pytest."):
                self.has_pytest = True
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        mod = node.module or ""
        names = ", ".join(alias.name for alias in node.names)
        self.imports.append(f"from {mod} import {names}" if mod else names)
        if mod == "pytest" or mod.startswith("pytest."):
            self.has_pytest = True
        self.generic_visit(node)

    def visit_Assert(self, node: ast.Assert) -> None:
        self.assertions_count += 1
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr == "switch_to":
            self.patterns["switch_to_count"] += 1
        self.generic_visit(node)

    def visit_Tuple(self, node: ast.Tuple) -> None:
        if len(node.elts) == 2:
            self._add_locator(_extract_by_pair(node.elts[0], node.elts[1], node.lineno))
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        dotted = _get_dotted_name(node.func)
        short = dotted.split(".")[-1] if dotted else ""

        if short == "WebDriverWait":
            self.patterns["webdriver_wait_count"] += 1
        elif short == "ActionChains":
            self.patterns["action_chains_count"] += 1
        elif short == "Select":
            self.patterns["select_count"] += 1
        elif short in {"execute_script", "execute_async_script"}:
            self.patterns["execute_script_count"] += 1
        elif dotted == "time.sleep" or short == "sleep":
            self.patterns["sleep_count"] += 1

        # Count unittest-style assertions (self.assertEqual, self.assertTrue, etc.)
        if short.startswith("assert") and short != "assert":
            self.assertions_count += 1

        # Extract find_element(By.X, "val") / find_elements(By.X, "val")
        if short in {"find_element", "find_elements"} and len(node.args) >= 2:
            self._add_locator(_extract_by_pair(node.args[0], node.args[1], node.lineno))
        elif short.startswith(LEGACY_FIND_PREFIXES) and node.args:
            val = _extract_str_literal(node.args[0])
            if val is not None:
                strategy = short.replace("find_elements_by_", "").replace("find_element_by_", "")
                self._add_locator({"strategy": strategy, "value": val, "line": node.lineno})

        self.generic_visit(node)


def analyze_source(source_code: str, run_id: str | None = None) -> dict[str, Any]:
    """Parse Selenium Python code and return a SourceAnalysis dict."""
    analysis: dict[str, Any] = {
        "is_valid_python": False,
        "syntax_errors": [],
        "imports": [],
        "has_pytest": False,
        "detected_patterns": {
            "webdriver_wait_count": 0,
            "action_chains_count": 0,
            "select_count": 0,
            "switch_to_count": 0,
            "execute_script_count": 0,
            "sleep_count": 0,
        },
        "extracted_locators": [],
        "extracted_assertions_count": 0,
    }

    try:
        tree = ast.parse(source_code)
    except SyntaxError as exc:
        analysis["syntax_errors"].append(f"Line {exc.lineno}, col {exc.offset}: {exc.msg}")
        _save_tmp_analysis(analysis, run_id)
        return analysis

    visitor = _SeleniumASTVisitor()
    visitor.visit(tree)

    analysis["is_valid_python"] = True
    analysis["imports"] = visitor.imports
    analysis["has_pytest"] = visitor.has_pytest
    analysis["detected_patterns"] = visitor.patterns
    analysis["extracted_locators"] = visitor.locators
    analysis["extracted_assertions_count"] = visitor.assertions_count

    _save_tmp_analysis(analysis, run_id)
    return analysis


def _save_tmp_analysis(analysis: dict[str, Any], run_id: str | None) -> None:
    if not run_id:
        return
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    path = TMP_DIR / f"{run_id}_analysis.json"
    path.write_text(json.dumps(analysis, indent=2), encoding="utf-8")
