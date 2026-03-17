import time
import threading
from selenium.webdriver.common.by import By

file_lock = threading.Lock()

class AccountValidator:
    def __init__(self, driver, device_id, account_data):
        self.driver = driver
        self.device_id = device_id
        self.account_data = account_data
        
    def validate_account(self):
        uid = self.account_data.get('uid')
        name = self.account_data.get('name')
        full_line = self.account_data.get('full_line')
        
        print(f"[Device {self.device_id}] Validating UID: {uid} ({name})...")
        
        try:
            target_url = f"https://m.facebook.com/profile.php?id={uid}"
            self.driver.get(target_url)
            
            # Wait a moment for page to load and resolve any redirects
            time.sleep(3.5)
            
            page_source = self.driver.page_source
            page_title = self.driver.title
            current_url = self.driver.current_url
            
            # Same logic as before
            is_dead_signal = "login" in current_url.lower() or "Log into Facebook" in page_title or "You must log in first" in page_source
            
            first_name = name.split()[0] if name else ""
            is_live_signal = first_name in page_source if first_name else True
            
            if is_dead_signal or not is_live_signal:
                print(f"[Device {self.device_id}] -> [DEAD] Redirected to login page or profile unavailable.")
                with open("Dead.txt", "a", encoding="utf-8") as f:
                    f.write(full_line + "\n")
            else:
                print(f"[Device {self.device_id}] -> [LIVE] Profile page successfully loaded for {first_name}!")
                with open("Live.txt", "a", encoding="utf-8") as f:
                    f.write(full_line + "\n")
                    
            self._remove_from_accounts_file(full_line)
                    
        except Exception as e:
            print(f"[Device {self.device_id}] Error during validation: {e}")
            with open("Dead.txt", "a", encoding="utf-8") as f: # Default to dead if an error completely stops it
                f.write(full_line + "\n")
            self._remove_from_accounts_file(full_line)

    def _remove_from_accounts_file(self, full_line):
        """Safely removes the processed account from accounts.txt across multiple threads."""
        with file_lock:
            try:
                with open("accounts.txt", "r", encoding="utf-8") as f:
                    lines = f.readlines()
                with open("accounts.txt", "w", encoding="utf-8") as f:
                    for line in lines:
                        if line.strip() != full_line.strip():
                            f.write(line)
            except Exception as e:
                print(f"[Device {self.device_id}] Error modifying accounts.txt: {e}")
