"""Base Page Object providing shared XPath waits, actions, and exception handling."""

from typing import Callable, Tuple, TypeVar

from selenium.common.exceptions import (
    ElementNotInteractableException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from config.config import Config
from utils.logger import get_logger

Locator = Tuple[str, str]
T = TypeVar("T")


class BasePage:
    """Parent class for all Page Objects, centralizing waits, XPath checks, and logging."""

    def __init__(self, driver: WebDriver, timeout: int | None = None) -> None:
        self.driver = driver
        self.timeout = timeout or Config.EXPLICIT_WAIT_TIMEOUT
        self.wait = WebDriverWait(self.driver, self.timeout)
        self.logger = get_logger(self.__class__.__name__)

    @staticmethod
    def _validate_xpath_locator(locator: Locator) -> Locator:
        """Enforce the framework rule that all elements must use XPath locators."""
        if not isinstance(locator, tuple) or len(locator) != 2:
            raise ValueError(f"Locator must be a (By.XPATH, xpath_string) tuple, got: {locator!r}")
        by_type, xpath_value = locator
        if by_type != By.XPATH:
            raise ValueError(
                f"Only XPath locators are permitted in this framework, got '{by_type}'."
            )
        if not isinstance(xpath_value, str) or not xpath_value.strip():
            raise ValueError("XPath locator string cannot be empty.")
        return locator

    def _wait_until(
        self,
        condition: Callable[[WebDriver], T],
        description: str,
        timeout: int | None = None,
    ) -> T:
        """Run an Expected Condition wait and log meaningful Selenium errors."""
        wait = self.wait if timeout is None else WebDriverWait(self.driver, timeout)
        try:
            return wait.until(condition)
        except TimeoutException as exc:
            self.logger.error("Timeout after %ss while %s.", timeout or self.timeout, description)
            raise TimeoutException(f"Timed out while {description}.") from exc
        except NoSuchElementException as exc:
            self.logger.error("Element not found while %s.", description)
            raise
        except WebDriverException as exc:
            self.logger.error("WebDriver error while %s: %s", description, exc.msg)
            raise

    def _execute_with_stale_retry(
        self,
        action: Callable[[], T],
        description: str,
        max_attempts: int = 2,
    ) -> T:
        """Execute a Selenium element action, retrying once if DOM refreshes (stale element)."""
        for attempt in range(1, max_attempts + 1):
            try:
                return action()
            except StaleElementReferenceException:
                if attempt == max_attempts:
                    self.logger.error(
                        "Element remained stale after %s attempts while %s.",
                        max_attempts,
                        description,
                    )
                    raise
                self.logger.warning(
                    "StaleElementReferenceException encountered while %s; retrying (%s/%s).",
                    description,
                    attempt,
                    max_attempts,
                )
            except ElementNotInteractableException:
                self.logger.error("Element not interactable while %s.", description)
                raise
            except (TimeoutException, NoSuchElementException):
                # Already logged by _wait_until
                raise
            except WebDriverException as exc:
                self.logger.error("WebDriver failure while %s: %s", description, exc.msg)
                raise

        raise RuntimeError(f"Unexpected retry exit while {description}.")

    def open_url(self, url: str) -> None:
        """Navigate the browser to the target URL."""
        self.logger.info("Navigating to URL: %s", url)
        try:
            self.driver.get(url)
        except TimeoutException as exc:
            self.logger.error("Page load timed out for URL: %s", url)
            raise TimeoutException(f"Page load timed out for URL: {url}") from exc
        except WebDriverException as exc:
            self.logger.error("Failed to open URL '%s': %s", url, exc.msg)
            raise

    def wait_for_visibility(self, locator: Locator, timeout: int | None = None) -> WebElement:
        """Wait until the XPath-located element is visible on the page."""
        xpath_locator = self._validate_xpath_locator(locator)
        return self._wait_until(
            EC.visibility_of_element_located(xpath_locator),
            description=f"waiting for visibility of {xpath_locator[1]}",
            timeout=timeout,
        )

    def wait_for_clickable(self, locator: Locator, timeout: int | None = None) -> WebElement:
        """Wait until the XPath-located element is visible and enabled for clicking."""
        xpath_locator = self._validate_xpath_locator(locator)
        return self._wait_until(
            EC.element_to_be_clickable(xpath_locator),
            description=f"waiting for element to be clickable: {xpath_locator[1]}",
            timeout=timeout,
        )

    def wait_for_url_contains(self, url_fragment: str, timeout: int | None = None) -> bool:
        """Wait until the current browser URL contains the expected substring."""
        self.logger.info("Waiting for URL to contain '%s'", url_fragment)
        return self._wait_until(
            EC.url_contains(url_fragment),
            description=f"waiting for URL to contain '{url_fragment}'",
            timeout=timeout,
        )

    def click(self, locator: Locator) -> None:
        """Wait until an XPath element is clickable and click it."""
        xpath_locator = self._validate_xpath_locator(locator)
        self.logger.info("Clicking element: %s", xpath_locator[1])

        def _do_click() -> None:
            element = self.wait_for_clickable(xpath_locator)
            element.click()

        self._execute_with_stale_retry(
            _do_click,
            description=f"clicking {xpath_locator[1]}",
        )

    def enter_text(
        self,
        locator: Locator,
        text: str,
        clear_first: bool = True,
        mask_in_logs: bool = False,
    ) -> None:
        """Wait for an input field, optionally clear it, and enter text."""
        xpath_locator = self._validate_xpath_locator(locator)
        logged_value = "********" if mask_in_logs else repr(text)
        self.logger.info("Entering text %s into: %s", logged_value, xpath_locator[1])

        def _do_type() -> None:
            element = self.wait_for_visibility(xpath_locator)
            if clear_first:
                element.clear()
            if text:
                element.send_keys(text)

        self._execute_with_stale_retry(
            _do_type,
            description=f"entering text into {xpath_locator[1]}",
        )

    def get_text(self, locator: Locator) -> str:
        """Wait for an element to be visible and return its stripped text."""
        xpath_locator = self._validate_xpath_locator(locator)

        def _do_get_text() -> str:
            element = self.wait_for_visibility(xpath_locator)
            return element.text.strip()

        text_value = self._execute_with_stale_retry(
            _do_get_text,
            description=f"reading text from {xpath_locator[1]}",
        )
        self.logger.info("Read text %r from: %s", text_value, xpath_locator[1])
        return text_value

    def get_attribute(self, locator: Locator, attribute_name: str) -> str | None:
        """Wait for an element to be visible and return the requested attribute value."""
        xpath_locator = self._validate_xpath_locator(locator)

        def _do_get_attr() -> str | None:
            element = self.wait_for_visibility(xpath_locator)
            return element.get_attribute(attribute_name)

        return self._execute_with_stale_retry(
            _do_get_attr,
            description=f"reading attribute '{attribute_name}' from {xpath_locator[1]}",
        )

    def is_element_visible(self, locator: Locator, timeout: int | None = None) -> bool:
        """Return True if the XPath element becomes visible within timeout, else False."""
        xpath_locator = self._validate_xpath_locator(locator)
        try:
            self.wait_for_visibility(xpath_locator, timeout=timeout)
            return True
        except (TimeoutException, NoSuchElementException):
            return False

    def is_element_selected(self, locator: Locator) -> bool:
        """Return True if a checkbox or radio button is currently selected."""
        xpath_locator = self._validate_xpath_locator(locator)

        def _do_is_selected() -> bool:
            element = self.wait_for_visibility(xpath_locator)
            return element.is_selected()

        return self._execute_with_stale_retry(
            _do_is_selected,
            description=f"checking selection state of {xpath_locator[1]}",
        )

    def get_current_url(self) -> str:
        """Return the current browser URL."""
        return self.driver.current_url

    def get_page_title(self) -> str:
        """Return the current browser page title."""
        return self.driver.title
