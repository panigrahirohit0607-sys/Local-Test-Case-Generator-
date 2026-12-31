"""Automated Pytest suite for the Salesforce Login Page."""

from contextlib import contextmanager
import json
from typing import Any, Dict, Generator, List

import allure
import pytest
from selenium.common.exceptions import (
    ElementNotInteractableException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)

from config.config import Config
from pages.login_page import LoginPage
from utils.logger import get_logger

logger = get_logger("test_login")


def _load_login_test_data() -> Dict[str, Any]:
    """Load login test data from the centralized JSON file."""
    with Config.TEST_DATA_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


_LOGIN_DATA: Dict[str, Any] = _load_login_test_data()
_INVALID_CASES: List[Dict[str, str]] = _LOGIN_DATA["invalid_login_cases"]
_EXPECTED_LOGIN_TITLE: str = _LOGIN_DATA["expected_login_title"]


@contextmanager
def _step_with_exception_logging(step_description: str) -> Generator[None, None, None]:
    """Wrap an Allure step to log Selenium exceptions cleanly without swallowing errors."""
    with allure.step(step_description):
        try:
            yield
        except (
            TimeoutException,
            NoSuchElementException,
            ElementNotInteractableException,
            StaleElementReferenceException,
            WebDriverException,
        ) as exc:
            logger.error("Selenium failure during step '%s': %s", step_description, exc)
            raise


@allure.epic("Salesforce Authentication")
@allure.feature("Login Page")
class TestSalesforceLogin:
    """Enterprise test suite covering Salesforce login UI, valid, and negative scenarios."""

    @pytest.mark.smoke
    @pytest.mark.regression
    @pytest.mark.ui
    @allure.story("Page Load & UI Verification")
    @allure.severity(allure.severity_level.BLOCKER)
    @allure.title("Verify Salesforce login page loads successfully")
    @allure.description(
        "Verify the Salesforce login page renders all core controls "
        "(Username, Log In button, Remember Me, Forgot Password) and expected title."
    )
    def test_login_page_loads_successfully(self, login_page: LoginPage) -> None:
        """Verify that the Salesforce login page loads with all expected elements."""
        with _step_with_exception_logging("Verify Salesforce login UI elements are visible"):
            assert login_page.is_login_page_loaded(), (
                "One or more expected controls on the Salesforce login page did not render."
            )

        with _step_with_exception_logging("Verify page title and Salesforce login URL"):
            actual_title = login_page.get_page_title()
            actual_url = login_page.get_current_url()
            assert actual_title == _EXPECTED_LOGIN_TITLE, (
                f"Expected title {_EXPECTED_LOGIN_TITLE!r}, got {actual_title!r}."
            )
            assert "login.salesforce.com" in actual_url, (
                f"Expected Salesforce login URL, got {actual_url!r}."
            )

    @pytest.mark.smoke
    @pytest.mark.regression
    @pytest.mark.positive
    @allure.story("Valid Login")
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.title("Verify login with authorized valid Salesforce credentials")
    @allure.description(
        "Verify a user with authorized SF_USERNAME and SF_PASSWORD credentials "
        "can log into Salesforce successfully without error messages."
    )
    def test_valid_login(self, login_page: LoginPage) -> None:
        """Verify successful Salesforce login using environment-configured credentials."""
        if not Config.has_valid_credentials():
            pytest.skip(
                "Authorized SF_USERNAME and SF_PASSWORD are not configured in .env/environment."
            )

        with _step_with_exception_logging("Submit valid Salesforce credentials"):
            login_page.login(Config.SF_USERNAME, Config.SF_PASSWORD)

        with _step_with_exception_logging("Verify navigation past the Salesforce login page"):
            assert login_page.wait_for_url_contains(Config.SF_POST_LOGIN_URL_PART), (
                f"Expected redirect URL containing {Config.SF_POST_LOGIN_URL_PART!r}, "
                f"but remained on {login_page.get_current_url()!r}."
            )
            current_url = login_page.get_current_url()
            assert "login.salesforce.com" not in current_url, (
                f"Still on Salesforce login host ({current_url!r}) after valid login attempt."
            )
            assert not login_page.is_error_displayed(), (
                "Unexpected login error banner appeared after valid credentials."
            )

    @pytest.mark.regression
    @pytest.mark.negative
    @pytest.mark.parametrize(
        "case",
        _INVALID_CASES,
        ids=[case["case_id"] for case in _INVALID_CASES],
    )
    @allure.story("Invalid & Empty Login Validation")
    @allure.severity(allure.severity_level.NORMAL)
    def test_invalid_login_scenarios(
        self,
        login_page: LoginPage,
        case: Dict[str, str],
    ) -> None:
        """Verify invalid/empty credentials display the exact expected Salesforce error."""
        allure.dynamic.title(f"Negative login test: {case['case_id']}")
        allure.dynamic.description(case["description"])

        username = case["username"]
        password = case["password"]
        expected_error = case["expected_error"]

        with _step_with_exception_logging(
            f"Attempt login for scenario '{case['case_id']}' (username={username!r})"
        ):
            login_page.login(username, password)

        with _step_with_exception_logging("Verify Salesforce displays expected error message"):
            assert login_page.is_error_displayed(), (
                f"Expected error banner for '{case['case_id']}', but none was shown."
            )
            actual_error = login_page.get_error_message()
            assert actual_error == expected_error, (
                f"Mismatch for '{case['case_id']}': expected {expected_error!r}, "
                f"got {actual_error!r}."
            )

    @pytest.mark.regression
    @pytest.mark.ui
    @allure.story("Remember Me Functionality")
    @allure.severity(allure.severity_level.MINOR)
    @allure.title("Verify 'Remember me' checkbox selection and deselection")
    @allure.description(
        "Verify the 'Remember me' checkbox starts unchecked, can be selected, "
        "deselected, and handles idempotent state updates properly."
    )
    def test_remember_me_functionality(self, login_page: LoginPage) -> None:
        """Verify the Remember Me checkbox toggles cleanly and accurately."""
        with _step_with_exception_logging("Verify 'Remember me' is initially unchecked"):
            assert not login_page.is_remember_me_checked(), (
                "'Remember me' checkbox should be unchecked by default."
            )

        with _step_with_exception_logging("Select 'Remember me' checkbox"):
            login_page.set_remember_me(True)
            assert login_page.is_remember_me_checked(), (
                "'Remember me' checkbox should be selected after enabling."
            )

        with _step_with_exception_logging("Verify calling set_remember_me(True) again keeps it checked"):
            login_page.set_remember_me(True)
            assert login_page.is_remember_me_checked(), (
                "'Remember me' checkbox should remain selected on repeated True call."
            )

        with _step_with_exception_logging("Deselect 'Remember me' checkbox"):
            login_page.set_remember_me(False)
            assert not login_page.is_remember_me_checked(), (
                "'Remember me' checkbox should be unchecked after disabling."
            )
