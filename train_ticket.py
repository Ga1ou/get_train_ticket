"""Find a train on the Taiwan Railway site and book it.

Run it on Monday (or any day): it picks the latest Saturday that is open for
booking, looks for 自強(3000) trains in the time window, and opens the booking
form for the first one with regular seats. When no regular seat is listed it
opens the 騰雲座艙 (business class) form instead.

The stations, weekday, time window, train type and number of tickets below are
the defaults. A person can change them in the settings window (--setup, or
every run of the .exe), which saves them in settings.ini.

There are two ways to book, chosen in the settings window:
- "chrome": the script drives a Chrome window and fills the pages in, as described above.
- "own_browser": the script opens the booking page in the person's own browser, the
  same as clicking a bookmark, and shows a cheat sheet that stays on top: what to fill
  in, and buttons that copy the ID number, the stations and the date. It can wait for
  a set time before opening the page. The script does not control that browser.

The script never reads or solves the verification picture. When the page shows
one, a person types the code.
"""
import argparse
import configparser
import logging
import os
import re
import sys
import time
import webbrowser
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
TRAIN_TYPES = ("自強(3000)", "太魯閣", "普悠瑪", "自強", "莒光", "復興")  # the six on the railway's booking page
TRAIN_TYPE = "自強(3000)"    # one of TRAIN_TYPES; "" takes any train type
TICKETS = 1
RIDE_WEEKDAY = 5            # Monday is 0, so 5 is Saturday

# ---- How to book ------------------------------------------------------------
MODES = ("chrome", "own_browser")
MODE = "chrome"             # "chrome": the script fills the pages in a Chrome window.
                            # "own_browser": the person books in their own browser, with a cheat sheet.
OPEN_AT = ""                # own_browser only: "" opens the page right away, "HH:MM" waits for that time

# Tickets go on sale 28 days before the ride. On Fridays the following
# Saturday and Sunday (29 and 30 days ahead) go on sale as well.
BOOKING_DAYS_AHEAD = 28
FRIDAY = 4
FRIDAY_EXTRA_DAYS = 2

# The folder that holds .env/ and logs/. Packaged as an .exe (PyInstaller), __file__
# points into a temporary folder that is deleted afterwards, so use the folder of the .exe.
FROZEN = getattr(sys, "frozen", False)
APP_DIR = os.path.dirname(sys.executable if FROZEN else os.path.abspath(__file__))

# What the person chose in the settings window. It replaces the values above.
SETTINGS_FILE = os.path.join(APP_DIR, "settings.ini")
MAX_TICKETS = 6  # the most tickets the railway sells in one booking

# The ID number is never stored in the repository. It is read from this
# environment variable, or else from the first line of the file below, which
# git ignores. Without either, a person types the ID in the Chrome window.
ID_ENV_VAR = "TRA_PID"
ID_FILE = os.path.join(APP_DIR, ".env", "id.txt")

# ---- How patient to be -------------------------------------------------------
MAX_ATTEMPTS = 5            # how many times to start over when a page does not accept the form
PAGE_SETTLE_SECONDS = 6     # how long to wait for the page scripts to finish after loading
CODE_WAIT_SECONDS = 180     # how long to wait for a person to type the verification code
PERSON_WAIT_SECONDS = 600   # how long to wait for a person to fill and send the booking form
# The person is expected to press Enter after the code. Only when the code has not changed
# for this long does the script press the button for them. It used to be 2.5 seconds: on
# 2026-12-02 that sent two half-typed codes while the person was still reading the picture.
TYPING_PAUSE_SECONDS = 8

QUERY_URL = "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime"
NO_RESULT_TEXT = "查無資料"  # shown by the result page when no train has seats
BUSINESS_URL = "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip125/query"
# 個人訂票, the 快速 tab: one page that books the first train with seats in a time range.
# This is the page the person fills in themselves in "own_browser" mode.
BOOKING_URL = "https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip121/query"
LOG_FILE = os.path.join(APP_DIR, "logs", "train_ticket.log")
# One line per booking the script made, so that a second run does not book the same date again.
BOOKED_FILE = os.path.join(APP_DIR, "logs", "booked.txt")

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


def current_settings():
    return {"start_station": START_STATION, "end_station": END_STATION,
            "window_start": WINDOW_START, "window_end": WINDOW_END,
            "train_type": TRAIN_TYPE, "tickets": TICKETS, "ride_weekday": RIDE_WEEKDAY,
            "mode": MODE, "open_at": OPEN_AT}


def check_settings(settings):
    """Raise ValueError with the reason when the settings cannot be used."""
    for key in ("start_station", "end_station"):
        if not re.fullmatch(r"\d{4}-\S+", settings[key]):
            raise ValueError("%s must look like 1000-臺北, not %r" % (key, settings[key]))
    if settings["start_station"] == settings["end_station"]:
        raise ValueError("start_station and end_station are the same")
    for key in ("window_start", "window_end"):
        if not re.fullmatch(r"([01]\d|2[0-3]):(00|30)|23:59", settings[key]):
            raise ValueError("%s must be a half hour like 09:30, not %r" % (key, settings[key]))
    if settings["window_start"] >= settings["window_end"]:
        raise ValueError("window_start must be earlier than window_end")
    if not 1 <= settings["tickets"] <= MAX_TICKETS:
        raise ValueError("tickets must be 1 to %s" % MAX_TICKETS)
    if not 0 <= settings["ride_weekday"] <= 6:
        raise ValueError("ride_weekday must be 0 (Monday) to 6 (Sunday)")
    if settings["train_type"] and settings["train_type"] not in TRAIN_TYPES:
        raise ValueError("train_type must be empty or one of %s, not %r"
                         % (", ".join(TRAIN_TYPES), settings["train_type"]))
    if settings["mode"] not in MODES:
        raise ValueError("mode must be chrome or own_browser, not %r" % settings["mode"])
    if settings["open_at"] and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", settings["open_at"]):
        raise ValueError("open_at must be empty or a time like 00:00, not %r" % settings["open_at"])


def apply_settings(settings):
    global START_STATION, END_STATION, WINDOW_START, WINDOW_END, TRAIN_TYPE, TICKETS, RIDE_WEEKDAY, MODE, OPEN_AT
    check_settings(settings)
    START_STATION, END_STATION = settings["start_station"], settings["end_station"]
    WINDOW_START, WINDOW_END = settings["window_start"], settings["window_end"]
    TRAIN_TYPE, TICKETS, RIDE_WEEKDAY = settings["train_type"], settings["tickets"], settings["ride_weekday"]
    MODE, OPEN_AT = settings["mode"], settings["open_at"]


def read_settings_file():
    """The settings saved in settings.ini, or None when there is no such file."""
    parser = configparser.ConfigParser(interpolation=None)
    if not parser.read(SETTINGS_FILE, encoding="utf-8-sig"):
        return None
    settings = current_settings()
    saved = parser["route"] if parser.has_section("route") else {}
    for key in settings:
        if key in saved:
            value = saved[key].strip()
            try:
                settings[key] = int(value) if key in ("tickets", "ride_weekday") else value
            except ValueError:
                raise ValueError("%s must be a number, not %r" % (key, value)) from None
    check_settings(settings)
    return settings


def write_settings_file(settings):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as file:
        file.write("# 由設定視窗寫入。可以用記事本改，或刪掉這個檔案回到預設值。\n"
                   "# ride_weekday: 0 是週一，5 是週六，6 是週日。\n"
                   "# train_type: " + "、".join(TRAIN_TYPES) + " 其中一個，留空表示不限車種。\n"
                   "# mode: chrome 是程式開 Chrome 自動填表；own_browser 是開你自己的瀏覽器加一張小抄。\n"
                   "# open_at: 只有 own_browser 會用。留空是馬上開網頁，寫 00:00 這樣的時間就等到那時才開。\n"
                   "[route]\n")
        for key, value in settings.items():
            file.write("%s = %s\n" % (key, value))


def train_type_name():
    return TRAIN_TYPE or "any type"


def latest_bookable_ride_day(today, weekday=None):
    """The latest day of the wanted weekday whose tickets are already on sale on the given day."""
    weekday = RIDE_WEEKDAY if weekday is None else weekday
    days_ahead = BOOKING_DAYS_AHEAD + (FRIDAY_EXTRA_DAYS if today.weekday() == FRIDAY else 0)
    last_day_on_sale = today + timedelta(days=days_ahead)
    return last_day_on_sale - timedelta(days=(last_day_on_sale.weekday() - weekday) % 7)


def next_time(now, time_of_day):
    """The next moment the clock shows time_of_day ("HH:MM"). The minute that is running counts."""
    hour, minute = (int(part) for part in time_of_day.split(":"))
    moment = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return moment if now < moment + timedelta(minutes=1) else moment + timedelta(days=1)


def ride_day_at_opening(now, weekday=None, open_at=None):
    """The ride date for "own_browser": the latest wanted weekday on sale on the day the page opens.

    Waiting for 00:00 opens the page on the next day, when one more day is on sale.
    """
    open_at = OPEN_AT if open_at is None else open_at
    opening = next_time(now, open_at) if open_at else now
    return latest_bookable_ride_day(opening.date(), weekday)


def read_id_file():
    """The ID number saved in the ID file, or an empty string."""
    try:
        with open(ID_FILE, encoding="utf-8-sig") as file:
            lines = [line.strip() for line in file if line.strip()]
    except FileNotFoundError:
        return ""
    return lines[0] if lines else ""


def write_id_file(id_number):
    """Save the ID number typed in the settings window. An empty one removes the file."""
    if id_number:
        os.makedirs(os.path.dirname(ID_FILE), exist_ok=True)
        with open(ID_FILE, "w", encoding="utf-8") as file:
            file.write(id_number + "\n")
    elif os.path.exists(ID_FILE):
        os.remove(ID_FILE)


def read_id_number():
    """The ID number from the environment variable, else from the ID file, else an empty string."""
    return os.environ.get(ID_ENV_VAR, "").strip() or read_id_file()


def recorded_booking(ride_day):
    """The record of a booking this script already made for the ride date, or None."""
    try:
        with open(BOOKED_FILE, encoding="utf-8") as file:
            lines = [line.strip() for line in file if line.strip()]
    except FileNotFoundError:
        return None
    wanted = ride_day.strftime("%Y/%m/%d")
    for line in lines:
        if line.split("\t")[0] == wanted:
            return line.replace("\t", ", ")
    return None


def record_booking(ride_day, train, booking_code):
    """Remember a booking: ride date, train, booking code and when it was made."""
    os.makedirs(os.path.dirname(BOOKED_FILE), exist_ok=True)
    with open(BOOKED_FILE, "a", encoding="utf-8") as file:
        file.write("\t".join([ride_day.strftime("%Y/%m/%d"), train["name"], "code " + (booking_code or "unknown"),
                              "booked " + datetime.now().strftime("%Y-%m-%d %H:%M")]) + "\n")


def booking_code_on_page():
    """The booking code shown on the page after a successful booking, or None."""
    match = re.search(r"訂票代碼\D{0,10}(\d{5,})", driver.find_element(By.TAG_NAME, "body").text)
    return match.group(1) if match else None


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


def code_is_finished(value, idle_seconds, max_length=None):
    """True when the script may press the button in place of the person.

    value: what the code box holds. idle_seconds: how long it has not changed.
    max_length: how many characters the box takes, when the page says so.
    """
    if not value:
        return False
    if max_length and len(value) >= max_length:
        return idle_seconds >= 0.5
    return idle_seconds >= TYPING_PAUSE_SECONDS


def wait_for_person_to_type_code():
    """Wait until a person has typed the verification code in the browser.

    Returns "none" (no code box), "typed" (the code stopped changing, the script
    presses the button), "submitted" (the person pressed Enter or the form
    button) or "timeout".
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
    logger.info(">>> Please type the verification code in the Chrome window, then press Enter "
                "(waiting up to %s s).", CODE_WAIT_SECONDS)

    deadline = time.time() + CODE_WAIT_SECONDS
    last_value = ""
    last_change = time.time()
    try:
        while time.time() < deadline:
            value = code_input.get_attribute("value") or ""
            if value != last_value:
                last_value = value
                last_change = time.time()
            elif code_is_finished(value, time.time() - last_change, max_length):
                logger.info("Verification code typed (%s characters) and left alone for %s s. "
                            "Pressing the button for the person.", len(value), TYPING_PAUSE_SECONDS)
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
    # An accepted query without any train says so. Anything else is a refusal,
    # for example a wrong verification code, and must not be read as "no seats".
    if any(NO_RESULT_TEXT in message for message in page_messages()):
        return []
    return None


def number_of(train):
    return re.search(r"(\d+)$", train["name"]).group(1)


def is_wanted_type(name):
    """True when the train's name is the wanted type followed by the train number.

    The whole type has to match, so 自強 does not take the 自強(3000) trains.
    """
    return not TRAIN_TYPE or re.fullmatch(re.escape(TRAIN_TYPE) + r"\s*\d+", name) is not None


def pick_trains(trains):
    """Split the wanted trains into those with regular seats and those with 騰雲座艙 seats."""
    wanted = [train for train in trains
              if is_wanted_type(train["name"]) and WINDOW_START <= train["departure"] < WINDOW_END]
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
    id_number = read_id_number()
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
            logger.info(">>> No ID number is set. In the Chrome window: type your ID number%s, then press 訂票 "
                        "(waiting up to %s s).",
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
    id_number = read_id_number()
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


# ---- Booking in the person's own browser ---------------------------------------

def what_to_fill_in(ride_day):
    """The fields of the 快速 booking page, top to bottom, without the ID number.

    Each one is (name on the page, what to choose, text worth copying or None).
    The station boxes take "code-name", which is also what the page shows after a choice.
    """
    day = ride_day.strftime("%Y/%m/%d")
    return [
        ("出發站", START_STATION.split("-", 1)[1], START_STATION),
        ("抵達站", END_STATION.split("-", 1)[1], END_STATION),
        ("行程類型", "單程", None),
        ("訂票方式", "依時段", None),
        ("一般座票數", "%s 張" % TICKETS, None),
        ("日期", day, day),
        ("時段", "%s 到 %s" % (WINDOW_START, WINDOW_END), None),
        ("車種", TRAIN_TYPE or "不用點（不限車種）", None),
    ]


def open_booking_page():
    """Open the booking page in the person's default browser, the same as clicking a bookmark."""
    if webbrowser.open(BOOKING_URL, new=2):
        logger.info("Opened the booking page in the default browser.")
        return True
    logger.error("Could not hand the page to a browser. Open it yourself: %s", BOOKING_URL)
    return False


def book_in_own_browser(ride_day=None, show_sheet=True, now=None):
    """Open the booking page in the person's own browser and tell them what to fill in.

    ride_day: a date to use, or None for the latest wanted weekday on sale when the page opens.
    show_sheet: show the cheat sheet window. Without it the choices are only logged.
    Returns True when the page was opened.
    """
    now = now or datetime.now()
    opens_at = next_time(now, OPEN_AT) if OPEN_AT else None
    if ride_day is None:
        ride_day = ride_day_at_opening(now)
    rows = what_to_fill_in(ride_day)
    logger.info("Ride date: %s (%s). The person books in their own browser. To fill in on the page:",
                ride_day.strftime("%Y/%m/%d"), ride_day.strftime("%A"))
    for name, value, _ in rows:
        logger.info("  %s: %s", name, value)
    earlier_booking = recorded_booking(ride_day)
    if earlier_booking:
        logger.warning("This script already booked for this date: %s.", earlier_booking)

    if show_sheet:
        from settings_window import show_cheat_sheet
        if opens_at:
            logger.info("The cheat sheet opens the booking page at %s.", opens_at.strftime("%Y/%m/%d %H:%M"))
        opened = show_cheat_sheet(rows, read_id_number(), opens_at, open_booking_page, earlier_booking)
        if not opened:
            logger.info("The cheat sheet was closed before the booking page was opened.")
        return opened

    if opens_at:
        logger.info("Waiting until %s to open the booking page.", opens_at.strftime("%Y/%m/%d %H:%M"))
        while datetime.now() < opens_at:
            time.sleep(min(1.0, max(0.05, (opens_at - datetime.now()).total_seconds())))
    return open_booking_page()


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
    parser.add_argument("--setup", action="store_true",
                        help="open the settings window to choose the stations, weekday and time first")
    parser.add_argument("--no-window", action="store_true",
                        help="(.exe only) do not open the settings window, use settings.ini as it is")
    parser.add_argument("--again", action="store_true",
                        help="book even when a booking for this ride date is already on record")
    how = parser.add_mutually_exclusive_group()
    how.add_argument("--own-browser", action="store_true",
                     help="open the booking page in your own browser and show a cheat sheet; you fill it in")
    how.add_argument("--chrome", action="store_true",
                     help="let the script fill the pages in a Chrome window, whatever settings.ini says")
    parser.add_argument("--open-at", metavar="HH:MM",
                        help="(own browser) wait for this time before opening the page; \"\" opens it right away")
    parser.add_argument("--no-cheat-sheet", action="store_true",
                        help="(own browser) only open the page and log what to fill in")
    return parser.parse_args()


def run(arguments, ride_day):
    """Returns True when a ticket was booked or a filled form was handed to the person."""
    logger.info("ID number: %s.", "set, the script types it" if read_id_number()
                else "not set, a person types it in the Chrome window")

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
            record_booking(ride_day, train, booking_code_on_page())
            logger.info("Booked. The details are in the Chrome window.")
            return True
        if outcome == "dry run":
            return True
        logger.error("Regular seat not booked (%s). Check the Chrome window.", outcome)
        return False

    if arguments.business:
        logger.info("Asked to skip the regular seats. Going to 騰雲座艙.")
    else:
        logger.info("No regular seat on a %s train in the time window. Going to 騰雲座艙.", train_type_name())
    fill_business_form(ride_day, business)
    return True


def main():
    global driver
    set_up_logging()
    arguments = parse_arguments()
    # The .exe is for people who do not use a terminal, so it always asks in a window.
    use_window = arguments.setup or (FROZEN and not arguments.no_window)
    try:
        saved_settings = read_settings_file()
        if saved_settings:
            apply_settings(saved_settings)
    except ValueError as error:
        if not use_window:
            logger.error("Cannot use %s: %s. Fix the file or delete it.", SETTINGS_FILE, error)
            return 1
        logger.warning("Ignoring %s: %s.", SETTINGS_FILE, error)

    # What was asked for on the command line wins over settings.ini.
    asked = {}
    if arguments.own_browser or arguments.chrome:
        asked["mode"] = "own_browser" if arguments.own_browser else "chrome"
    if arguments.open_at is not None:
        asked["open_at"] = arguments.open_at.strip()
    if asked:
        try:
            apply_settings({**current_settings(), **asked})
        except ValueError as error:
            logger.error("Cannot use what was asked for: %s.", error)
            return 1

    if use_window:
        from settings_window import ask_settings
        answer = ask_settings(current_settings(),
                              lambda weekday, open_at="": ride_day_at_opening(datetime.now(), weekday, open_at),
                              id_number=read_id_file(), dry_run=arguments.dry_run)
        if answer is None:
            logger.info("The settings window was closed without starting. Nothing was done.")
            return 0
        apply_settings(answer["settings"])
        write_settings_file(answer["settings"])
        write_id_file(answer["id_number"])
        arguments.dry_run = answer["dry_run"]
    given_day = datetime.strptime(arguments.ride_date, "%Y/%m/%d").date() if arguments.ride_date else None

    if MODE == "own_browser":
        # The person does everything on the page, so no Chrome window is started here.
        return 0 if book_in_own_browser(given_day, show_sheet=not arguments.no_cheat_sheet) else 1

    ride_day = given_day or latest_bookable_ride_day(date.today())
    logger.info("Ride date: %s (%s). Looking for %s from %s to %s, leaving %s or later and before %s.",
                ride_day.strftime("%Y/%m/%d"), ride_day.strftime("%A"), train_type_name(),
                START_STATION, END_STATION, WINDOW_START, WINDOW_END)

    # Running the script twice must not book twice.
    earlier_booking = recorded_booking(ride_day)
    may_book = not (arguments.query_only or arguments.dry_run)
    if earlier_booking and may_book and not arguments.again and use_window:
        from tkinter import messagebox
        arguments.again = messagebox.askyesno(
            "這一天已經訂過",
            "%s 已經訂過一張：\n%s\n\n要再訂一張嗎？" % (ride_day.strftime("%Y/%m/%d"), earlier_booking))
    if earlier_booking and may_book and not arguments.again:
        logger.info("Already booked for this date: %s. Nothing to do. Use --again to book one more.",
                    earlier_booking)
        return 0

    # Use default Chrome binary; Selenium Manager (Selenium >= 4.6) selects the driver.
    chrome_options = Options()
    # Keep the browser open after the script ends so the result stays on screen.
    chrome_options.add_experimental_option("detach", True)
    driver = webdriver.Chrome(options=chrome_options)
    try:
        return 0 if run(arguments, ride_day) else 1
    except (WebDriverException, RuntimeError) as error:
        if browser_was_closed(error):
            logger.error("The Chrome window was closed before the script finished. Nothing more was done.")
        else:
            # logger.exception also prints the traceback, which shows the failing line
            logger.exception("Script stopped because of an error.")
        return 1


if __name__ == "__main__":
    exit_code = main()
    # Started by double-clicking the .exe, the console closes as soon as the script
    # ends. Keep it open so the person can read what happened. After the cheat sheet
    # there is nothing to read unless something went wrong.
    if FROZEN and sys.stdin and sys.stdin.isatty() and (MODE == "chrome" or exit_code != 0):
        print()
        input("Press Enter to close this window.")
    sys.exit(exit_code)
