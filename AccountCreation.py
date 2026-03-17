import time
import random
import string
import re
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC

class AccountCreation:
    def __init__(self, driver, device_id, user_data):
        self.driver = driver
        self.device_id = device_id
        self.user_data = user_data
    
    def human_delay(self, min_sec=1.0, max_sec=3.0):
        """Pauses execution for a random duration to mimic human hesitation."""
        time.sleep(random.uniform(min_sec, max_sec))

    def human_type(self, element, text):
        """Types string character by character with microscopic delays."""
        for char in text:
            element.send_keys(char)
            time.sleep(random.uniform(0.05, 0.25))
        self.human_delay(0.5, 1.5)
    
    def fetch_phone_number(self):
        """Generates a random formatted Cambodia phone number."""
        # Common Cambodian mobile prefixes
        prefixes = ['10', '11', '12', '17', '69', '70', '86', '93', '96', '98']
        prefix = random.choice(prefixes)
        
        # Cambodia numbers generally have 6 or 7 digits following the 2-digit network prefix
        suffix = ''.join([str(random.randint(0, 9)) for _ in range(6)])
        
        phone = f"+855{prefix}{suffix}"
        print(f"[Device {self.device_id}] Generated Cambodia phone number: {phone}")
        return phone

    def fetch_password(self):
        """Generates a secure, random 12-character alphanumeric proxy password."""
        chars = string.ascii_letters + string.digits + "!@#$%"
        password = ''.join(random.choice(chars) for _ in range(12))
        return password
    
    def create_account(self):
        # Open URL
        print(f"[Device {self.device_id}] Navigating to Facebook...")
        self.driver.get("https://www.facebook.com/reg/")
        
        try:
            # Wait up to 10 seconds for the firstname field to appear (by name)
            print(f"[Device {self.device_id}] Typing First name...")
            first_name_input = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.NAME, "firstname"))
            )
            self.human_delay(1.0, 2.0)
            self.human_type(first_name_input, self.user_data["GivenName"])
            
            # We don't need to wait as much for the second one, it's already there!
            print(f"[Device {self.device_id}] Typing Surname...")
            self.human_delay(0.5, 1.5)
            last_name_input = self.driver.find_element(By.NAME, "lastname")
            self.human_type(last_name_input, self.user_data["Surname"])
            print(f"[Device {self.device_id}] Successfully typed names!")
            
            # Click the "Next" button using its unique attributes from the HTML
            print(f"[Device {self.device_id}] Clicking the 'Next' button...")
            next_button = WebDriverWait(self.driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, "//button[@type='submit' and @value='Next' and @data-sigil='touchable multi_step_next']"))
            )
            self.human_delay(1.0, 2.5)
            next_button.click()
            
            # Extract Date of Birth (Birthday) from the CSV data
            dob = self.user_data.get("Birthday", "Unknown")
            print(f"[Device {self.device_id}] Retrieved DOB: {dob}")
            
            # The CSV DOB format is Month/Day/Year (e.g. 4/5/1963)
            # We split it into variables to map to the Facebook dropdowns
            dob_parts = dob.split('/')
            if len(dob_parts) == 3:
                month, day, year = dob_parts
                
                print(f"[Device {self.device_id}] Waiting for DOB dropdowns to appear...")
                # Wait for the birthday wrapper to exist before trying to click
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.ID, "birthday_wrapper"))
                )
                self.human_delay(1.0, 3.0)
                
                # We use Selenium's Select module to easily grab the inner HTML <option> tags by their values
                month_select = Select(self.driver.find_element(By.NAME, "birthday_month"))
                month_select.select_by_value(str(int(month))) # Facebook's month values are 1-12
                self.human_delay(0.5, 1.5)
                
                day_select = Select(self.driver.find_element(By.NAME, "birthday_day"))
                day_select.select_by_value(str(int(day))) # Facebook's day values are 1-31
                self.human_delay(0.5, 1.5)
                
                year_select = Select(self.driver.find_element(By.NAME, "birthday_year"))
                year_select.select_by_value(str(year))
                self.human_delay(0.5, 1.5)
                
                print(f"[Device {self.device_id}] Successfully populated Date of Birth!")
                
                # Click next to proceed past birthday step!
                # (Assuming the Next button exists here too with similar tags from before)
                next_button_dob = WebDriverWait(self.driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, "//button[@type='submit' and @value='Next' and @data-sigil='touchable multi_step_next']"))
                )
                self.human_delay(1.5, 2.5)
                next_button_dob.click()
            
            # Generate the Cambodia phone number dynamically
            phone_number = self.fetch_phone_number()
            
            print(f"[Device {self.device_id}] Waiting for phone input field...")
            phone_input = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.NAME, "reg_email__"))
            )
            self.human_delay(1.0, 2.5)
            
            print(f"[Device {self.device_id}] Typing phone number...")
            self.human_type(phone_input, phone_number)
            print(f"[Device {self.device_id}] Successfully entered phone number!")
            
            # Click next to proceed past phone step
            next_button_phone = WebDriverWait(self.driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, "//button[@type='submit' and @value='Next' and @data-sigil='touchable multi_step_next']"))
            )
            self.human_delay(1.5, 2.5)
            next_button_phone.click()
            
            # --- GENDER SELECTION ---
            print(f"[Device {self.device_id}] Waiting for gender selection...")
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.ID, "Female")) # Wait for the Female radio button to appear
            )
            self.human_delay(1.0, 3.0)
            
            # Pick a gender at random since our CSV does not have a designated column for it
            chosen_gender = random.choice(["Female", "Male"])
            print(f"[Device {self.device_id}] Selecting gender: {chosen_gender}")
            
            # We use Javascript to click the radio button to bypass any mobile UI labels overlapping it
            gender_radio = self.driver.find_element(By.ID, chosen_gender)
            self.driver.execute_script("arguments[0].click();", gender_radio)
            self.human_delay(1.0, 2.0)
            
            # Click next to proceed past gender step
            next_button_gender = WebDriverWait(self.driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, "//button[@type='submit' and @value='Next' and @data-sigil='touchable multi_step_next']"))
            )
            self.human_delay(1.5, 2.5)
            next_button_gender.click()
            
            # --- PASSWORD SELECTION ---
            print(f"[Device {self.device_id}] Waiting for password input field...")
            password_input = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.NAME, "reg_passwd__"))
            )
            self.human_delay(1.0, 2.5)
            
            password = self.fetch_password()
            print(f"[Device {self.device_id}] Typing password...")
            self.human_type(password_input, password)
            
            # Click the Sign Up
            print(f"[Device {self.device_id}] Form complete! Clicking Sign Up...")
            signup_button = WebDriverWait(self.driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, "//button[@type='submit' and @value='Sign Up' and @data-sigil='touchable multi_step_submit']"))
            )
            self.human_delay(1.5, 2.5)
            signup_button.click()
            
            # --- AUTHENTICATION UID POLLING ---
            print(f"[Device {self.device_id}] Waiting for account creation to process and hit 'Save login info'...")
            
            uid = None
            for _ in range(60): # 30 seconds max wait (0.5s ticks)
                self.human_delay(0.5, 0.5)
                
                # Instantly stop polling as soon as cookie hits, regardless of what the screen shows
                cookie_str = self.driver.execute_script("return document.cookie;")
                match = re.search(r'c_user=(\d+)', cookie_str)
                if match:
                    uid = match.group(1)
                    # We look for the "Save your login info" prompt to click OK and solidify the account
                    if "Save your login info" in self.driver.page_source:
                        print(f"[Device {self.device_id}] Captured 'Save login info' interstitial screen! Clicking OK...")
                        try:
                            # Usually the save button says "OK". If we just search for the standard button format:
                            ok_button = self.driver.find_element(By.XPATH, "//button[contains(text(), 'OK') or contains(text(), 'Ok')] | //div[@role='button' and contains(text(), 'OK')]")
                            self.driver.execute_script("arguments[0].click();", ok_button)
                        except Exception:
                            pass
                    break
                    
            if uid:
                acc_name = f"{self.user_data['GivenName']} {self.user_data['Surname']}"
                acc_record = f"{uid}|{password}|{acc_name}\n"
                
                print(f"[Device {self.device_id}] Successfully created account! Writing UID: {uid} to storage.")
                
                with open("accounts.txt", "a", encoding="utf-8") as f:
                    f.write(acc_record)
            else:
                print(f"[Device {self.device_id}] Error: Registration timed out or failed (Could not find c_user cookie after 30 seconds).")
        except Exception as e:
            print(f"[Device {self.device_id}] Error typing: {e}")
            
        print(f"[Device {self.device_id}] Automation complete on this instance.")