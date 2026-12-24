"""Unit tests for deterministic AST analyzer, Playwright validator, file writer, and JSON parser."""

from __future__ import annotations

import shutil
from pathlib import Path

from tools.ast_analyzer import analyze_source
from tools.file_writer import sanitize_filename, write_conversion_deliverables
from tools.ollama_converter import parse_llm_json_response
from tools.playwright_validator import needs_repair, validate_playwright_code

SAMPLE_SELENIUM = """import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC


def test_checkout(driver):
    driver.get("https://shop.example.com")
    WebDriverWait(driver, 10).until(EC.visibility_of_element_located((By.ID, "cart-btn"))).click()
    driver.find_element(By.CSS_SELECTOR, ".checkout-btn").click()
    Select(driver.find_element(By.NAME, "country")).select_by_value("US")
    ActionChains(driver).move_to_element(driver.find_element(By.XPATH, "//footer")).perform()
    assert "Order" in driver.title
    assert driver.find_element(By.ID, "status").is_displayed()
"""


def test_ast_analyzer_extracts_patterns_locators_and_assertions():
    res = analyze_source(SAMPLE_SELENIUM)
    assert res["is_valid_python"] is True
    assert res["has_pytest"] is True
    assert res["detected_patterns"]["webdriver_wait_count"] == 1
    assert res["detected_patterns"]["action_chains_count"] == 1
    assert res["detected_patterns"]["select_count"] == 1
    assert res["extracted_assertions_count"] == 2
    values = {loc["value"] for loc in res["extracted_locators"]}
    assert {"cart-btn", ".checkout-btn", "country", "//footer", "status"}.issubset(values)


def test_ast_analyzer_handles_syntax_error():
    res = analyze_source("def broken(:\n    pass")
    assert res["is_valid_python"] is False
    assert len(res["syntax_errors"]) == 1


def test_validator_catches_js_camelcase_and_selenium_remnants():
    analysis = analyze_source(SAMPLE_SELENIUM)
    bad_pw = """from playwright.sync_api import Page, expect
from selenium.webdriver.common.by import By

def test_checkout(page: Page):
    page.goto("https://shop.example.com")
    expect(page.locator("#status")).toBeVisible()
"""
    val = validate_playwright_code(bad_pw, analysis, "sync", "pytest-playwright")
    codes = {w["code"] for w in val["lint_warnings"]}
    assert val["syntax_valid"] is True
    assert "PW001" in codes
    assert "PW002" in codes
    assert "PW007" in codes
    assert val["locator_integrity_passed"] is False
    assert needs_repair(val) is True


def test_validator_catches_codellama_hallucinations():
    analysis = analyze_source("assert True")
    hallucinated = """import pytest
from playwright.sync_api import Page, expect

@pytest.mark.parametrize('page', [pytest.get_fixture_value('page')], indirect=True)
def test_x(page: Page):
    page.set_window_size(1920, 1080)
    page.select_option('name=country', 'US')
    page.locator('#user').send_keys('alice')
    print(page.locator('#box').is_displayed())
    assert 'dash' in page.url()
    expect(page.title).to_contain('Order')
"""
    val = validate_playwright_code(hallucinated, analysis, "sync", "pytest-playwright")
    codes = {w["code"] for w in val["lint_warnings"]}
    assert {"PW008", "PW009", "PW010", "PW011", "PW012", "PW013", "PW014"}.issubset(codes)
    assert needs_repair(val) is True


def test_validator_accepts_unquoted_css_attribute_locator():
    analysis = analyze_source(
        "from selenium.webdriver.common.by import By\ndriver.find_element(By.CSS_SELECTOR, \"button[type='submit']\").click()"
    )
    pw = """from playwright.sync_api import Page

def test_btn(page: Page):
    page.locator("button[type=submit]").click()
"""
    val = validate_playwright_code(pw, analysis, "sync", "pytest-playwright")
    assert val["locator_integrity_passed"] is True


def test_validator_passes_clean_sync_pytest_playwright():
    analysis = analyze_source(SAMPLE_SELENIUM)
    good_pw = """from playwright.sync_api import Page, expect

def test_checkout(page: Page):
    page.goto("https://shop.example.com")
    page.locator("#cart-btn").click()
    page.locator(".checkout-btn").click()
    page.locator("[name='country']").select_option("US")
    page.locator("//footer").hover()
    expect(page).to_have_title("Order")
    expect(page.locator("#status")).to_be_visible()
"""
    val = validate_playwright_code(good_pw, analysis, "sync", "pytest-playwright")
    assert val["syntax_valid"] is True
    assert val["lint_warnings"] == []
    assert val["locator_integrity_passed"] is True
    assert val["assertion_count_converted"] == 2
    assert needs_repair(val) is False


def test_validator_async_standalone_checks():
    analysis = analyze_source("assert True")
    good_async = """import asyncio
from playwright.async_api import async_playwright, expect

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        assert True
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
"""
    val = validate_playwright_code(good_async, analysis, "async", "standalone")
    assert val["syntax_valid"] is True
    assert val["lint_warnings"] == []


def test_parse_llm_json_response_handles_fenced_json():
    raw = '```json\n{"converted_code": "print(1)", "conversion_summary": "ok", "unsupported_or_manual_items": []}\n```'
    parsed = parse_llm_json_response(raw)
    assert parsed["converted_code"] == "print(1)"
    assert parsed["conversion_summary"] == "ok"


def test_file_writer_creates_directory_and_writes_files(tmp_path: Path):
    out_dir = tmp_path / "new_pw_dir"
    payload = {"status": "success", "converted_code": "def test_ok(page):\n    pass"}
    py_path, report_path = write_conversion_deliverables(str(out_dir), "../evil/test_login.py", payload)
    assert py_path is not None and Path(py_path).is_file()
    assert Path(py_path).name == "test_login_playwright.py"
    assert report_path is not None and Path(report_path).is_file()
    assert sanitize_filename("../../bad name.py") == "bad_name_playwright.py"
    shutil.rmtree(out_dir, ignore_errors=True)
