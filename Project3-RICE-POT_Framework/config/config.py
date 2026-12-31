"""Centralized configuration management for the Salesforce automation framework."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve project root directory reliably regardless of where pytest is launched
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Load variables from local .env if present; OS/CI environment variables take precedence
load_dotenv(dotenv_path=PROJECT_ROOT / ".env", override=False)


def _parse_bool(env_var_name: str, default: bool = False) -> bool:
    """Convert an environment variable string into a Python boolean."""
    raw_value = os.getenv(env_var_name)
    if raw_value is None or raw_value.strip() == "":
        return default
    return raw_value.strip().lower() in {"true", "1", "yes", "on"}


def _parse_positive_int(env_var_name: str, default: int) -> int:
    """Convert an environment variable string into a validated positive integer."""
    raw_value = os.getenv(env_var_name)
    if raw_value is None or raw_value.strip() == "":
        return default
    try:
        parsed = int(raw_value.strip())
    except ValueError as exc:
        raise ValueError(
            f"Configuration error: '{env_var_name}' must be an integer, got '{raw_value}'."
        ) from exc

    if parsed <= 0:
        raise ValueError(
            f"Configuration error: '{env_var_name}' must be greater than 0, got {parsed}."
        )
    return parsed


class Config:
    """Single source of truth for application, browser, timeout, and path settings."""

    SUPPORTED_BROWSERS = ("chrome", "edge", "firefox")

    # Project paths
    ROOT_DIR: Path = PROJECT_ROOT
    TEST_DATA_PATH: Path = PROJECT_ROOT / "test_data" / "login_data.json"
    LOGS_DIR: Path = PROJECT_ROOT / "logs"
    ALLURE_RESULTS_DIR: Path = PROJECT_ROOT / "reports" / "allure-results"

    # Application under test
    BASE_URL: str = os.getenv(
        "BASE_URL", "https://login.salesforce.com/?locale=in"
    ).strip()

    # Browser settings
    BROWSER: str = os.getenv("BROWSER", "chrome").strip().lower()
    HEADLESS: bool = _parse_bool("HEADLESS", default=False)

    # Synchronization timeouts (seconds)
    EXPLICIT_WAIT_TIMEOUT: int = _parse_positive_int("EXPLICIT_WAIT_TIMEOUT", default=15)
    PAGE_LOAD_TIMEOUT: int = _parse_positive_int("PAGE_LOAD_TIMEOUT", default=30)

    # Authorized Salesforce test credentials (never hardcoded)
    SF_USERNAME: str = os.getenv("SF_USERNAME", "").strip()
    SF_PASSWORD: str = os.getenv("SF_PASSWORD", "")
    SF_POST_LOGIN_URL_PART: str = os.getenv(
        "SF_POST_LOGIN_URL_PART", "salesforce.com"
    ).strip()

    @classmethod
    def has_valid_credentials(cls) -> bool:
        """Return True only when both valid test username and password are supplied."""
        return bool(cls.SF_USERNAME and cls.SF_PASSWORD)

    @classmethod
    def validate(cls, browser_override: str | None = None) -> None:
        """Validate critical runtime settings before launching the browser."""
        selected_browser = (browser_override or cls.BROWSER).strip().lower()
        if selected_browser not in cls.SUPPORTED_BROWSERS:
            supported = ", ".join(cls.SUPPORTED_BROWSERS)
            raise ValueError(
                f"Unsupported browser '{selected_browser}'. Choose from: {supported}."
            )
        if not cls.BASE_URL.startswith(("http://", "https://")):
            raise ValueError(
                f"Invalid BASE_URL '{cls.BASE_URL}'. Must start with http:// or https://."
            )
