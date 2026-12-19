"""Layer 3 Tool: Load and render versioned prompt templates from architecture/templates/."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TEMPLATE_PATH = PROJECT_ROOT / "architecture" / "templates" / "testcase_template.md"
USER_INPUT_PLACEHOLDER = "{{USER_INPUT}}"


class TemplateError(Exception):
    """Raised when a prompt template or user input fails deterministic validation."""


def load_template(template_path: Path | None = None) -> str:
    """Read a prompt template file and verify the user-input placeholder exists."""
    path = template_path or DEFAULT_TEMPLATE_PATH
    if not path.exists():
        raise TemplateError(f"Prompt template not found: {path}")

    content = path.read_text(encoding="utf-8")
    if USER_INPUT_PLACEHOLDER not in content:
        raise TemplateError(
            f"Template {path.name} is missing required placeholder '{USER_INPUT_PLACEHOLDER}'."
        )
    return content


def render_template(user_input: str, template_path: Path | None = None) -> str:
    """Inject validated user input into the stored prompt template."""
    if not isinstance(user_input, str) or not user_input.strip():
        raise TemplateError("User input must be a non-empty string.")

    template = load_template(template_path)
    return template.replace(USER_INPUT_PLACEHOLDER, user_input.strip())
