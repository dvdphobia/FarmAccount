import sys
import threading
import math
import time
import os
import subprocess

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTextEdit, QTabWidget, QComboBox
)
from PyQt6.QtCore import pyqtSignal, QObject, Qt
from PyQt6.QtGui import QFont

# Importing existing robust automation engine natively!
from main import worker
from data_handler import UserDataHandler

# ADB pipeline imports
try:
    from adb_device import run_adb_device
    ADB_AVAILABLE = True
except ImportError:
    ADB_AVAILABLE = False

def get_adb_serials() -> list:
    """Return list of connected ADB device serials."""
    try:
        result = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=5)
        lines = result.stdout.strip().split("\n")[1:]
        return [l.split()[0] for l in lines if len(l.split()) >= 2 and l.split()[1] == "device"]
    except Exception:
        return []

class LogEmitter(QObject):
    """Signal emitter for safely sending text from background thread to GUI"""
    log_signal = pyqtSignal(str)
    stats_signal = pyqtSignal(str)
    
class TextRedirector:
    """Safely redirects print() statements into the GUI's text box via a thread-safe signal"""
    def __init__(self, emitter):
        self.emitter = emitter

    def write(self, string):
        if string.strip() or string == "\n":
            self.emitter.log_signal.emit(string)
            
            # Simple parsing for validation stats
            if "[LIVE]" in string:
                self.emitter.stats_signal.emit("LIVE")
            elif "[DEAD]" in string:
                self.emitter.stats_signal.emit("DEAD")
            elif "Loaded" in string and "accounts! Splitting them" in string:
                # E.g. "Loaded 15 accounts! Splitting them across 3 validation threads..."
                try:
                    parts = string.split(" ")
                    self.emitter.stats_signal.emit(f"TOTAL:{parts[1]}")
                except Exception:
                    pass

    def flush(self):
        pass

class App(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("Facebook Farm Automator - Pro Edition")
        self.resize(850, 700)
        
        # Tracking validation stats
        self.total_validation = 0
        self.live_count = 0
        self.dead_count = 0
        
        # Setup central widget and main layout
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)
        
        # 1. Dashboard Title
        self.title_label = QLabel("Facebook Central Dashboard")
        title_font = QFont()
        title_font.setPointSize(24)
        title_font.setBold(True)
        self.title_label.setFont(title_font)
        self.main_layout.addWidget(self.title_label, alignment=Qt.AlignmentFlag.AlignHCenter)
        
        # 2. Main Tab Widget
        self.tabs = QTabWidget()
        self.main_layout.addWidget(self.tabs)
        
        # Tab 1: Create
        self.tab1 = QWidget()
        self.tab1_layout = QVBoxLayout(self.tab1)
        self.tab1_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.setup_create_tab()
        self.tabs.addTab(self.tab1, "1. Create Batch Accounts")
        
        # Tab 2: Validate
        self.tab2 = QWidget()
        self.tab2_layout = QVBoxLayout(self.tab2)
        self.tab2_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.setup_validate_tab()
        self.tabs.addTab(self.tab2, "2. Validate Existing Accounts")
        
        # Tab 3: Manage
        self.tab3 = QWidget()
        self.tab3_layout = QVBoxLayout(self.tab3)
        self.tab3_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.setup_manage_tab()
        self.tabs.addTab(self.tab3, "3. Manage Stealth Profile")
        
        # Tab 4: ADB Real Device
        self.tab4 = QWidget()
        self.tab4_layout = QVBoxLayout(self.tab4)
        self.tab4_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.setup_adb_tab()
        self.tabs.addTab(self.tab4, "4. 📱 ADB Real Device")
        
        # 3. Action Buttons
        self.start_btn = QPushButton("Launch Execution Pipeline")
        self.start_btn.setFixedHeight(45)
        btn_font = QFont()
        btn_font.setPointSize(14)
        btn_font.setBold(True)
        self.start_btn.setFont(btn_font)
        self.start_btn.setStyleSheet("background-color: #28a745; color: white; border-radius: 4px;")
        self.start_btn.clicked.connect(self.start_automation)
        self.main_layout.addWidget(self.start_btn)
        
        # 4. Terminal Log Mirror
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        log_font = QFont("Menlo", 12)
        log_font.setStyleHint(QFont.StyleHint.Monospace)
        self.log_box.setFont(log_font)
        self.log_box.setStyleSheet("background-color: #1e1e1e; color: #d4d4d4;")
        self.main_layout.addWidget(self.log_box, stretch=1)
        
        # Setup Logger Emitter
        self.emitter = LogEmitter()
        self.emitter.log_signal.connect(self.append_log)
        self.emitter.stats_signal.connect(self.update_stats)
        
        # Safe stdout hook into our Qt Signal
        sys.stdout = TextRedirector(self.emitter)
        
        print("UI Application Loaded... Ready to receive commands.\\n")

    def setup_create_tab(self):
        info_label = QLabel("[STATUS] Pulling rows directly from FakeNameGenerator CSV.")
        info_label.setStyleSheet("color: #0056b3; font-weight: bold; margin-bottom: 10px;")
        
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Parallel Chrome Devices:"))
        self.c_devices = QLineEdit("3")
        self.c_devices.setFixedWidth(80)
        row1.addWidget(self.c_devices)
        row1.addStretch()
        
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Sequential Loops (Accounts per device):"))
        self.c_loops = QLineEdit("100")
        self.c_loops.setFixedWidth(80)
        row2.addWidget(self.c_loops)
        row2.addStretch()
        
        self.tab1_layout.addWidget(info_label)
        self.tab1_layout.addLayout(row1)
        self.tab1_layout.addLayout(row2)
        
    def setup_validate_tab(self):
        info_label = QLabel("[STATUS] Reading 'accounts.txt' and splitting chunks perfectly to parallel threads.")
        info_label.setStyleSheet("color: #0056b3; font-weight: bold; margin-bottom: 10px;")
        
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Parallel Chrome Devices:"))
        self.v_devices = QLineEdit("3")
        self.v_devices.setFixedWidth(80)
        row1.addWidget(self.v_devices)
        row1.addStretch()
        
        # Stats Dashboard
        stats_widget = QWidget()
        stats_widget.setStyleSheet("background-color: #f8f9fa; border: 1px solid #dee2e6; border-radius: 5px;")
        stats_layout = QHBoxLayout(stats_widget)
        
        self.stat_total = QLabel("Total Loaded: 0")
        self.stat_live = QLabel("🟢 Live: 0 (0%)")
        self.stat_dead = QLabel("🔴 Dead: 0")
        
        stats_font = QFont()
        stats_font.setPointSize(14)
        stats_font.setBold(True)
        self.stat_total.setFont(stats_font)
        self.stat_live.setFont(stats_font)
        self.stat_dead.setFont(stats_font)
        
        self.stat_live.setStyleSheet("color: #28a745;")
        self.stat_dead.setStyleSheet("color: #dc3545;")
        
        stats_layout.addWidget(self.stat_total)
        stats_layout.addStretch()
        stats_layout.addWidget(self.stat_live)
        stats_layout.addStretch()
        stats_layout.addWidget(self.stat_dead)
        
        self.tab2_layout.addWidget(info_label)
        self.tab2_layout.addLayout(row1)
        self.tab2_layout.addSpacing(15)
        self.tab2_layout.addWidget(stats_widget)
        
    def setup_manage_tab(self):
        info_label = QLabel("[STATUS] Booting blank Chrome profiles secured by Proxy. No immediate automation.")
        info_label.setStyleSheet("color: #0056b3; font-weight: bold; margin-bottom: 10px;")
        
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Parallel Chrome Devices:"))
        self.m_devices = QLineEdit("1")
        self.m_devices.setFixedWidth(80)
        row1.addWidget(self.m_devices)
        row1.addStretch()
        
        self.tab3_layout.addWidget(info_label)
        self.tab3_layout.addLayout(row1)

    def setup_adb_tab(self):
        # Status label
        adb_status = "✅ uiautomator2 ready" if ADB_AVAILABLE else "❌ uiautomator2 not installed"
        info_label = QLabel(f"[ADB MODE] Controls a REAL Android phone via USB/Wi-Fi ADB.  {adb_status}")
        info_label.setStyleSheet("color: #6f42c1; font-weight: bold; margin-bottom: 10px;")
        self.tab4_layout.addWidget(info_label)

        # Refresh & device list
        device_row = QHBoxLayout()
        device_row.addWidget(QLabel("Connected Device:"))
        self.adb_device_combo = QComboBox()
        self.adb_device_combo.setMinimumWidth(240)
        self._refresh_adb_devices()
        device_row.addWidget(self.adb_device_combo)
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.setFixedWidth(90)
        refresh_btn.clicked.connect(self._refresh_adb_devices)
        device_row.addWidget(refresh_btn)
        device_row.addStretch()
        self.tab4_layout.addLayout(device_row)

        # Mode selection
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Mode:"))
        self.adb_mode_combo = QComboBox()
        self.adb_mode_combo.addItems(["create", "validate", "manage"])
        self.adb_mode_combo.setFixedWidth(120)
        mode_row.addWidget(self.adb_mode_combo)
        mode_row.addStretch()
        self.tab4_layout.addLayout(mode_row)

        # Loops (for create mode)
        loops_row = QHBoxLayout()
        loops_row.addWidget(QLabel("Accounts to create (create mode only):"))
        self.adb_loops = QLineEdit("5")
        self.adb_loops.setFixedWidth(80)
        loops_row.addWidget(self.adb_loops)
        loops_row.addStretch()
        self.tab4_layout.addLayout(loops_row)

        # Init button
        init_btn = QPushButton("⚙️  Init Device (run once per device)")
        init_btn.setStyleSheet("background-color: #6f42c1; color: white; border-radius: 4px; padding: 6px;")
        init_btn.clicked.connect(self._init_adb_device)
        self.tab4_layout.addWidget(init_btn)

    def _refresh_adb_devices(self):
        self.adb_device_combo.clear()
        serials = get_adb_serials()
        if serials:
            for s in serials:
                self.adb_device_combo.addItem(s)
        else:
            self.adb_device_combo.addItem("(no devices found — connect phone & enable USB Debug)")

    def _init_adb_device(self):
        serial = self.adb_device_combo.currentText()
        if not serial or "no devices" in serial:
            print("[ADB] No device selected.")
            return
        print(f"[ADB] Initialising uiautomator2 on {serial}...")
        def _do_init():
            result = subprocess.run(
                [sys.executable, "-m", "uiautomator2", "init", "--serial", serial],
                capture_output=True, text=True
            )
            print(result.stdout[-500:] if result.stdout else "")
            if result.returncode == 0:
                print(f"[ADB] ✅ Device {serial} initialized successfully!")
            else:
                print(f"[ADB] ❌ Init failed: {result.stderr[-300:]}")
        threading.Thread(target=_do_init, daemon=True).start()

    def append_log(self, text):
        """Thread-safe method to append logs and scroll to bottom."""
        self.log_box.insertPlainText(text)
        scrollbar = self.log_box.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def update_stats(self, msg):
        """Thread-safe method to dynamically update validation progress."""
        if msg.startswith("TOTAL:"):
            try:
                self.total_validation = int(msg.split(":")[1])
                self.stat_total.setText(f"Total Loaded: {self.total_validation}")
            except:
                pass
        elif msg == "LIVE":
            self.live_count += 1
        elif msg == "DEAD":
            self.dead_count += 1
            
        completed = self.live_count + self.dead_count
        if completed > 0 and self.total_validation > 0:
            success_rate = (self.live_count / completed) * 100
            self.stat_live.setText(f"🟢 Live: {self.live_count} ({success_rate:.1f}%)")
            self.stat_dead.setText(f"🔴 Dead: {self.dead_count}")
        elif completed > 0:
            self.stat_live.setText(f"🟢 Live: {self.live_count}")
            self.stat_dead.setText(f"🔴 Dead: {self.dead_count}")

    def run_backend(self, choice, num_devices, loops_per_device=0):
        """The actual threaded Engine executing the exact logic of previous main.py seamlessly."""
        try:
            users_to_process = []
            start_index = 0
            mode = "create"

            if choice == 1:
                mode = "create"
                total_needed = num_devices * loops_per_device
                csv_path = '/Users/dvdphobia/Downloads/FakeNameGenerator/FakeNameGenerator.com_77e36c85.csv'
                data_handler = UserDataHandler(csv_path)
                users_to_process, start_index = data_handler.get_users(total_needed)
                
                if not users_to_process:
                    print(f"Not enough users left in CSV to spawn the requested {total_needed} accounts.")
                    self.reset_btn()
                    return
                print(f"Starting {num_devices} simultaneous creation threads (Total: {total_needed}), starting from row {start_index}...")

            elif choice == 2:
                mode = "validate"
                if not os.path.exists("accounts.txt"):
                    print("File accounts.txt not found!")
                    self.reset_btn()
                    return
                    
                with open("accounts.txt", "r", encoding="utf-8") as f:
                    lines = [l.strip() for l in f.readlines() if l.strip()]
                    
                for line in lines:
                    parts = line.split('|')
                    if len(parts) >= 3:
                        users_to_process.append({"uid": parts[0], "password": parts[1], "name": parts[2], "full_line": line})
                        
                if not users_to_process:
                    print("No structured accounts found in accounts.txt.")
                    self.reset_btn()
                    return
                    
                print(f"Loaded {len(users_to_process)} accounts! Splitting them across {num_devices} validation threads...")
                
            elif choice == 3:
                mode = "manage"
                print(f"Starting {num_devices} clean spoofed Chrome Profile(s) for manual browsing...")

            # --- THREAD SPAWNING ---
            threads = []
            import math
            chunk_size = math.ceil(len(users_to_process) / num_devices) if choice == 2 and num_devices > 0 else 0
            
            for i in range(num_devices):
                if choice == 1:
                    user_subset = users_to_process[i * loops_per_device : (i + 1) * loops_per_device]
                elif choice == 2:
                    user_subset = users_to_process[i * chunk_size : (i + 1) * chunk_size]
                else:
                    user_subset = [{"GivenName": "Manual", "name": "Manager Profile"}]
                
                if not user_subset:
                    continue
                    
                t = threading.Thread(target=worker, args=(i, user_subset, mode))
                t.daemon = True
                t.start()
                threads.append(t)
                time.sleep(1.5)
                
            print("\\nAll framework instances spanned! Monitoring threads for completion...\\n")
            
            for t in threads:
                t.join()
                
            print("\\n*** ALL OPERATIONS SUCCESSFULLY COMPLETED! ***")
            
        except Exception as e:
            print(f"Engine Fatal Error: {e}")
            
        finally:
            self.reset_btn()
            
    def reset_btn(self):
        """Thread-safe way to reset the launch button text and color"""
        self.start_btn.setEnabled(True)
        self.start_btn.setText("Launch Execution Pipeline")
        self.start_btn.setStyleSheet("background-color: #28a745; color: white; border-radius: 4px;")

    def start_automation(self):
        """Validates numeric input securely, blocks the execute button, and dispatches the background thread."""
        current_index = self.tabs.currentIndex()
        choice = current_index + 1

        # Tab 4: ADB Real Device — separate pipeline
        if choice == 4:
            self._start_adb_automation()
            return
        
        loops_per_device = 0
        try:
            if choice == 1:
                num_devices = int(self.c_devices.text())
                loops_per_device = int(self.c_loops.text())
            elif choice == 2:
                num_devices = int(self.v_devices.text())
            elif choice == 3:
                num_devices = int(self.m_devices.text())
                
            if num_devices <= 0: raise ValueError
            if choice == 1 and loops_per_device <= 0: raise ValueError
        except ValueError:
            print("Error: Settings must be configured as valid positive integers!")
            return

        # Reset validation stats when kicking off a new job
        if choice == 2:
            self.total_validation = 0
            self.live_count = 0
            self.dead_count = 0
            self.stat_total.setText("Total Loaded: 0")
            self.stat_live.setText("🟢 Live: 0 (0%)")
            self.stat_dead.setText("🔴 Dead: 0")
                
        self.start_btn.setEnabled(False)
        self.start_btn.setText("Running Sequence... (Check Console Output Below)")
        self.start_btn.setStyleSheet("background-color: #808080; color: white; border-radius: 4px;")
        self.log_box.clear()
        
        # Spin up a daemon thread to run the blocking backend so UI stays super responsive!
        engine_thread = threading.Thread(target=self.run_backend, args=(choice, num_devices, loops_per_device))
        engine_thread.daemon = True
        engine_thread.start()

    def _start_adb_automation(self):
        """Launch the ADB pipeline for the selected real device."""
        if not ADB_AVAILABLE:
            print("[ADB] uiautomator2 is not installed! Run: pip install uiautomator2")
            return

        serial = self.adb_device_combo.currentText()
        if not serial or "no devices" in serial:
            print("[ADB] No device selected. Connect a phone and hit Refresh.")
            return

        mode = self.adb_mode_combo.currentText()
        try:
            loops = int(self.adb_loops.text())
        except ValueError:
            loops = 1

        self.start_btn.setEnabled(False)
        self.start_btn.setText("Running ADB Sequence...")
        self.start_btn.setStyleSheet("background-color: #6f42c1; color: white; border-radius: 4px;")
        self.log_box.clear()

        def _adb_worker():
            try:
                users_to_process = []
                if mode == "create":
                    csv_path = '/Users/dvdphobia/Downloads/FakeNameGenerator/FakeNameGenerator.com_77e36c85.csv'
                    data_handler = UserDataHandler(csv_path)
                    users_to_process, start_index = data_handler.get_users(loops)
                    if not users_to_process:
                        print("[ADB] Not enough CSV rows available.")
                        return
                    print(f"[ADB] Starting {loops} account(s) on {serial}...")
                    for i, user_data in enumerate(users_to_process, 1):
                        print(f"\n[ADB] Account {i}/{loops}: {user_data.get('GivenName')}")
                        run_adb_device(serial, 0, user_data, mode="create")
                        time.sleep(3)

                elif mode == "validate":
                    if not os.path.exists("accounts.txt"):
                        print("[ADB] accounts.txt not found!")
                        return
                    with open("accounts.txt", "r", encoding="utf-8") as f:
                        lines = [l.strip() for l in f if l.strip()]
                    for line in lines:
                        parts = line.split('|')
                        if len(parts) >= 3:
                            users_to_process.append({"uid": parts[0], "password": parts[1],
                                                     "name": parts[2], "full_line": line})
                    print(f"[ADB] Validating {len(users_to_process)} account(s) on {serial}...")
                    for i, user_data in enumerate(users_to_process, 1):
                        print(f"\n[ADB] Validating {i}/{len(users_to_process)}: {user_data.get('name')}")
                        run_adb_device(serial, 0, user_data, mode="validate")
                        time.sleep(2)

                elif mode == "manage":
                    print(f"[ADB] Opening Facebook on {serial} for manual browsing...")
                    run_adb_device(serial, 0, {}, mode="manage")

                print("\n[ADB] ✅ All ADB operations complete!")
            except Exception as e:
                print(f"[ADB] Fatal error: {e}")
            finally:
                self.reset_btn()

        threading.Thread(target=_adb_worker, daemon=True).start()
            
        # Reset validation stats when kicking off a new job
        if choice == 2:
            self.total_validation = 0
            self.live_count = 0
            self.dead_count = 0
            self.stat_total.setText("Total Loaded: 0")
            self.stat_live.setText("🟢 Live: 0 (0%)")
            self.stat_dead.setText("🔴 Dead: 0")
                
        self.start_btn.setEnabled(False)
        self.start_btn.setText("Running Sequence... (Check Console Output Below)")
        self.start_btn.setStyleSheet("background-color: #808080; color: white; border-radius: 4px;")
        self.log_box.clear()
        
        # Spin up a daemon thread to run the blocking backend so UI stays super responsive!
        engine_thread = threading.Thread(target=self.run_backend, args=(choice, num_devices, loops_per_device))
        engine_thread.daemon = True
        engine_thread.start()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    window = App()
    window.show()
    sys.exit(app.exec())
