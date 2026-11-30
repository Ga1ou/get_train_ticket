from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import (
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
import logging
import sys
import time

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Station names are Chinese; make sure the Windows console can print them.
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

QUERY_URL = "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime"
START_STATION = "1000-臺北"
END_STATION = "1100-中壢"
START_TIME = "00:00"

MAX_ATTEMPTS = 5            # how many times to start over when the query is not accepted
PAGE_SETTLE_SECONDS = 6     # how long to wait for the page scripts to finish after loading
CODE_WAIT_SECONDS = 180     # how long to wait for a person to type the verification code
TYPING_PAUSE_SECONDS = 2.5  # the code counts as finished when it stops changing for this long
RESULT_ROWS_TO_LOG = 10

# Use default Chrome binary; Selenium Manager (Selenium >= 4.6) selects the driver.
chrome_options = Options()
# Keep the browser open after the script ends so the result stays on screen.
chrome_options.add_experimental_option("detach", True)

driver = webdriver.Chrome(options=chrome_options)


def visible(elements):
    return [element for element in elements if element.is_displayed()]


def wait_for_page_to_settle():
    """Wait for the form and for the page scripts that run right after loading.

    Keys typed in the first second after loading are dropped by the page, and the
    verification code box only shows up about a second after loading.
    """
    WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.ID, "startStation")))
    try:
        WebDriverWait(driver, PAGE_SETTLE_SECONDS).until(
            lambda d: visible(d.find_elements(By.ID, "verifyCode")))
    except TimeoutException:
        pass  # no verification code box: the page accepted the browser as it is


def close_cookie_banner():
    """Close the cookie notice if it is showing, so it does not cover the form."""
    buttons = driver.find_elements(
        By.XPATH, "//button[contains(., '接受並關閉')] | //a[contains(., '接受並關閉')]")
    for button in visible(buttons):
        button.click()
        logger.info("Closed the cookie notice.")
        return


def type_into(field_id, value):
    """Type a value into a text field and confirm the field really holds it."""
    for _ in range(10):
        field = driver.find_element(By.ID, field_id)
        field.clear()
        field.send_keys(value)
        time.sleep(0.3)
        if field.get_attribute("value") == value:
            logger.info("Entered %s: %s", field_id, value)
            return
        time.sleep(0.5)
    raise RuntimeError(f"Could not enter {value} into {field_id}")


def fill_form():
    """Fill the stations and the start time."""
    type_into("endStation", END_STATION)
    type_into("startStation", START_STATION)
    Select(driver.find_element(By.ID, "startTime1")).select_by_value(START_TIME)
    end_time = Select(driver.find_element(By.ID, "endTime1")).first_selected_option.get_attribute("value")
    logger.info("Time range: %s to %s", START_TIME, end_time)


def wait_for_person_to_type_code():
    """Wait until a person has typed the verification code in the browser.

    This script does not read or solve the verification picture.
    Returns "none" (no code box), "typed", "submitted" (the person pressed
    Enter or clicked the search button) or "timeout".
    """
    code_inputs = visible(driver.find_elements(By.ID, "verifyCode"))
    if not code_inputs:
        logger.info("No verification code box on the page.")
        return "none"

    code_input = code_inputs[0]
    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center'}); arguments[0].focus();", code_input)
    max_length = code_input.get_attribute("maxlength")
    max_length = int(max_length) if max_length and max_length.isdigit() and int(max_length) > 0 else None
    logger.info(">>> Please type the verification code in the Chrome window (waiting up to %s s).",
                CODE_WAIT_SECONDS)

    deadline = time.time() + CODE_WAIT_SECONDS
    last_value = ""
    last_change = time.time()
    try:
        while time.time() < deadline:
            value = code_input.get_attribute("value") or ""
            idle = time.time() - last_change
            if value != last_value:
                last_value = value
                last_change = time.time()
            elif value and (idle >= TYPING_PAUSE_SECONDS
                            or (max_length and len(value) >= max_length and idle >= 0.5)):
                logger.info("Verification code typed (%s characters).", len(value))
                return "typed"
            time.sleep(0.2)
    except StaleElementReferenceException:
        logger.info("The form was submitted from the browser.")
        return "submitted"
    return "timeout"


def page_messages():
    """Visible warning and error texts on the page."""
    selectors = ".alert, .error, .mag-error, .errorDiv, label.error"
    texts = [" ".join(element.text.split()) for element in visible(driver.find_elements(By.CSS_SELECTOR, selectors))]
    return [text for text in dict.fromkeys(texts) if text]


def click_search():
    search_button = WebDriverWait(driver, 10).until(EC.element_to_be_clickable((By.ID, "searchButton")))
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", search_button)
    search_button.click()
    logger.info("Clicked the search button.")
    return search_button


def check_result(old_button=None):
    """Returns True when the page shows a query result, False when the query was not accepted."""

    def page_changed(d):
        if old_button is None:
            return d.execute_script("return document.readyState") == "complete"
        try:
            old_button.is_enabled()
        except StaleElementReferenceException:
            return True
        return bool(page_messages())

    try:
        WebDriverWait(driver, 20).until(page_changed)
    except TimeoutException:
        pass
    time.sleep(1.5)

    messages = page_messages()
    for message in messages:
        logger.info("Page message: %s", message)

    # A timetable is a table that has a "車次" (train number) column.
    # Rows without <td> cells are the column titles, not trains.
    result_rows = []
    for table in visible(driver.find_elements(By.TAG_NAME, "table")):
        if "車次" in table.text:
            for row in table.find_elements(By.CSS_SELECTOR, "tbody tr"):
                text = " ".join(row.text.split())
                if text and row.find_elements(By.TAG_NAME, "td"):
                    result_rows.append(text)

    logger.info("Now at: %s", driver.current_url)
    if result_rows:
        logger.info("Found %s trains. First %s:", len(result_rows), min(len(result_rows), RESULT_ROWS_TO_LOG))
        for row in result_rows[:RESULT_ROWS_TO_LOG]:
            logger.info("  %s", row)
        return True

    body_text = " ".join(driver.find_element(By.TAG_NAME, "body").text.split())
    if "查無" in body_text:
        logger.info("The page says there is nothing to show for this query.")
        return True

    form_still_waiting = bool(visible(driver.find_elements(By.ID, "verifyCode")))
    if form_still_waiting or messages:
        return False

    logger.info("Left the query form without an error. Page text starts with: %s", body_text[:300])
    return True


try:
    done = False
    for attempt in range(1, MAX_ATTEMPTS + 1):
        logger.info("Attempt %s of %s", attempt, MAX_ATTEMPTS)
        driver.get(QUERY_URL)
        logger.info("Navigated to the Railway website.")
        wait_for_page_to_settle()
        close_cookie_banner()
        fill_form()

        state = wait_for_person_to_type_code()
        if state == "timeout":
            logger.error("Nobody typed the verification code in time.")
            continue
        old_button = click_search() if state != "submitted" else None

        if check_result(old_button):
            done = True
            logger.info("Query finished. The result is in the Chrome window.")
            break
        logger.warning("The query was not accepted. Starting over.")
    if not done:
        logger.error("Stopped after %s attempts without a result.", MAX_ATTEMPTS)
except (WebDriverException, RuntimeError):
    # logger.exception also prints the traceback, which shows the failing line
    logger.exception("Script stopped because of an error.")
