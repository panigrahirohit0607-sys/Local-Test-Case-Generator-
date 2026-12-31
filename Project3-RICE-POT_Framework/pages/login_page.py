"""Page Object Model for the Salesforce Login Page."""

from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support.ui import WebDriverWait

from config.config import Config
from pages.base_page import BasePage


class LoginPage(BasePage):
    """Encapsulates XPath locators and user actions for the Salesforce login flow."""

    # XPath-only locators for the Salesforce login page
    LWC_LOGIN_HOST = (By.XPATH, "//identity-login-app")
    USERNAME_INPUT = (By.XPATH, "//input[@id='username']")
    PASSWORD_INPUT = (By.XPATH, "//input[@id='password']")
    LOGIN_BUTTON = (By.XPATH, "//input[@id='Login']")
    REMEMBER_ME_CHECKBOX = (By.XPATH, "//input[@id='rememberUn']")
    REMEMBER_ME_LABEL = (
        By.XPATH,
        "//label[@for='rememberUn' and contains(normalize-space(text()), 'Remember me')]",
    )
    FORGOT_PASSWORD_LINK = (
        By.XPATH,
        "//a[@id='forgot_password_link' and contains(text(), 'Forgot Your Password')]",
    )
    ERROR_MESSAGE = (By.XPATH, "//div[@id='error']")

    def __init__(self, driver: WebDriver, timeout: int | None = None) -> None:
        super().__init__(driver, timeout=timeout)
        self.url = Config.BASE_URL

    def _click_username_login_in_shadow_dom(self) -> bool:
        """Click 'Log In with Username' if Salesforce loads the Email-first LWC view."""
        hosts = self.driver.find_elements(*self.LWC_LOGIN_HOST)
        if not hosts:
            return False

        # Traverse open shadow roots via DOM children (no CSS selectors)
        return bool(
            self.driver.execute_script(
                """
                const host = arguments[0];
                function clickUsernameOption(root) {
                    if (!root || !root.children) return false;
                    for (const el of root.children) {
                        const tag = el.tagName;
                        if ((tag === 'A' || tag === 'BUTTON') &&
                            (el.textContent || '').includes('Log In with Username')) {
                            el.click();
                            return true;
                        }
                        if (el.shadowRoot && clickUsernameOption(el.shadowRoot)) {
                            return true;
                        }
                        if (clickUsernameOption(el)) {
                            return true;
                        }
                    }
                    return false;
                }
                return clickUsernameOption(host.shadowRoot);
                """,
                hosts[0],
            )
        )

    def _ensure_username_form_active(self) -> None:
        """Wait for either classic username form or switch from Email-first LWC login."""
        wait = WebDriverWait(
            self.driver,
            self.timeout,
            ignored_exceptions=(
                NoSuchElementException,
                StaleElementReferenceException,
                WebDriverException,
            ),
        )
        clicked_switch = False

        def _form_ready_or_switched(driver: WebDriver) -> bool:
            nonlocal clicked_switch
            username_fields = driver.find_elements(*self.USERNAME_INPUT)
            if username_fields and username_fields[0].is_displayed():
                return True
            if not clicked_switch and self._click_username_login_in_shadow_dom():
                clicked_switch = True
                self.logger.info(
                    "Switched from 'Log In with Email' view to 'Log In with Username' form."
                )
            return False

        try:
            wait.until(_form_ready_or_switched)
        except TimeoutException as exc:
            self.logger.error("Salesforce username login form did not appear.")
            raise TimeoutException(
                "Salesforce username login form did not become visible."
            ) from exc

    def load(self) -> "LoginPage":
        """Open the Salesforce login URL and ensure the username login form is displayed."""
        self.open_url(self.url)
        self._ensure_username_form_active()
        self.wait_for_visibility(self.USERNAME_INPUT)
        self.logger.info("Salesforce login page loaded successfully.")
        return self

    def is_login_page_loaded(self) -> bool:
        """Verify core Salesforce login controls are visible on the page."""
        return (
            self.is_element_visible(self.USERNAME_INPUT)
            and self.is_element_visible(self.LOGIN_BUTTON)
            and self.is_element_visible(self.REMEMBER_ME_CHECKBOX)
            and self.is_element_visible(self.FORGOT_PASSWORD_LINK)
        )

    def enter_username(self, username: str) -> "LoginPage":
        """Enter username or email into the Salesforce username field."""
        self.enter_text(self.USERNAME_INPUT, username, clear_first=True)
        return self

    def is_password_field_visible(self) -> bool:
        """Return True if the password input field is currently rendered and visible."""
        elements = self.driver.find_elements(*self.PASSWORD_INPUT)
        return any(element.is_displayed() for element in elements)

    def enter_password(self, password: str) -> "LoginPage":
        """Enter password into the Salesforce password field (masked in logs)."""
        self.enter_text(self.PASSWORD_INPUT, password, clear_first=True, mask_in_logs=True)
        return self

    def click_login(self) -> "LoginPage":
        """Click the Salesforce Log In button."""
        self.click(self.LOGIN_BUTTON)
        return self

    def set_remember_me(self, should_check: bool = True) -> "LoginPage":
        """Check or uncheck the 'Remember me' checkbox idempotently."""
        currently_checked = self.is_remember_me_checked()
        if currently_checked != should_check:
            self.logger.info("Setting 'Remember me' checkbox to %s.", should_check)
            self.click(self.REMEMBER_ME_CHECKBOX)
        else:
            self.logger.info("'Remember me' checkbox is already %s.", should_check)
        return self

    def is_remember_me_checked(self) -> bool:
        """Return True if the 'Remember me' checkbox is currently selected."""
        return self.is_element_selected(self.REMEMBER_ME_CHECKBOX)

    def click_forgot_password(self) -> None:
        """Click the 'Forgot Your Password?' link."""
        self.click(self.FORGOT_PASSWORD_LINK)

    def is_error_displayed(self) -> bool:
        """Return True if the Salesforce login error banner is visible."""
        return self.is_element_visible(self.ERROR_MESSAGE)

    def get_error_message(self) -> str:
        """Wait for the Salesforce error banner and return its message text."""
        return self.get_text(self.ERROR_MESSAGE)

    def login(self, username: str, password: str) -> None:
        """Perform complete login, supporting Salesforce's progressive password step."""
        self.logger.info("Starting Salesforce login attempt for username=%r.", username)

        if username:
            self.enter_username(username)
            if not self.is_password_field_visible():
                self.click_login()
                self.wait_for_visibility(self.PASSWORD_INPUT)

            if password:
                self.enter_password(password)
            self.click_login()
        else:
            # Empty username submits immediately so Salesforce displays username validation error
            self.enter_username("")
            self.click_login()
