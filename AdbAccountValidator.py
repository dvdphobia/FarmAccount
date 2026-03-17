import time
import threading
import subprocess
import uiautomator2 as u2

# ─────────────────────────────────────────────────────────────────────────────
#  ADB ACCOUNT VALIDATOR
#  Opens m.facebook.com in the device's Chrome browser and checks if a
#  profile page is accessible, mirroring AccountValidator.py (Selenium).
# ─────────────────────────────────────────────────────────────────────────────

file_lock = threading.Lock()
CHROME_PKG = "com.android.chrome"


class AdbAccountValidator:
    def __init__(self, d: u2.Device, serial: str, device_id: int, account_data: dict):
        self.d = d
        self.serial = serial
        self.device_id = device_id
        self.account_data = account_data

    def log(self, msg: str):
        print(f"[ADB Device {self.device_id}] {msg}")

    def _open_url_in_chrome(self, url: str):
        """Launch a URL directly in Chrome via ADB intent."""
        subprocess.run([
            "adb", "-s", self.serial, "shell",
            "am", "start",
            "-a", "android.intent.action.VIEW",
            "-d", url,
            "-n", f"{CHROME_PKG}/com.google.android.apps.chrome.Main"
        ], capture_output=True)

    def _get_page_source(self) -> str:
        """
        Pull rendered page text from Chrome's current tab via accessibility tree.
        This is not a full DOM but covers visible text which is enough
        for the dead/live detection logic.
        """
        try:
            # Dump the accessibility tree and extract all visible text nodes
            nodes = self.d.dump_hierarchy()
            return nodes if nodes else ""
        except Exception:
            return ""

    def validate_account(self):
        uid = self.account_data.get('uid')
        name = self.account_data.get('name')
        full_line = self.account_data.get('full_line')

        self.log(f"Validating UID: {uid} ({name})...")

        target_url = f"https://m.facebook.com/profile.php?id={uid}"

        try:
            # Open the profile URL in Chrome
            self._open_url_in_chrome(target_url)
            time.sleep(4.0)   # Wait for page to load

            page_source = self._get_page_source()
            current_url = self._get_current_url_from_chrome()

            # Dead signals: redirected to login
            is_dead_signal = (
                "login" in current_url.lower()
                or "Log into Facebook" in page_source
                or "You must log in first" in page_source
                or "login" in page_source.lower()[:500]      # top of page
            )

            # Live signal: person's first name visible on their profile page
            first_name = name.split()[0] if name else ""
            is_live_signal = (first_name in page_source) if first_name else True

            if is_dead_signal or not is_live_signal:
                self.log(f"→ [DEAD] Profile unavailable or redirected to login.")
                with open("Dead.txt", "a", encoding="utf-8") as f:
                    f.write(full_line + "\n")
            else:
                self.log(f"→ [LIVE] Profile loaded successfully for {first_name}!")
                with open("Live.txt", "a", encoding="utf-8") as f:
                    f.write(full_line + "\n")

            self._remove_from_accounts_file(full_line)

        except Exception as e:
            self.log(f"Error during validation: {e}")
            with open("Dead.txt", "a", encoding="utf-8") as f:
                f.write(full_line + "\n")
            self._remove_from_accounts_file(full_line)

        finally:
            # Close Chrome tab / go back to home
            self.d.press("home")

    def _get_current_url_from_chrome(self) -> str:
        """
        Read the current URL from Chrome's address bar via the accessibility tree.
        The address bar in Chrome usually has resourceId ending in 'url_bar'.
        """
        try:
            url_bar = self.d(resourceIdMatches=".*url_bar.*")
            if url_bar.exists:
                return url_bar.get_text() or ""
            # Fallback: look for the omnibox
            omni = self.d(resourceIdMatches=".*omnibox.*")
            if omni.exists:
                return omni.get_text() or ""
        except Exception:
            pass
        return ""

    def _remove_from_accounts_file(self, full_line: str):
        """Thread-safe removal of a processed account from accounts.txt."""
        with file_lock:
            try:
                with open("accounts.txt", "r", encoding="utf-8") as f:
                    lines = f.readlines()
                with open("accounts.txt", "w", encoding="utf-8") as f:
                    for line in lines:
                        if line.strip() != full_line.strip():
                            f.write(line)
            except Exception as e:
                self.log(f"Error modifying accounts.txt: {e}")
