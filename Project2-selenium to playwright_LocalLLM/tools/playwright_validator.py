"""Deterministic Syntax, Lint, Locator & Assertion Validator for generated Playwright Python code."""

from __future__ import annotations

import ast
import re
from typing import Any

SELENIUM_REMNANT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^\s*(?:from|import)\s+selenium\b", re.MULTILINE), "Leftover selenium import"),
    (re.compile(r"\bWebDriverWait\s*\("), "Leftover WebDriverWait call"),
    (re.compile(r"\bActionChains\s*\("), "Leftover ActionChains call"),
    (re.compile(r"\bexpected_conditions\b|\bEC\.\w+"), "Leftover expected_conditions reference"),
    (re.compile(r"\bwebdriver\.(?:Chrome|Firefox|Edge|Safari|Remote)\b"), "Leftover Selenium webdriver initialization"),
    (re.compile(r"\bBy\.(?:ID|XPATH|CSS_SELECTOR|NAME|CLASS_NAME|TAG_NAME|LINK_TEXT|PARTIAL_LINK_TEXT)\b"), "Leftover Selenium By locator"),
    (re.compile(r"\.find_element(?:s)?\s*\("), "Leftover Selenium find_element(s) call"),
]

JS_CAMELCASE_HALLUCINATIONS: dict[str, str] = {
    "toBeVisible": "to_be_visible",
    "toBeHidden": "to_be_hidden",
    "toHaveText": "to_have_text",
    "toContainText": "to_contain_text",
    "toHaveURL": "to_have_url",
    "toHaveTitle": "to_have_title",
    "toHaveValue": "to_have_value",
    "toBeChecked": "to_be_checked",
    "toBeEnabled": "to_be_enabled",
    "toBeDisabled": "to_be_disabled",
    "waitForSelector": "wait_for_selector",
    "waitForLoadState": "wait_for_load_state",
    "getByRole": "get_by_role",
    "getByText": "get_by_text",
    "getByLabel": "get_by_label",
    "getByPlaceholder": "get_by_placeholder",
    "getByTestId": "get_by_test_id",
}


def _strip_comments(code: str) -> str:
    """Return code lines with full-line comments blanked while preserving line numbers."""
    out_lines: list[str] = []
    for line in code.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#"):
            out_lines.append("")
        else:
            out_lines.append(line)
    return "\n".join(out_lines)


def _count_converted_assertions(tree: ast.AST) -> int:
    """Count Python assert statements and Playwright expect(...) calls."""
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            count += 1
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id == "expect":
                count += 1
            elif isinstance(func, ast.Attribute) and func.attr == "expect":
                count += 1
    return count


def _check_locator_integrity(converted_code: str, extracted_locators: list[dict[str, Any]]) -> tuple[bool, list[str]]:
    """Verify every extracted literal locator value appears in the converted code."""
    missing: list[str] = []
    seen: set[str] = set()
    normalized_code = re.sub(r"""=['"]([^'"]+)['"]""", r"=\1", converted_code)
    for loc in extracted_locators:
        val = loc.get("value", "")
        if not val or val in seen:
            continue
        seen.add(val)
        # Check raw value, quote-normalized variants, or unquoted CSS attribute form (e.g. button[type=submit])
        alt_single = val.replace('"', "'")
        alt_double = val.replace("'", '"')
        alt_unquoted = re.sub(r"""=['"]([^'"]+)['"]""", r"=\1", val)
        if (
            val not in converted_code
            and alt_single not in converted_code
            and alt_double not in converted_code
            and alt_unquoted not in normalized_code
        ):
            missing.append(f"{loc.get('strategy', 'LOCATOR')}: {val}")
    return len(missing) == 0, missing


def extract_todo_items(converted_code: str) -> list[dict[str, Any]]:
    """Extract # TODO(manual-review) comments from generated code."""
    items: list[dict[str, Any]] = []
    for idx, line in enumerate(converted_code.splitlines(), start=1):
        if "TODO(manual-review)" in line or "# TODO:" in line:
            items.append(
                {
                    "line": idx,
                    "pattern": "Manual Review Annotation",
                    "reason": line.strip().lstrip("#").strip(),
                    "suggestion": "Verify this step manually before running tests.",
                }
            )
    return items


def validate_playwright_code(
    converted_code: str,
    source_analysis: dict[str, Any],
    target_api: str,
    target_framework: str,
) -> dict[str, Any]:
    """Run syntax, lint, API/framework parity, locator integrity, and assertion parity checks."""
    lint_warnings: list[dict[str, Any]] = []
    syntax_valid = False
    syntax_error: str | None = None
    assertion_count_source = int(source_analysis.get("extracted_assertions_count", 0))
    assertion_count_converted = 0

    if not converted_code.strip():
        return {
            "syntax_valid": False,
            "syntax_error": "Generated Playwright code is empty.",
            "lint_warnings": [{"line": None, "code": "PW000", "message": "Empty output generated."}],
            "locator_integrity_passed": False,
            "missing_locators": [loc.get("value", "") for loc in source_analysis.get("extracted_locators", [])],
            "assertion_count_source": assertion_count_source,
            "assertion_count_converted": 0,
        }

    # 1. Syntax check via ast.parse
    tree: ast.AST | None = None
    try:
        tree = ast.parse(converted_code)
        syntax_valid = True
        assertion_count_converted = _count_converted_assertions(tree)
    except SyntaxError as exc:
        syntax_error = f"Line {exc.lineno}, col {exc.offset}: {exc.msg}"

    code_no_comments = _strip_comments(converted_code)

    # 2. Selenium remnants check (PW001)
    for pattern, msg in SELENIUM_REMNANT_PATTERNS:
        for match in pattern.finditer(code_no_comments):
            line_no = code_no_comments[: match.start()].count("\n") + 1
            lint_warnings.append({"line": line_no, "code": "PW001", "message": msg})

    # 3. JS camelCase hallucination check (PW002)
    for js_name, py_name in JS_CAMELCASE_HALLUCINATIONS.items():
        for match in re.finditer(rf"\b{js_name}\b", code_no_comments):
            line_no = code_no_comments[: match.start()].count("\n") + 1
            lint_warnings.append(
                {
                    "line": line_no,
                    "code": "PW002",
                    "message": f"JavaScript camelCase '{js_name}' used instead of Python snake_case '{py_name}'.",
                }
            )

    # 4. Sync / Async consistency checks (PW003 / PW004)
    if target_api == "async":
        if "playwright.async_api" not in code_no_comments:
            lint_warnings.append(
                {"line": None, "code": "PW003", "message": "Expected 'playwright.async_api' import for async target."}
            )
        if "async def " not in code_no_comments or "await " not in code_no_comments:
            lint_warnings.append(
                {"line": None, "code": "PW003", "message": "Async target requires 'async def' and 'await' calls."}
            )
    else:
        if "playwright.sync_api" not in code_no_comments:
            lint_warnings.append(
                {"line": None, "code": "PW004", "message": "Expected 'playwright.sync_api' import for sync target."}
            )
        if "async_playwright" in code_no_comments:
            lint_warnings.append(
                {"line": None, "code": "PW004", "message": "Found 'async_playwright' while target_api is 'sync'."}
            )

    # 5. Framework parity checks (PW005 / PW006)
    if target_framework == "standalone":
        expected_ctx = "async_playwright" if target_api == "async" else "sync_playwright"
        if expected_ctx not in code_no_comments:
            lint_warnings.append(
                {
                    "line": None,
                    "code": "PW005",
                    "message": f"Standalone target should initialize '{expected_ctx}()'.",
                }
            )
    elif target_framework == "pytest-playwright":
        if "def test_" not in code_no_comments and "async def test_" not in code_no_comments:
            lint_warnings.append(
                {
                    "line": None,
                    "code": "PW006",
                    "message": "pytest-playwright target has no 'test_*' function.",
                }
            )

    # 6. Locator integrity check
    locator_ok, missing_locators = _check_locator_integrity(
        converted_code, source_analysis.get("extracted_locators", [])
    )

    # 7. Assertion parity check (PW007)
    if syntax_valid and assertion_count_converted < assertion_count_source:
        lint_warnings.append(
            {
                "line": None,
                "code": "PW007",
                "message": (
                    f"Assertion count dropped: source had {assertion_count_source}, "
                    f"converted has {assertion_count_converted}."
                ),
            }
        )

    # 8. Common 7B/CodeLlama Playwright Python hallucination checks (PW008 - PW010)
    hallucination_patterns: list[tuple[re.Pattern[str], str, str]] = [
        (
            re.compile(r"pytest\.get_fixture_value|@pytest\.mark\.parametrize\s*\(\s*['\"]page['\"]"),
            "PW008",
            "Invalid pytest-playwright 'page' fixture wrapper; pass 'page: Page' directly to test functions.",
        ),
        (
            re.compile(r"expect\s*\(\s*page\.(?:title|url)\s*\)|\.to_contain\s*\("),
            "PW009",
            "Invalid Playwright Python expect usage; use expect(page).to_have_title(...) / to_have_url(...) / .to_contain_text(...).",
        ),
        (
            re.compile(r"""['"]name=[A-Za-z0-9_.-]+['"]"""),
            "PW010",
            "Invalid selector 'name=...'; use CSS attribute selector \"[name='...']\".",
        ),
        (
            re.compile(r"\.send_keys\s*\("),
            "PW011",
            "Leftover Selenium '.send_keys(...)'; use Playwright '.fill(...)' or '.press(...)'.",
        ),
        (
            re.compile(r"\bpage\.url\s*\(\s*\)"),
            "PW012",
            "Invalid 'page.url()' call; in Playwright Python 'page.url' is a property.",
        ),
        (
            re.compile(r"\.is_displayed\s*\("),
            "PW013",
            "Leftover Selenium '.is_displayed()'; use Playwright '.is_visible()' or 'expect(...).to_be_visible()'.",
        ),
        (
            re.compile(r"\.set_window_size\s*\("),
            "PW014",
            "Invalid 'set_window_size(...)'; use 'page.set_viewport_size({\"width\": w, \"height\": h})'.",
        ),
    ]
    for pattern, code, msg in hallucination_patterns:
        for match in pattern.finditer(code_no_comments):
            line_no = code_no_comments[: match.start()].count("\n") + 1
            lint_warnings.append({"line": line_no, "code": code, "message": msg})

    return {
        "syntax_valid": syntax_valid,
        "syntax_error": syntax_error,
        "lint_warnings": lint_warnings,
        "locator_integrity_passed": locator_ok,
        "missing_locators": missing_locators,
        "assertion_count_source": assertion_count_source,
        "assertion_count_converted": assertion_count_converted,
    }


def needs_repair(validation: dict[str, Any]) -> bool:
    """Return True if validation found critical errors worth a 1-step LLM repair pass."""
    if not validation.get("syntax_valid"):
        return True
    if not validation.get("locator_integrity_passed"):
        return True
    critical_codes = {
        "PW001", "PW002", "PW003", "PW004", "PW005", "PW007",
        "PW008", "PW009", "PW010", "PW011", "PW012", "PW013", "PW014",
    }
    return any(w.get("code") in critical_codes for w in validation.get("lint_warnings", []))
