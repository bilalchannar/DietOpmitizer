
import os
import re
import pytest


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()

    # Capture screenshot only when the test execution fails
    if report.when == "call" and report.failed:
        browser = item.funcargs.get("browser")

        if browser:
            screenshot_dir = os.path.join(
                "reports", "selenium-screenshots"
            )
            os.makedirs(screenshot_dir, exist_ok=True)

            safe_name = re.sub(
                r"[^a-zA-Z0-9_-]", "_", item.name
            )

            screenshot_path = os.path.join(
                screenshot_dir, f"{safe_name}.png"
            )

            try:
                browser.save_screenshot(screenshot_path)
                print(f"\nFailure screenshot saved: {screenshot_path}")
            except Exception as error:
                print(f"\nScreenshot capture failed: {error}")
