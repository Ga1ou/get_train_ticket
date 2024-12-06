from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options


# Use default Chrome binary (no need to specify binary_location)
chrome_options = Options()

# Specify the Chromedriver path
service = Service("/home/shaun/.cache/selenium/chromedriver/linux64/131.0.6778.87/chromedriver")

# Initialize WebDriver
driver = webdriver.Chrome(service=service, options=chrome_options)

driver.get("https://www.railway.gov.tw/tra-tip-web/tip/tip001/tip119/queryTime")

try:
    # Wait for the iframe to be present and switch to it
    WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.XPATH, "//iframe[contains(@src, 'recaptcha')]")))
    iframe = driver.find_element(By.XPATH, "//iframe[contains(@src, 'recaptcha')]")
    driver.switch_to.frame(iframe)
    
    # Locate the "I'm not a robot" checkbox
    checkbox = WebDriverWait(driver, 10).until(EC.element_to_be_clickable((By.ID, "recaptcha-anchor")))
    
    # Click the checkbox
    checkbox.click()
    print("Clicked the CAPTCHA checkbox.")
    
    # Optional: Wait for manual CAPTCHA solving (if needed)
    WebDriverWait(driver, 60).until(EC.presence_of_element_located((By.XPATH, "//div[@class='recaptcha-success']")))  # Adjust as needed
    
    # Switch back to the main content
    driver.switch_to.default_content()

except Exception as e:
    print(f"Error interacting with CAPTCHA: {e}")

finally:
    # Close the browser
    driver.quit()
