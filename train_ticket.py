from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Use default Chrome binary (no need to specify binary_location)
chrome_options = Options()
logger.info("Default Chrome binary used.")
# No Chromedriver path is given: Selenium Manager (Selenium >= 4.6) selects the
# driver that matches the installed Chrome version.
logger.info("Chromedriver is selected automatically by Selenium Manager.")

# Initialize WebDriver
driver = webdriver.Chrome(options=chrome_options)

try:
    driver.get("https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime") 
    logger.info("Navigated to the Railway website.")

    # Step 1: Input the destination station
    destination_input = driver.find_element(By.ID, "endStation")  # Locate the input field by ID
    destination_input.clear()  # Clear any pre-filled data
    destination_input.send_keys("0990-松山")  
    logger.info("Entered destination station: 0990-松山")
    # Step 2: Input the departure station
    departure_input = driver.find_element(By.ID, "startStation")  # Locate the input field by ID
    departure_input.clear()  # Clear any pre-filled data
    departure_input.send_keys("1100")
    logger.info("Entered departure station: 1100")


    # Step 3: Select the start time "00:00"
    time_dropdown = Select(driver.find_element(By.ID, "startTime1"))  # Locate the dropdown by ID
    time_dropdown.select_by_value("00:00")  # Select the option with the value "00:00"
    logger.info("Selected time: 00:00")

    # Wait for the iframe to be present and switch to it
    WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.XPATH, "//iframe[contains(@src, 'recaptcha')]")))
    iframe = driver.find_element(By.XPATH, "//iframe[contains(@src, 'recaptcha')]")
    driver.switch_to.frame(iframe)
    
    # Locate the "I'm not a robot" checkbox
    checkbox = WebDriverWait(driver, 10).until(EC.element_to_be_clickable((By.ID, "recaptcha-anchor")))
    
    # Click the checkbox
    checkbox.click()
    logger.info("Clicked the CAPTCHA checkbox.")
    
    # Optional: Wait for manual CAPTCHA solving (if needed)
    WebDriverWait(driver, 60).until(EC.presence_of_element_located((By.XPATH, "//div[@class='recaptcha-success']")))  # Adjust as needed
    
    # Switch back to the main content
    driver.switch_to.default_content()

    # Wait for the search button to be clickable, then click it once
    search_button = WebDriverWait(driver, 1).until(
        EC.element_to_be_clickable((By.ID, "searchButton"))
    )
    search_button.click()
    logger.info("Clicked the search button.")

except Exception:
    # logger.exception also prints the traceback, which shows the failing line
    logger.exception("Script stopped because of an error.")

# finally:
#     # Close the browser
#     driver.quit()
#     logger.info("Closed the browser.")
