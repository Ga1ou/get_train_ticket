from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Use default Chrome binary (no need to specify binary_location)
chrome_options = Options()
logger.info("Default Chrome binary used.")
# Specify the Chromedriver path
service = Service("/home/shaun/.cache/selenium/chromedriver/linux64/131.0.6778.87/chromedriver")

logger.info("Chromedriver path set to: " + str(service))

# Initialize WebDriver
driver = webdriver.Chrome(service=service, options=chrome_options)

try:
    driver.get("https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime") 
    logger.info("Navigated to the Railway website.")

    # Step 1: Input the destination station
    destination_input = driver.find_element(By.ID, "endStation")  # Locate the input field by ID
    destination_input.clear()  # Clear any pre-filled data
    destination_input.send_keys("0990-松山")  
    logger.info("Entered destination station: 0990-松山")
    # Step 1: Input the destination station
    destination_input = driver.find_element(By.ID, "startStation")  # Locate the input field by ID
    destination_input.clear()  # Clear any pre-filled data
    destination_input.send_keys("1100")  
    logger.info("Entered destination station: 1100")


    # Step 2: Select the time "07:00"
    time_dropdown = Select(driver.find_element(By.ID, "startTime1"))  # Locate the dropdown by ID
    time_dropdown.select_by_value("00:00")  # Select the option with the value "07:00"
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

    # Wait for the search button to be present
    search_button = WebDriverWait(driver, 1).until(
        EC.element_to_be_clickable((By.CLASS_NAME, "btn btn-3d"))
    )
    search_button.click()
    driver.execute_script("arguments[0].click();", search_button)
    search_button.click()
    search_button = WebDriverWait(driver, 1).until(
        EC.element_to_be_clickable((By.ID, "searchButton"))
    )
    # Click the search button
    search_button.click()

    search_button = WebDriverWait(driver, 1).until(
    EC.element_to_be_clickable((By.XPATH, "//button[@id='searchButton']"))
    )
    search_button.click()
    logger.info("Clicked the final search button.")

except Exception as e:
    logger.error(f"Error interacting with CAPTCHA or search button: {e}")

# finally:
#     # Close the browser
#     driver.quit()
#     logger.info("Closed the browser.")
