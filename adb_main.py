"""
adb_main.py  –  Entry point for the ADB (Real Device) pipeline.

Usage:
    python adb_main.py

    You will be prompted to choose mode and how many devices to use.
    Each "device" maps to a real Android phone identified by its ADB serial.

Prerequisites:
    1. `adb devices` shows your phone(s) as "device" (not "unauthorized").
    2. `python -m uiautomator2 init` has been run once per device.
    3. Facebook app is installed on each device.

Device serial examples:
    USB  →  "R3CN70BBXGE"  (shown by `adb devices`)
    WiFi →  "192.168.1.5:5555"  (use `adb tcpip 5555` then `adb connect <IP>:5555`)
"""

import time
import threading
import math
import os
import subprocess
from adb_device import run_adb_device
from data_handler import UserDataHandler


def get_connected_serials() -> list[str]:
    """Auto-detect all connected ADB devices."""
    result = subprocess.run(["adb", "devices"], capture_output=True, text=True)
    lines = result.stdout.strip().split("\n")[1:]   # skip header
    serials = []
    for line in lines:
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            serials.append(parts[0])
    return serials


def worker(serial: str, device_id: int, user_data_list: list, mode: str = "create"):
    """Thread worker — processes a batch of accounts sequentially on one device."""
    total = len(user_data_list)
    for loop_num, user_data in enumerate(user_data_list, start=1):
        target = user_data.get("GivenName") if mode == "create" else user_data.get("name")
        print(f"\n[Thread {device_id} | Loop {loop_num}/{total}] "
              f"Starting '{mode}' for: {target} on {serial}")
        run_adb_device(serial, device_id, user_data, mode=mode)
        time.sleep(3)   # brief cooldown between accounts on same device

    print(f"\n[Thread {device_id}] All {total} '{mode}' loops done on {serial}!")


def main():
    print("========================================")
    print("===  FACEBOOK FARMING TOOL  (ADB)    ===")
    print("========================================")

    # ── Detect connected devices ──────────────────────────────────────────────
    serials = get_connected_serials()
    if not serials:
        print("\n[ERROR] No ADB devices found. Connect your phone(s) and run:")
        print("  adb devices")
        print("Make sure 'USB Debugging' is enabled in Developer Options.")
        return

    print(f"\nDetected {len(serials)} ADB device(s):")
    for i, s in enumerate(serials):
        print(f"  [{i}] {s}")

    # ── Mode selection ────────────────────────────────────────────────────────
    print("\n1. Create New Accounts")
    print("2. Validate Existing Accounts")
    print("3. Manual Browse (manage mode)")
    choice = input("\nSelect an option (1, 2, or 3): ").strip()
    if choice not in ("1", "2", "3"):
        print("Invalid choice. Exiting.")
        return

    # ── Number of devices to use ──────────────────────────────────────────────
    try:
        num_devices = int(input(
            f"How many devices to use? (1–{len(serials)} available): "
        ).strip())
        if num_devices < 1 or num_devices > len(serials):
            raise ValueError
    except ValueError:
        print("Invalid number. Exiting.")
        return

    active_serials = serials[:num_devices]
    loops_per_device = 1

    # ── Data loading ──────────────────────────────────────────────────────────
    users_to_process = []
    mode = "create"

    if choice == "1":
        mode = "create"
        try:
            loops_per_device = int(input("Accounts per device (sequential): ").strip())
        except ValueError:
            print("Invalid number.")
            return

        total_needed = num_devices * loops_per_device
        csv_path = '/Users/dvdphobia/Downloads/FakeNameGenerator/FakeNameGenerator.com_77e36c85.csv'
        if not os.path.exists(csv_path):
            csv_path = input("CSV path not found. Enter path to FakeNameGenerator CSV: ").strip()

        data_handler = UserDataHandler(csv_path)
        users_to_process, start_index = data_handler.get_users(total_needed)

        if not users_to_process:
            print(f"Not enough CSV rows for {total_needed} accounts.")
            return
        print(f"\nStarting creation: {num_devices} device(s) × {loops_per_device} accounts "
              f"= {total_needed} total (CSV row {start_index}+)")

    elif choice == "2":
        mode = "validate"
        if not os.path.exists("accounts.txt"):
            print("accounts.txt not found!")
            return
        with open("accounts.txt", "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip()]
        for line in lines:
            parts = line.split('|')
            if len(parts) >= 3:
                users_to_process.append({
                    "uid": parts[0], "password": parts[1],
                    "name": parts[2], "full_line": line
                })
        if not users_to_process:
            print("No accounts found in accounts.txt.")
            return
        print(f"Loaded {len(users_to_process)} accounts across {num_devices} device(s).")

    elif choice == "3":
        mode = "manage"
        users_to_process = [{"GivenName": "Manual", "name": "Manager"}] * num_devices
        print(f"Launching manual browse on {num_devices} device(s)...")

    # ── Spawn threads ─────────────────────────────────────────────────────────
    threads = []
    chunk_size = math.ceil(len(users_to_process) / num_devices) if choice in ("2",) and num_devices > 0 else 0

    for i, serial in enumerate(active_serials):
        if choice == "1":
            subset = users_to_process[i * loops_per_device : (i + 1) * loops_per_device]
        elif choice == "2":
            subset = users_to_process[i * chunk_size : (i + 1) * chunk_size]
        else:
            subset = [{"GivenName": "Manual", "name": "Manager"}]

        if not subset:
            continue

        t = threading.Thread(target=worker, args=(serial, i, subset, mode))
        t.daemon = True
        t.start()
        threads.append(t)
        time.sleep(1.5)   # stagger launches

    print("\nAll device threads spawned! Waiting for completion...\n")
    try:
        for t in threads:
            t.join()
        print("\n✅ All operations complete!")
    except KeyboardInterrupt:
        print("\nShutdown requested. Threads will finish their current account.")


if __name__ == "__main__":
    main()
