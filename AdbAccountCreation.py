import time
import random
import string
import re
import subprocess
import uiautomator2 as u2

# ─────────────────────────────────────────────────────────────────────────────
#  ADB ACCOUNT CREATION
#
#  Supports two modes — auto-selected at runtime:
#
#  MODE A: Native Facebook App
#    • Uses the Facebook app's registration activity directly.
#    • Fastest, most realistic, hardest to detect.
#    • Requires Facebook / Facebook Lite to be installed.
#
#  MODE B: Chrome Browser (m.facebook.com/reg/)
#    • Mirrors the original Selenium flow but on the REAL phone's Chrome.
#    • Works even without the Facebook app installed.
#    • Good fallback and works immediately with your existing account logic.
#
#  The class auto-detects which mode to use based on installed packages.
# ─────────────────────────────────────────────────────────────────────────────

FACEBOOK_PKG      = "com.facebook.katana"
FACEBOOK_LITE_PKG = "com.facebook.lite"
CHROME_PKG        = "com.android.chrome"
HUAWEI_BROWSER    = "com.huawei.browser"
REG_ACTIVITY      = "com.facebook.reg.CreateAccountWithPhoneNumberActivity"
REG_URL           = "https://m.facebook.com/reg/"

KH_PREFIXES = ['10', '11', '12', '17', '69', '70', '86', '93', '96', '98']


class AdbAccountCreation:
    def __init__(self, d: u2.Device, serial: str, device_id: int, user_data: dict):
        self.d = d
        self.serial = serial
        self.device_id = device_id
        self.user_data = user_data
        self._password = None       # filled in during _step_password

        # Detect what's available
        installed = set(self.d.app_list())
        if FACEBOOK_PKG in installed:
            self.mode = "native_full"
            self.fb_pkg = FACEBOOK_PKG
        elif FACEBOOK_LITE_PKG in installed:
            self.mode = "native_lite"
            self.fb_pkg = FACEBOOK_LITE_PKG
        else:
            self.mode = "browser"
            # Prefer Chrome, fall back to Huawei browser
            self.browser_pkg = CHROME_PKG if CHROME_PKG in installed else HUAWEI_BROWSER

        self.log(f"Mode detected: {self.mode}")

    # ── Helpers ───────────────────────────────────────────────────────────────

    def log(self, msg: str):
        print(f"[ADB Device {self.device_id}] {msg}")

    def human_delay(self, min_sec: float = 0.8, max_sec: float = 2.5):
        time.sleep(random.uniform(min_sec, max_sec))

    def human_type(self, element, text: str):
        """Clear field then send chars one-by-one at human typing speed."""
        try:
            element.clear_text()
        except Exception:
            pass
        time.sleep(0.3)
        for char in text:
            element.send_keys(char)
            time.sleep(random.uniform(0.08, 0.20))
        self.human_delay(0.4, 1.0)

    def wait_and_get(self, timeout: int = 15, **kwargs) -> u2.UiObject:
        sel = self.d(**kwargs)
        if not sel.wait(timeout=timeout):
            raise TimeoutError(f"Element not found within {timeout}s: {kwargs}")
        return sel

    def safe_click(self, timeout: int = 10, **kwargs):
        el = self.wait_and_get(timeout=timeout, **kwargs)
        self.human_delay(0.3, 0.8)
        el.click()

    def fetch_phone_number(self) -> str:
        prefix = random.choice(KH_PREFIXES)
        suffix = ''.join([str(random.randint(0, 9)) for _ in range(6)])
        phone = f"+855{prefix}{suffix}"
        self.log(f"Generated Cambodia phone: {phone}")
        return phone

    def fetch_password(self) -> str:
        chars = string.ascii_letters + string.digits + "!@#$%"
        return ''.join(random.choice(chars) for _ in range(12))

    def open_url(self, url: str):
        """Launch a URL via ADB intent (works for any installed browser)."""
        subprocess.run([
            "adb", "-s", self.serial, "shell", "am", "start",
            "-a", "android.intent.action.VIEW",
            "-d", url
        ], capture_output=True)

    # ── Entry Point ───────────────────────────────────────────────────────────

    def create_account(self):
        self.log(f"Starting account creation (mode={self.mode})...")

        if self.mode in ("native_full", "native_lite"):
            self._run_native_flow()
        else:
            self._run_browser_flow()

    # ══════════════════════════════════════════════════════════════════════════
    #  MODE A: Native Facebook App
    # ══════════════════════════════════════════════════════════════════════════

    def _run_native_flow(self):
        self.log("Launching Facebook registration activity...")
        self.d.app_start(self.fb_pkg, activity=REG_ACTIVITY, wait=True)
        self.human_delay(2.5, 4.0)

        try:
            self._native_step_name()
            self._native_step_dob()
            self._native_step_phone()
            self._native_step_gender()
            self._native_step_password()
            self._native_step_signup()
        except Exception as e:
            self.log(f"Native flow error: {e}")

        self.log("Native flow complete.")

    def _native_step_name(self):
        self.log("Entering First Name...")
        first_el = self.wait_and_get(className="android.widget.EditText",
                                     description="First name")
        self.human_type(first_el, self.user_data["GivenName"])

        self.log("Entering Surname...")
        last_el = self.wait_and_get(className="android.widget.EditText",
                                    description="Last name")
        self.human_type(last_el, self.user_data["Surname"])

        self.safe_click(text="Next")

    def _native_step_dob(self):
        dob = self.user_data.get("Birthday", "")
        self.log(f"Setting DOB: {dob}")
        parts = dob.split('/')
        if len(parts) != 3:
            self.log("DOB format unexpected, skipping.")
            self.safe_click(text="Next")
            return

        month_num, day_num, year_str = int(parts[0]), int(parts[1]), int(parts[2])
        self.human_delay(1.0, 2.0)

        self.d(className="android.widget.NumberPicker").wait(timeout=10)
        pickers = self.d(className="android.widget.NumberPicker")
        count = pickers.count

        if count >= 3:
            self._scroll_picker_to(pickers[0], month_num, min_val=1,    max_val=12)
            self._scroll_picker_to(pickers[1], day_num,   min_val=1,    max_val=31)
            self._scroll_picker_to(pickers[2], year_str,  min_val=1905, max_val=2006)
        else:
            self.log("Date picker not found in expected format, using text input.")
            try:
                edit = self.d(className="android.widget.EditText", instance=0)
                edit.set_text(f"{month_num:02d}/{day_num:02d}/{year_str}")
            except Exception as e:
                self.log(f"DOB text input fallback failed: {e}")

        self.safe_click(text="Next")

    def _scroll_picker_to(self, picker, target_val: int,
                          min_val: int, max_val: int):
        try:
            edit = picker.child(className="android.widget.EditText")
            try:
                current = int(edit.get_text().strip())
            except Exception:
                current = min_val
            delta = target_val - current
            direction = "down" if delta > 0 else "up"
            for _ in range(abs(delta)):
                picker.scroll(direction, steps=1)
                time.sleep(0.08)
        except Exception as e:
            self.log(f"Picker scroll failed: {e}")

    def _native_step_phone(self):
        phone = self.fetch_phone_number()
        self.log("Entering phone number...")
        phone_el = self.d(className="android.widget.EditText", instance=0)
        phone_el.wait(timeout=10)
        self.human_type(phone_el, phone)
        self.safe_click(text="Next")

    def _native_step_gender(self):
        self.log("Selecting gender...")
        self.d(className="android.widget.RadioButton").wait(timeout=10)
        self.human_delay(0.8, 1.5)
        radios = self.d(className="android.widget.RadioButton")
        if radios.count >= 2:
            radios[random.randint(0, 1)].click()
        elif radios.count == 1:
            radios[0].click()
        self.safe_click(text="Next")

    def _native_step_password(self):
        self._password = self.fetch_password()
        self.log("Entering password...")
        pw_el = self.d(className="android.widget.EditText", instance=0)
        pw_el.wait(timeout=10)
        self.human_type(pw_el, self._password)

    def _native_step_signup(self):
        self.log("Clicking Sign Up...")
        for label in ("Sign Up", "Create Account", "Register"):
            if self.d(text=label).exists:
                self.d(text=label).click()
                break

        uid = self._poll_uid_native(max_wait=60)
        self._save_account(uid)

    def _poll_uid_native(self, max_wait: int = 60) -> str | None:
        deadline = time.time() + max_wait
        while time.time() < deadline:
            time.sleep(1.5)
            if (self.d(description="News Feed Tab").exists or
                    self.d(textContains="News Feed").exists):
                return self._read_uid_from_prefs() or "UNKNOWN_UID"
        return None

    # ══════════════════════════════════════════════════════════════════════════
    #  MODE B: Chrome Browser (m.facebook.com/reg/)
    #  Mirrors the original Selenium flow but on the real phone's Chrome.
    # ══════════════════════════════════════════════════════════════════════════

    def _run_browser_flow(self):
        self.log(f"Opening {REG_URL} in Chrome...")
        self.open_url(REG_URL)
        self.human_delay(3.0, 5.0)  # wait for page to fully render

        # Dismiss any Chrome first-run dialogs
        self._dismiss_chrome_dialogs()

        try:
            self._browser_step_name()
            self._browser_step_dob()
            self._browser_step_phone()
            self._browser_step_gender()
            self._browser_step_password()
            self._browser_step_signup()
        except Exception as e:
            self.log(f"Browser flow error: {e}")

        self.log("Browser flow complete.")

    def _dismiss_chrome_dialogs(self):
        """Dismiss Chrome's 'Accept & continue', 'No thanks', sync dialogs etc."""
        for label in ("Accept & continue", "No thanks", "GOT IT", "Skip",
                      "Not now", "No Thanks"):
            if self.d(text=label).exists:
                self.d(text=label).click()
                time.sleep(0.5)

    def _browser_find_input(self, hints: list[str], instance: int = 0) -> u2.UiObject:
        """
        Find an EditText field in Chrome's WebView.
        Chrome renders web content inside a WebView — inputs appear as
        android.widget.EditText or via content-description.
        We try description hints first, then fall back to the Nth EditText.
        """
        for hint in hints:
            for attr in ("description", "text", "hint"):
                el = self.d(className="android.widget.EditText", **{attr: hint})
                if el.exists:
                    return el
            # Case-insensitive contains search
            el = self.d(descriptionContains=hint)
            if el.exists:
                return el

        # Final fallback: Nth EditText on screen
        return self.d(className="android.widget.EditText", instance=instance)

    def _browser_click_button(self, labels: list[str], timeout: int = 8) -> bool:
        """Try clicking a button by various text labels. Returns True if found."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            for label in labels:
                for cls in ("android.widget.Button", "android.view.View",
                            "android.widget.TextView"):
                    el = self.d(className=cls, text=label)
                    if el.exists:
                        self.human_delay(0.5, 1.0)
                        el.click()
                        return True
                # Try description-based too
                el = self.d(description=label)
                if el.exists:
                    self.human_delay(0.5, 1.0)
                    el.click()
                    return True
            time.sleep(0.5)
        self.log(f"Could not find button with labels: {labels}")
        return False

    def _browser_step_name(self):
        self.log("[Browser] Typing first name...")
        first_el = self._browser_find_input(["First name", "firstname", "Given name"], 0)
        first_el.wait(timeout=15)
        self.human_type(first_el, self.user_data["GivenName"])

        self.log("[Browser] Typing surname...")
        last_el = self._browser_find_input(["Last name", "lastname", "Surname"], 1)
        self.human_type(last_el, self.user_data["Surname"])

        self._browser_click_button(["Next"])

    def _browser_step_dob(self):
        """
        On mobile Chrome, Facebook often uses native <select> dropdowns for DOB.
        uiautomator2 can interact with these as they trigger native spinner pickers.
        """
        dob = self.user_data.get("Birthday", "")
        self.log(f"[Browser] Setting DOB: {dob}")
        parts = dob.split('/')
        if len(parts) != 3:
            self.log("[Browser] DOB format unexpected, skipping.")
            self._browser_click_button(["Next"])
            return

        month_num, day_num, year_str = int(parts[0]), int(parts[1]), int(parts[2])
        self.human_delay(1.5, 2.5)

        # Look for native spinners (triggered by <select> in Chrome WebView)
        spinners = self.d(className="android.widget.NumberPicker")
        if spinners.wait(timeout=5) and spinners.count >= 3:
            self._scroll_picker_to(spinners[0], month_num, 1, 12)
            self._scroll_picker_to(spinners[1], day_num,   1, 31)
            self._scroll_picker_to(spinners[2], year_str,  1905, 2025)
        else:
            # Some Chrome versions render as a date-type input — try direct text
            self.log("[Browser] Native spinner not found, trying direct EditText...")
            date_el = self.d(className="android.widget.EditText", instance=0)
            if date_el.exists:
                date_el.set_text(f"{month_num:02d}/{day_num:02d}/{year_str}")

        self._browser_click_button(["Next", "OK"])

    def _browser_step_phone(self):
        phone = self.fetch_phone_number()
        self.log(f"[Browser] Entering phone: {phone}")
        self.human_delay(1.0, 2.0)

        phone_el = self._browser_find_input(
            ["Phone number", "Mobile number", "reg_email__", "phone"], 0
        )
        phone_el.wait(timeout=10)
        self.human_type(phone_el, phone)
        self._browser_click_button(["Next"])

    def _browser_step_gender(self):
        self.log("[Browser] Selecting gender...")
        self.human_delay(1.0, 2.0)

        chosen = random.choice(["Female", "Male"])
        # Try radio buttons
        radio = self.d(className="android.widget.RadioButton", text=chosen)
        if radio.exists:
            radio.click()
        else:
            # Try view/checkbox approach
            el = self.d(textContains=chosen)
            if el.exists:
                el.click()

        self._browser_click_button(["Next"])

    def _browser_step_password(self):
        self._password = self.fetch_password()
        self.log("[Browser] Entering password...")
        self.human_delay(1.0, 2.0)

        pw_el = self._browser_find_input(
            ["Password", "reg_passwd__", "Create password"], 0
        )
        pw_el.wait(timeout=10)
        self.human_type(pw_el, self._password)

    def _browser_step_signup(self):
        self.log("[Browser] Clicking Sign Up...")
        self._browser_click_button(["Sign Up", "Create Account", "Register"])

        # Poll for successful registration by watching the URL / page content
        uid = self._poll_uid_browser(max_wait=60)
        self._save_account(uid)

    def _poll_uid_browser(self, max_wait: int = 60) -> str | None:
        """
        Wait for Chrome to land on a post-registration page.
        We check the address bar URL and page hierarchy for success signals.
        """
        deadline = time.time() + max_wait
        while time.time() < deadline:
            time.sleep(2.0)
            # Read current URL from Chrome address bar
            url = self._get_chrome_url()
            self.log(f"[Browser] Current URL: {url}")

            # Success: redirected away from /reg/ to the home feed
            if url and "/reg/" not in url and "facebook.com" in url and "login" not in url:
                # Try to extract c_user from the URL or cookies
                uid = re.search(r'c_user=(\d+)', url)
                if uid:
                    return uid.group(1)
                return "UNKNOWN_UID"  # logged in but can't parse UID

            # Check for checkpoint/confirmation screens too
            page = self._get_page_text()
            if any(x in page for x in ("Confirm your phone", "Enter the code",
                                        "Welcome to Facebook")):
                self.log("[Browser] Post-registration screen detected.")
                return "CHECKPOINT_UID"

        return None

    def _get_chrome_url(self) -> str:
        try:
            for rid in ("url_bar", "omnibox_text", "search_box"):
                el = self.d(resourceIdMatches=f".*{rid}.*")
                if el.exists:
                    return el.get_text() or ""
        except Exception:
            pass
        return ""

    def _get_page_text(self) -> str:
        try:
            return self.d.dump_hierarchy() or ""
        except Exception:
            return ""

    # ── Shared Helpers ────────────────────────────────────────────────────────

    def _save_account(self, uid: str | None):
        if uid:
            acc_name = f"{self.user_data['GivenName']} {self.user_data['Surname']}"
            password = self._password or "UNKNOWN"
            record = f"{uid}|{password}|{acc_name}\n"
            self.log(f"✅ Account created! UID={uid}")
            with open("accounts.txt", "a", encoding="utf-8") as f:
                f.write(record)
        else:
            self.log("❌ Registration timed out or failed — no UID captured.")

    def _read_uid_from_prefs(self) -> str | None:
        """Try to read UID from Facebook's shared prefs (requires root or debuggable build)."""
        try:
            result = subprocess.run(
                ["adb", "-s", self.serial, "shell", "cat",
                 "/data/data/com.facebook.katana/shared_prefs/"
                 "com.facebook.katana_preferences.xml"],
                capture_output=True, text=True, timeout=5
            )
            match = re.search(r'user_pref_uid["\s>]+(\d{10,})', result.stdout)
            if match:
                return match.group(1)
        except Exception:
            pass
        # Logcat fallback
        try:
            log_result = subprocess.run(
                ["adb", "-s", self.serial, "logcat", "-d", "-t", "500",
                 "-s", "fb4a"],
                capture_output=True, text=True, timeout=8
            )
            match = re.search(r'"user_id"\s*:\s*"(\d{10,})"', log_result.stdout)
            if match:
                return match.group(1)
        except Exception:
            pass
        return None
