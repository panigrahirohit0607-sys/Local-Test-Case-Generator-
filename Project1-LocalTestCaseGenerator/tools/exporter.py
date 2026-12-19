"""Layer 3 Tool: Deterministic formatters/exporters for validated TestCaseSuite payloads."""

from __future__ import annotations

import csv
import io
import json
from typing import Any


def to_markdown(suite: dict[str, Any]) -> str:
    """Render a validated TestCaseSuite into clean, readable Markdown."""
    lines: list[str] = [
        f"### Feature Summary\n{suite['feature_summary']}",
    ]

    assumptions = suite.get("assumptions") or []
    if assumptions:
        lines.append("\n### Assumptions")
        lines.extend(f"- {item}" for item in assumptions)

    lines.append("\n### Generated Test Cases")
    lines.append("| ID | Title | Type | Priority | Expected Result |")
    lines.append("|---|---|---|---|---|")
    for tc in suite["test_cases"]:
        expected = tc["expected_result"].replace("|", "\\|").replace("\n", " ")
        title = tc["title"].replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {tc['id']} | {title} | {tc['type']} | {tc['priority']} | {expected} |")

    for tc in suite["test_cases"]:
        lines.append(f"\n#### {tc['id']}: {tc['title']} ({tc['type']} · {tc['priority']})")
        if tc["preconditions"]:
            lines.append("**Preconditions:** " + "; ".join(tc["preconditions"]))
        lines.append("**Steps:**")
        for idx, step in enumerate(tc["steps"], start=1):
            lines.append(f"{idx}. {step}")
        if tc["test_data"]:
            lines.append(f"**Test Data:** `{tc['test_data']}`")
        lines.append(f"**Expected Result:** {tc['expected_result']}")

    return "\n".join(lines)


def to_csv(suite: dict[str, Any]) -> str:
    """Export a validated TestCaseSuite as RFC-4180 CSV."""
    buffer = io.StringIO()
    fieldnames = [
        "id",
        "title",
        "type",
        "priority",
        "preconditions",
        "steps",
        "test_data",
        "expected_result",
    ]
    writer = csv.DictWriter(buffer, fieldnames=fieldnames)
    writer.writeheader()
    for tc in suite["test_cases"]:
        writer.writerow(
            {
                "id": tc["id"],
                "title": tc["title"],
                "type": tc["type"],
                "priority": tc["priority"],
                "preconditions": " | ".join(tc["preconditions"]),
                "steps": "\n".join(f"{i}. {s}" for i, s in enumerate(tc["steps"], start=1)),
                "test_data": tc["test_data"],
                "expected_result": tc["expected_result"],
            }
        )
    return buffer.getvalue()


def to_json(suite: dict[str, Any]) -> str:
    """Export a validated TestCaseSuite as pretty-printed JSON."""
    return json.dumps(suite, indent=2, ensure_ascii=False)
