# Salesforce Login Automation Framework (Python + Selenium + Pytest + Allure)

Enterprise-grade Page Object Model (POM) test automation framework built with Python 3, Selenium WebDriver, Pytest, and Allure Reporting for verifying the Salesforce login page (`https://login.salesforce.com/?locale=in`).

---

## Framework Architecture

```text
Project3-RICE-POT_Framework/
├── config/
│   ├── __init__.py
│   └── config.py                # Centralized config & environment loader
├── pages/
│   ├── __init__.py
│   ├── base_page.py             # Shared explicit waits, XPath guard, exception handling
│   └── login_page.py            # Salesforce Login Page Object (XPath-only locators)
├── test_data/
│   └── login_data.json          # Data-driven negative login test cases
├── tests/
│   ├── __init__.py
│   ├── conftest.py              # Pytest fixtures, browser factory, Allure screenshot hook
│   └── test_login.py            # Automated Salesforce login test suite
├── utils/
│   ├── __init__.py
│   └── logger.py                # Console + timestamped file logging
├── .env.example                 # Template for environment variables
├── .gitignore                   # Excludes .env, .venv, logs/, reports/
├── pytest.ini                   # Pytest discovery, markers, and Allure settings
├── requirements.txt             # Python dependencies
└── README.md                    # Setup and execution guide
```

---

## Prerequisites

- **Python 3.10+** (verified on Python 3.12)
- **Google Chrome**, **Microsoft Edge**, or **Mozilla Firefox** installed locally
- **Allure Commandline** (optional, required only to render/serve HTML reports locally via `allure serve`)

---

## Setup Instructions (Windows PowerShell)

1. **Create and activate a virtual environment:**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. **Install framework dependencies:**

```powershell
pip install -r requirements.txt
```

3. **Configure environment variables:**

```powershell
Copy-Item .env.example .env
```

Edit `.env` to set your preferred browser/headless settings and (optionally) authorized Salesforce test credentials (`SF_USERNAME` and `SF_PASSWORD`) for the positive login test.

> **Note:** Never commit `.env` or real credentials to Git. If `SF_USERNAME` and `SF_PASSWORD` are left blank, `test_valid_login` safely skips while all UI and negative validation tests run normally.

---

## Running Tests

### Run the complete test suite
```powershell
pytest
```

### Run in headless mode or on a different browser
```powershell
pytest --headless
pytest --browser-name=edge --headless
pytest --browser-name=firefox --headless
```

### Run by Pytest marker
```powershell
pytest -m smoke
pytest -m negative
pytest -m "regression and ui"
```

### Run a single test case
```powershell
pytest tests/test_login.py -k "test_login_page_loads_successfully"
pytest tests/test_login.py -k "empty_password"
```

---

## Viewing Allure Reports

Pytest automatically writes raw Allure results and failure screenshots into `reports/allure-results/` (configured in `pytest.ini`).

### Serve the interactive HTML report locally
```powershell
allure serve reports/allure-results
```

### Generate a static HTML report folder
```powershell
allure generate reports/allure-results -o reports/allure-report --clean
allure open reports/allure-report
```

---

## Execution Logs

Each run automatically creates a timestamped log file under `logs/` (for example, `logs/execution_20261231_181108.log`) capturing browser lifecycle, XPath interactions (with passwords masked), and any Selenium errors.
