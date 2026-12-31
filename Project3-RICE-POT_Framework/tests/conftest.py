"""Pytest fixtures, browser lifecycle management, and Allure reporting hooks."""

import platform
from typing import Generator

import allure
import pytest
from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.remote.webdriver import WebDriver

from config.config import Config
from pages.login_page import LoginPage
from utils.logger import get_logger

logger = get_logger("conftest")


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register custom CLI options for browser and headless execution."""
    parser.addoption(
        "--browser-name",
        action="store",
        default=None,
        choices=Config.SUPPORTED_BROWSERS,
        help="Target browser: chrome, edge, or firefox (overrides BROWSER env var).",
    )
    parser.addoption(
        "--headless",
        action="store_true",
        default=False,
        help="Run browser in headless mode (overrides HEADLESS env var).",
    )


def _create_webdriver(browser_name: str, headless: bool) -> WebDriver:
    """Instantiate a Selenium WebDriver for the requested browser."""
    Config.validate(browser_override=browser_name)
    logger.info("Initializing %s WebDriver (headless=%s).", browser_name, headless)

    try:
        if browser_name == "chrome":
            options = ChromeOptions()
            if headless:
                options.add_argument("--headless=new")
                options.add_argument("--window-size=1920,1080")
            options.add_argument("--disable-gpu")
            options.add_argument("--no-sandbox")
            driver = webdriver.Chrome(options=options)
        elif browser_name == "edge":
            options = EdgeOptions()
            if headless:
                options.add_argument("--headless=new")
                options.add_argument("--window-size=1920,1080")
            options.add_argument("--disable-gpu")
            driver = webdriver.Edge(options=options)
        elif browser_name == "firefox":
            options = FirefoxOptions()
            if headless:
                options.add_argument("-headless")
                options.add_argument("--width=1920")
                options.add_argument("--height=1080")
            driver = webdriver.Firefox(options=options)
        else:
            raise ValueError(f"Unsupported browser: {browser_name}")

        driver.set_page_load_timeout(Config.PAGE_LOAD_TIMEOUT)
        if not headless:
            driver.maximize_window()
        return driver
    except WebDriverException as exc:
        logger.error("Failed to launch %s WebDriver: %s", browser_name, exc.msg)
        raise


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo) -> Generator:
    """Attach test phase outcome (setup/call/teardown) onto the test node for hooks."""
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)


@pytest.fixture(scope="function")
def driver(request: pytest.FixtureRequest) -> Generator[WebDriver, None, None]:
    """Provide an isolated WebDriver instance per test and attach failure screenshots."""
    cli_browser = request.config.getoption("--browser-name")
    cli_headless = request.config.getoption("--headless")

    browser_name = (cli_browser or Config.BROWSER).strip().lower()
    headless = bool(cli_headless or Config.HEADLESS)

    web_driver = _create_webdriver(browser_name=browser_name, headless=headless)
    logger.info("Started test: %s", request.node.nodeid)

    yield web_driver

    # Capture screenshot into Allure if the test failed during setup or execution
    rep_setup = getattr(request.node, "rep_setup", None)
    rep_call = getattr(request.node, "rep_call", None)
    failed = bool((rep_setup and rep_setup.failed) or (rep_call and rep_call.failed))

    if failed:
        logger.error("Test failed (%s). Capturing screenshot for Allure.", request.node.name)
        try:
            screenshot_bytes = web_driver.get_screenshot_as_png()
            allure.attach(
                screenshot_bytes,
                name=f"failure_{request.node.name}",
                attachment_type=allure.attachment_type.PNG,
            )
            allure.attach(
                web_driver.current_url,
                name="failure_url",
                attachment_type=allure.attachment_type.TEXT,
            )
        except WebDriverException as exc:
            logger.warning("Could not capture failure screenshot: %s", exc.msg)

    try:
        web_driver.quit()
        logger.info("Closed browser cleanly after test: %s", request.node.name)
    except WebDriverException as exc:
        logger.warning("Error while quitting WebDriver: %s", exc.msg)


@pytest.fixture(scope="function")
def login_page(driver: WebDriver) -> LoginPage:
    """Return a loaded LoginPage instance ready for test interaction."""
    page = LoginPage(driver)
    page.load()
    return page


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Write Allure environment metadata after test execution completes."""
    cli_browser = session.config.getoption("--browser-name")
    cli_headless = session.config.getoption("--headless")
    browser_name = (cli_browser or Config.BROWSER).strip().lower()
    headless = bool(cli_headless or Config.HEADLESS)

    allure_dir = Config.ALLURE_RESULTS_DIR
    allure_dir.mkdir(parents=True, exist_ok=True)
    env_file = allure_dir / "environment.properties"

    env_lines = [
        f"Application=Salesforce Login",
        f"Base.URL={Config.BASE_URL}",
        f"Browser={browser_name}",
        f"Headless={headless}",
        f"Explicit.Wait.Seconds={Config.EXPLICIT_WAIT_TIMEOUT}",
        f"Python.Version={platform.python_version()}",
        f"OS={platform.system()} {platform.release()}",
    ]
    env_file.write_text("\n".join(env_lines) + "\n", encoding="utf-8")
    logger.info("Wrote Allure environment properties to %s", env_file)
