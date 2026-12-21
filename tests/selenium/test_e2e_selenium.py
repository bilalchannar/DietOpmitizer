import os
import time
import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


APP_URL = os.environ.get("APP_URL", "http://localhost").rstrip("/")


@pytest.fixture(scope="module")
def browser():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,900")
    driver = webdriver.Chrome(options=options)
    yield driver
    driver.quit()


def test_home_page_loads(browser):
    browser.get(f"{APP_URL}/home.html")
    assert "Diet Optimizer" in browser.title
    assert browser.find_element(By.ID, "diet-form").is_displayed()


def test_add_food_and_run_optimization_and_view_history(browser):
    wait = WebDriverWait(browser, 15)
    unique_food = f"TestChicken_{int(time.time())}"

    # 1. Navigate to Food Database and add a food item
    browser.get(f"{APP_URL}/foods.html")
    wait.until(EC.presence_of_element_located((By.ID, "add-food-form")))
    browser.find_element(By.ID, "food-name").send_keys(unique_food)
    browser.find_element(By.ID, "food-calories").send_keys("350")
    browser.find_element(By.ID, "food-protein").send_keys("35")
    browser.find_element(By.ID, "food-carbs").send_keys("30")
    browser.find_element(By.ID, "food-fat").send_keys("10")
    browser.find_element(By.ID, "food-price").send_keys("2")
    browser.find_element(By.CSS_SELECTOR, "#add-food-form button[type='submit']").click()

    wait.until(lambda d: unique_food in d.find_element(By.ID, "food-table").text)

    # 2. Run GA optimization on Home page
    browser.get(f"{APP_URL}/home.html")
    wait.until(EC.presence_of_element_located((By.ID, "diet-form")))
    browser.find_element(By.ID, "calories").send_keys("1500")
    browser.find_element(By.ID, "protein").send_keys("100")
    browser.find_element(By.ID, "carbs").send_keys("150")
    browser.find_element(By.ID, "fat").send_keys("50")
    browser.find_element(By.ID, "budget").send_keys("20")
    browser.find_element(By.ID, "population").send_keys("20")
    browser.find_element(By.ID, "generations").send_keys("20")
    browser.find_element(By.CSS_SELECTOR, "#diet-form button[type='submit']").click()

    wait.until(EC.visibility_of_element_located((By.ID, "result-section")))
    assert "Fitness Score:" in browser.find_element(By.ID, "result-score").text

    # 3. Verify result appears in History & Analytics page
    browser.get(f"{APP_URL}/history.html")
    wait.until(EC.visibility_of_element_located((By.ID, "history-section")))
    rows = browser.find_elements(By.CSS_SELECTOR, "#history-table tbody tr")
    assert len(rows) >= 1


    def test_screenshot_capture_verification(browser):
    browser.get("https://example.com")
    assert False, "Temporary failure to verify screenshot capture"
