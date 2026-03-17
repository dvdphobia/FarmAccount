import time
import subprocess
import uiautomator2 as u2
from AdbAccountCreation import AdbAccountCreation
from AdbAccountValidator import AdbAccountValidator

# ─────────────────────────────────────────────────────────────────────────────
#  ADB DEVICE RUNNER
#  Drop-in replacement for device.py but targets a REAL Android device via ADB.
#
#  Each call to run_adb_device() receives:
#    serial   – ADB device serial (e.g. "emulator-5554", "192.168.1.5:5555",
#               or the USB serial shown by `adb devices`)
#    device_id – sequential index used only for log labelling
#    user_data – same dict that the Selenium pipeline uses
#    mode      – "create" | "validate" | "manage"
# ─────────────────────────────────────────────────────────────────────────────

FACEBOOK_PKG  = "com.facebook.katana"      # Full Facebook
MESSENGER_PKG = "com.facebook.orca"        # Messenger (not used here but handy)
FACEBOOK_LITE = "com.facebook.lite"        # Facebook Lite (lighter, faster)

# Change this to FACEBOOK_LITE if you prefer the Lite version
TARGET_PACKAGE = FACEBOOK_PKG


def adb(serial: str, *args) -> str:
    """Helper: run an adb command on the given device and return stdout."""
    cmd = ["adb", "-s", serial] + list(args)
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.stdout.strip()


def set_proxy(serial: str, host: str, port: int):
    """Push an HTTP proxy into the device's global Wi-Fi settings via adb shell."""
    adb(serial, "shell", "settings", "put", "global", "http_proxy", f"{host}:{port}")
    print(f"[ADB] [{serial}] Proxy set → {host}:{port}")


def clear_proxy(serial: str):
    """Remove the global proxy from the device."""
    adb(serial, "shell", "settings", "put", "global", "http_proxy", ":0")
    print(f"[ADB] [{serial}] Proxy cleared.")


def clear_facebook_data(serial: str):
    """Wipe Facebook app data so each loop starts from a clean login state."""
    adb(serial, "shell", "pm", "clear", TARGET_PACKAGE)
    print(f"[ADB] [{serial}] Facebook app data wiped.")


def force_stop_facebook(serial: str):
    """Force-stop Facebook so it fully resets before next launch."""
    adb(serial, "shell", "am", "force-stop", TARGET_PACKAGE)


def connect_device(serial: str) -> u2.Device:
    """
    Connect to the Android device via uiautomator2.
    - If serial contains ':' it is a TCP/IP address (Wi-Fi ADB).
    - Otherwise it is a USB serial.
    uiautomator2 must already be installed on the device
    (run once: `python -m uiautomator2 init --serial <serial>`).
    """
    print(f"[ADB] Connecting to device: {serial}")
    d = u2.connect(serial)
    info = d.info
    print(f"[ADB] [{serial}] Connected → {info.get('productName', 'Unknown')} "
          f"(Android {info.get('sdkInt', '?')})")
    return d


def run_adb_device(serial: str, device_id: int, user_data: dict,
                   mode: str = "create"):
    """
    Main entry-point, mirroring run_device() in device.py.
    Called once per account per thread.
    """
    print(f"\n[Device {device_id}] ── ADB Mode: '{mode}' on serial={serial} ──")

    # 1. Wipe Facebook data for a fresh session
    if mode in ("create", "validate"):
        clear_facebook_data(serial)
        time.sleep(1.5)

    # 2. Connect to device
    try:
        d = connect_device(serial)
    except Exception as e:
        print(f"[Device {device_id}] FATAL: Cannot connect to {serial}: {e}")
        return

    # 3. Dispatch to the correct handler
    try:
        if mode == "create":
            handler = AdbAccountCreation(d, serial, device_id, user_data)
            handler.create_account()

        elif mode == "validate":
            handler = AdbAccountValidator(d, serial, device_id, user_data)
            handler.validate_account()

        elif mode == "manage":
            print(f"[Device {device_id}] Manual mode — launching Facebook. "
                  f"Press Ctrl+C to quit.")
            d.app_start(TARGET_PACKAGE)
            try:
                while True:
                    time.sleep(2)
            except KeyboardInterrupt:
                pass

    except Exception as e:
        print(f"[Device {device_id}] Error in run_adb_device: {e}")

    finally:
        force_stop_facebook(serial)
        print(f"[Device {device_id}] Session complete on {serial}.")
