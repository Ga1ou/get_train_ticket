"""Find a Saturday-morning 自強(3000) train on the Taiwan Railway site and book it.

Run it on Monday (or any day): it picks the latest Saturday that is open for
booking, looks for 自強(3000) trains in the time window, and opens the booking
form for the first one with regular seats. When no regular seat is listed it
opens the 騰雲座艙 (business class) form instead.

The script never reads or solves the verification picture. When the page shows
one, a person types the code in the Chrome window.
"""
import argparse
import logging
import os
import re
import sys
import time
from datetime import date, datetime, timedelta

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    InvalidSessionIdException,
    NoSuchWindowException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)

# ---- What to look for -------------------------------------------------------
START_STATION = "1000-臺北"
END_STATION = "1100-中壢"
WINDOW_START = "09:00"      # earliest departure
WINDOW_END = "11:00"        # departures must be before this time
TRAIN_TYPE = "自強(3000)"
TICKETS = 1
RIDE_WEEKDAY = 5            # Monday is 0, so 5 is Saturday

# Tickets go on sale 28 days before the ride. On Fridays the following
# Saturday and Sunday (29 and 30 days ahead) go on sale as well.
BOOKING_DAYS_AHEAD = 28
FRIDAY = 4
FRIDAY_EXTRA_DAYS = 2

# The ID number is read from this environment variable so it is never stored
# in the repository. Without it, a person types the ID in the Chrome window.
ID_ENV_VAR = "TRA_PID"

# ---- How patient to be -------------------------------------------------------
MAX_ATTEMPTS = 5            # how many times to start over when a page does not accept the form
PAGE_SETTLE_SECONDS = 6     # how long to wait for the page scripts to finish after loading
CODE_WAIT_SECONDS = 180     # how long to wait for a person to type the verification code
PERSON_WAIT_SECONDS = 600   # how long to wait for a person to fill and send the booking form
TYPING_PAUSE_SECONDS = 2.5  # the code counts as finished when it stops changing for this long

QUERY_URL = "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime"
BUSINESS_URL = "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip125/query"
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "train_ticket.log")

logger = logging.getLogger("train_ticket")
driver = None


def set_up_logging():
    """Log to the console and to logs/train_ticket.log."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(LOG_FILE, encoding="utf-8")],
    )


def latest_bookable_ride_day(today):
    """The latest Saturday whose tickets are already on sale on the given day."""
    days_ahead = BOOKING_DAYS_AHEAD + (FRIDAY_EXTRA_DAYS if today.weekday() == FRIDAY else 0)
    last_day_on_sale = today + timedelta(days=days_ahead)
    return last_day_on_sale - timedelta(days=(last_day_on_sale.weekday() - RIDE_WEEKDAY) % 7)


def browser_was_closed(error):
    """True when the error means the Chrome window is gone, for example closed by the person."""
    if isinstance(error, (InvalidSessionIdException, NoSuchWindowException)):
        return True
    message = str(getattr(error, "msg", "") or "")
    return any(sign in message for sign in ("target frame detached", "not connected to DevTools",
                                            "disconnected:", "chrome not reachable"))


def hide_id_numbers(text):
    """Replace anything that looks like an ID or passport number before it is logged."""
    return re.sub(r"\b[A-Z]{1,2}\d{8,9}\b", "**********", text)


# ---- Small browser helpers ---------------------------------------------------

def visible(elements):
    return [element for element in elements if element.is_displayed()]


def click(element):
    """Click an element, also when the floating side menu covers it."""
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    try:
        element.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", element)


def wait_for_page_to_settle(field_id):
    """Wait for the form and for the page scripts that run right after loading.

    Keys typed in the first second after loading are dropped by the page, and the
    verification code box only shows up about a second after loading.
    """
    WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.ID, field_id)))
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
        click(button)
        logger.info("Closed the cookie notice.")
        return


def type_into(field_id, value, keys=None, secret=False):
    """Type into a text field and confirm the field really holds the value.

    keys: what to type when it differs from the value the field ends up with.
    The date fields add the slashes themselves, so only the digits are typed.
    """
    for _ in range(10):
        field = driver.find_element(By.ID, field_id)
        field.clear()
        field.send_keys(keys or value)
        time.sleep(0.3)
        if field.get_attribute("value") == value:
            logger.info("Entered %s: %s", field_id, "(hidden)" if secret else value)
            return field
        time.sleep(0.5)
    raise RuntimeError(f"Could not fill the field {field_id}")


def type_date(field_id, ride_day):
    text = ride_day.strftime("%Y/%m/%d")
    field = type_into(field_id, text, keys=ride_day.strftime("%Y%m%d"))
    field.send_keys(Keys.ESCAPE)  # close the calendar that opens under the field


def page_messages():
    """Visible notices, warnings and error texts on the page."""
    selectors = ".alert, .error, .mag-error, .errorDiv, label.error"
    texts = [" ".join(element.text.split()) for element in visible(driver.find_elements(By.CSS_SELECTOR, selectors))]
    return [hide_id_numbers(text) for text in dict.fromkeys(texts) if text]


def log_new_messages(known_messages):
    """Log the messages that were not on the page before the form was sent."""
    for message in page_messages():
        if message not in known_messages:
            logger.info("Page message: %s", message if len(message) <= 200 else message[:200] + "…")


def wait_for_person_to_type_code():
    """Wait until a person has typed the verification code in the browser.

    Returns "none" (no code box), "typed", "submitted" (the person pressed
    Enter or the form button) or "timeout".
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
        logger.info("The form was sent from the browser.")
        return "submitted"
    return "timeout"


def wait_until_page_changes(old_element, seconds, known_messages=None):
    """Wait until the page that holds old_element is replaced.

    With known_messages, a message that was not on the page before also counts
    as a change: the page refused the form without reloading.
    """

    def changed(_):
        try:
            old_element.is_enabled()
        except StaleElementReferenceException:
            return True
        if known_messages is None:
            return False
        return any(message not in known_messages for message in page_messages())

    try:
        WebDriverWait(driver, seconds).until(changed)
    except TimeoutException:
        return False
    time.sleep(1.5)
    return True


# ---- Step 1: query the trains -------------------------------------------------

def fill_query_form(ride_day):
    type_date("calendar1", ride_day)
    type_into("endStation", END_STATION)
    type_into("startStation", START_STATION)
    Select(driver.find_element(By.ID, "startTime1")).select_by_value(WINDOW_START)
    Select(driver.find_element(By.ID, "endTime1")).select_by_value(WINDOW_END)
    logger.info("Time range: %s to %s", WINDOW_START, WINDOW_END)


def read_trains():
    """Read the result page. Regular seats and 騰雲座艙 are listed as separate rows."""
    return driver.execute_script("""
        return Array.from(document.querySelectorAll('tr.trip-column, tr.businessTrip-column')).map(row => {
          const cells = row.querySelectorAll('td');
          const link = row.querySelector('.train-number a');
          const icon = row.querySelector('td.ticketleft div');
          return {
            business: row.classList.contains('businessTrip-column'),
            departure: cells[0].textContent.trim(),
            arrival: cells[1].textContent.trim(),
            name: link ? link.textContent.trim() : '',
            // A red cross icon means no seats. The hidden text next to it is not reliable.
            has_seats: !!icon && !icon.classList.contains('times'),
            seats_text: icon ? icon.textContent.trim() : '',
            has_booking_button: !!row.querySelector('td.check-way button'),
          };
        });""")


def query_trains(ride_day):
    """Returns the list of trains on the result page, or None when the query was not accepted."""
    driver.get(QUERY_URL)
    logger.info("Opened the seat query page.")
    wait_for_page_to_settle("startStation")
    close_cookie_banner()
    fill_query_form(ride_day)

    state = wait_for_person_to_type_code()
    if state == "timeout":
        logger.error("Nobody typed the verification code in time.")
        return None
    known_messages = []
    if state != "submitted":
        search_button = driver.find_element(By.ID, "searchButton")
        known_messages = page_messages()
        click(search_button)
        logger.info("Clicked the search button.")
        wait_until_page_changes(search_button, 20, known_messages)
    else:
        time.sleep(3)

    log_new_messages(known_messages)
    trains = read_trains()
    if trains:
        return trains
    if "/search" in driver.current_url and not visible(driver.find_elements(By.ID, "verifyCode")):
        return []  # the query was accepted and no train has seats
    return None


def number_of(train):
    return re.search(r"(\d+)$", train["name"]).group(1)


def pick_trains(trains):
    """Split the wanted trains into those with regular seats and those with 騰雲座艙 seats."""
    wanted = [train for train in trains
              if train["name"].startswith(TRAIN_TYPE) and WINDOW_START <= train["departure"] < WINDOW_END]
    for train in wanted:
        logger.info("  %s -> %s  %s  %s  %s", train["departure"], train["arrival"], train["name"],
                    "騰雲座艙" if train["business"] else "一般座",
                    "有座位" if train["has_seats"] else "沒有座位")
    regular = [train for train in wanted
               if not train["business"] and train["has_seats"] and train["has_booking_button"]]
    business = [train for train in wanted if train["business"] and train["has_seats"]]
    return regular, business


# ---- Step 2: the booking form -------------------------------------------------

def open_regular_booking_form(train):
    """Press the 訂票 button of the train's row. The form opens in a new window."""
    for row in driver.find_elements(By.CSS_SELECTOR, "tr.trip-column"):
        if row.find_element(By.CSS_SELECTOR, ".train-number a").text.strip() == train["name"]:
            button = row.find_element(By.CSS_SELECTOR, "td.check-way button")
            break
    else:
        raise RuntimeError(f"The row of {train['name']} is gone")

    windows_before = set(driver.window_handles)
    click(button)
    WebDriverWait(driver, 20).until(lambda d: len(d.window_handles) > len(windows_before))
    driver.switch_to.window((set(driver.window_handles) - windows_before).pop())
    wait_for_page_to_settle("pid")
    close_cookie_banner()
    logger.info("Opened the booking form for %s.", train["name"])


def select_value(field_id, value):
    """Choose an option of a drop-down list by its value and confirm it was chosen."""
    select = Select(driver.find_element(By.ID, field_id))
    if value not in [option.get_attribute("value") for option in select.options]:
        raise RuntimeError(f"The list {field_id} has no choice {value}")
    select.select_by_value(value)
    if select.first_selected_option.get_attribute("value") != value:
        raise RuntimeError(f"Could not choose {value} in {field_id}")
    logger.info("Chose %s: %s", field_id, select.first_selected_option.text.strip())


def prepare_full_booking_form(train, ride_day):
    """The usual booking page arrives filled in. Make sure it is for the right train."""
    expected = {
        "trainNoList1": number_of(train),
        "rideDate1": ride_day.strftime("%Y/%m/%d"),
        "startStation": START_STATION,
        "endStation": END_STATION,
    }
    for field_id, value in expected.items():
        found = driver.find_element(By.ID, field_id).get_attribute("value")
        if found != value:
            raise RuntimeError(f"The booking form has {field_id} = {found}, expected {value}")
    if driver.find_element(By.ID, "normalQty").get_attribute("value") != str(TICKETS):
        type_into("normalQty", str(TICKETS))
    return visible(driver.find_elements(By.CSS_SELECTOR, "#queryForm input[type=submit]"))[0]


def prepare_simple_booking_form(train, ride_day):
    """The 效能版 booking page arrives empty: stations, date and train have to be chosen here.

    The site serves this page in place of the usual one during announced service pauses.
    """
    select_value("startStation0", START_STATION.split("-")[0])
    select_value("endStation0", END_STATION.split("-")[0])
    select_value("rideDate0", ride_day.strftime("%Y/%m/%d"))
    type_into("trainNo1", number_of(train))
    select_value("normalQty0", str(TICKETS))
    return driver.find_element(By.ID, "submitBtn")


def prepare_booking_form(train, ride_day):
    """Get the booking form ready except for the ID number. Returns the button that sends it."""
    if driver.find_elements(By.ID, "startStation0"):
        logger.info("This is the 效能版 booking page.")
        send_button = prepare_simple_booking_form(train, ride_day)
    elif driver.find_elements(By.ID, "trainNoList1"):
        send_button = prepare_full_booking_form(train, ride_day)
    else:
        raise RuntimeError(f"Unknown booking page: {driver.current_url}")
    logger.info("Booking form ready: train %s, %s, %s to %s, %s ticket(s).", number_of(train),
                ride_day.strftime("%Y/%m/%d"), START_STATION, END_STATION, TICKETS)
    return send_button


def booking_outcome(known_messages):
    """Returns "booked", "rejected" (the form is back) or "unknown"."""
    body_text = hide_id_numbers(driver.find_element(By.TAG_NAME, "body").text)
    log_new_messages(known_messages)
    if visible(driver.find_elements(By.ID, "pid")):
        return "rejected"
    if "訂票代碼" in body_text or "訂票成功" in body_text:
        keywords = ("訂票代碼", "訂票成功", "車次", "乘車日期", "座位", "車廂", "付款", "取票", "期限", "票價")
        for line in body_text.splitlines():
            if any(keyword in line for keyword in keywords):
                logger.info("  %s", " ".join(line.split()))
        return "booked"
    logger.info("Now at %s. Page text starts with: %s", driver.current_url, " ".join(body_text.split())[:600])
    return "unknown"


def send_booking_form(train, ride_day, dry_run=False):
    """Fill what is still missing in the booking form and send it.

    Returns "booked", "rejected", "timeout", "unknown" or "dry run". The form is
    never sent a second time when the outcome of the first time is unknown.
    """
    id_number = os.environ.get(ID_ENV_VAR, "").strip()
    for attempt in range(1, MAX_ATTEMPTS + 1):
        send_button = prepare_booking_form(train, ride_day)
        id_field = driver.find_element(By.ID, "pid")
        known_messages = page_messages()

        if id_number:
            type_into("pid", id_number, secret=True)
        if dry_run:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", send_button)
            logger.info("Dry run: the form is filled and was not sent.")
            return "dry run"

        if id_number:
            state = wait_for_person_to_type_code()
            if state == "timeout":
                logger.error("Nobody typed the verification code in time.")
                return "timeout"
            if state != "submitted":
                click(send_button)
                logger.info("Clicked the 訂票 button.")
        else:
            driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center'}); arguments[0].focus();", id_field)
            logger.info(">>> %s is not set. In the Chrome window: type your ID number%s, then press 訂票 "
                        "(waiting up to %s s).", ID_ENV_VAR,
                        " and the verification code" if visible(driver.find_elements(By.ID, "verifyCode")) else "",
                        PERSON_WAIT_SECONDS)

        # While a person is typing, only a new page counts: messages come and go as they type.
        if id_number:
            changed = wait_until_page_changes(id_field, 30, known_messages)
        else:
            changed = wait_until_page_changes(id_field, PERSON_WAIT_SECONDS)
        if not changed:
            logger.error("The booking form was not sent in time.")
            return "timeout"
        outcome = booking_outcome(known_messages)
        if outcome != "rejected":
            return outcome
        logger.warning("The booking form was not accepted (attempt %s of %s).", attempt, MAX_ATTEMPTS)
        wait_for_page_to_settle("pid")
        if id_number and not visible(driver.find_elements(By.ID, "verifyCode")):
            # Sending the same form again would get the same answer.
            return "rejected"
    return "rejected"


def fill_business_form(ride_day, business_trains):
    """Fill the 騰雲座艙 form and leave it to the person to press 查詢 and go on from there."""
    driver.get(BUSINESS_URL)
    wait_for_page_to_settle("pid")
    close_cookie_banner()
    id_number = os.environ.get(ID_ENV_VAR, "").strip()
    if id_number:
        type_into("pid", id_number, secret=True)
    type_into("startStation1", START_STATION)
    type_into("endStation1", END_STATION)
    type_date("rideDate1", ride_day)

    if business_trains:
        # 依車次: up to three train numbers, in order of departure.
        for index, train in enumerate(business_trains[:3], start=1):
            type_into(f"trainNoList{index}", number_of(train))
    else:
        # 依時段: the result page listed no 騰雲座艙 seat, so let the booking page look itself.
        click(driver.find_element(By.ID, "orderType2"))
        WebDriverWait(driver, 10).until(lambda d: visible(d.find_elements(By.ID, "startTime1")))
        Select(driver.find_element(By.ID, "startTime1")).select_by_value(WINDOW_START)
        Select(driver.find_element(By.ID, "endTime1")).select_by_value(WINDOW_END)
        logger.info("Booking by time: %s to %s", WINDOW_START, WINDOW_END)
    if driver.find_element(By.ID, "businessQty1").get_attribute("value") != str(TICKETS):
        type_into("businessQty1", str(TICKETS))
    logger.info(">>> The 騰雲座艙 form is filled%s. Press 查詢 in the Chrome window and continue there.",
                "" if id_number else " except for your ID number")


# ---- Main ---------------------------------------------------------------------

def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ride_date", nargs="?",
                        help="ride date as YYYY/MM/DD (default: the latest Saturday open for booking)")
    parser.add_argument("--business", action="store_true",
                        help="skip the regular seats and go straight to the 騰雲座艙 form")
    parser.add_argument("--query-only", action="store_true",
                        help="list the trains and stop before any booking form")
    parser.add_argument("--dry-run", action="store_true",
                        help="fill the booking form but do not send it")
    return parser.parse_args()


def run(arguments):
    """Returns True when a ticket was booked or a filled form was handed to the person."""
    if arguments.ride_date:
        ride_day = datetime.strptime(arguments.ride_date, "%Y/%m/%d").date()
    else:
        ride_day = latest_bookable_ride_day(date.today())
    logger.info("Ride date: %s (%s). Looking for %s from %s to %s, leaving %s or later and before %s.",
                ride_day.strftime("%Y/%m/%d"), ride_day.strftime("%A"), TRAIN_TYPE,
                START_STATION, END_STATION, WINDOW_START, WINDOW_END)

    trains = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        logger.info("Query attempt %s of %s", attempt, MAX_ATTEMPTS)
        trains = query_trains(ride_day)
        if trains is not None:
            break
        logger.warning("The query was not accepted. Starting over.")
    if trains is None:
        logger.error("Stopped after %s query attempts without a result.", MAX_ATTEMPTS)
        return False

    logger.info("The page lists %s rows. Wanted trains:", len(trains))
    regular, business = pick_trains(trains)
    if arguments.query_only:
        logger.info("Query only: %s train(s) with regular seats, %s with 騰雲座艙 seats.",
                    len(regular), len(business))
        return True

    if regular and not arguments.business:
        train = regular[0]
        logger.info("Booking a regular seat on %s (%s -> %s).", train["name"], train["departure"], train["arrival"])
        open_regular_booking_form(train)
        outcome = send_booking_form(train, ride_day, dry_run=arguments.dry_run)
        if outcome == "booked":
            logger.info("Booked. The details are in the Chrome window.")
            return True
        if outcome == "dry run":
            return True
        logger.error("Regular seat not booked (%s). Check the Chrome window.", outcome)
        return False

    if arguments.business:
        logger.info("Asked to skip the regular seats. Going to 騰雲座艙.")
    else:
        logger.info("No regular seat on a %s train in the time window. Going to 騰雲座艙.", TRAIN_TYPE)
    fill_business_form(ride_day, business)
    return True


def main():
    global driver
    set_up_logging()
    arguments = parse_arguments()

    # Use default Chrome binary; Selenium Manager (Selenium >= 4.6) selects the driver.
    chrome_options = Options()
    # Keep the browser open after the script ends so the result stays on screen.
    chrome_options.add_experimental_option("detach", True)
    driver = webdriver.Chrome(options=chrome_options)
    try:
        return 0 if run(arguments) else 1
    except (WebDriverException, RuntimeError) as error:
        if browser_was_closed(error):
            logger.error("The Chrome window was closed before the script finished. Nothing more was done.")
        else:
            # logger.exception also prints the traceback, which shows the failing line
            logger.exception("Script stopped because of an error.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
