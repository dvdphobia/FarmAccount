import time
import threading
from device import run_device
from data_handler import UserDataHandler

def worker(device_id, user_data_list, mode="create"):
    """A threaded worker that processes a batch of accounts sequentially on the same device ID."""
    total_loops = len(user_data_list)
    for loop_num, user_data in enumerate(user_data_list, start=1):
        target_name = user_data.get('GivenName') if mode == 'create' else user_data.get('name')
        print(f"\n[Thread {device_id} | Loop {loop_num}/{total_loops}] Initializing {mode} setup for: {target_name}")
        
        # This function starts chrome, runs the automation, and safely closes chrome in a blocking manner!
        run_device(device_id, user_data, False, mode=mode)
        
        # Brief stagger before spawning the next Chrome instance on this thread
        time.sleep(3)
        
    print(f"\n[Thread {device_id}] All {total_loops} {mode} loops successfully completed!")

def main():
    print("================================")
    print("===  FACEBOOK FARMING TOOL   ===")
    print("================================")
    print("1. Create New Accounts")
    print("2. Validate Existing Accounts")
    print("3. Open Chrome Profile Manager (Manual Browse)")
    choice = input("\nSelect an option (1, 2, or 3): ").strip()
    
    if choice not in ["1", "2", "3"]:
        print("Invalid choice. Exiting.")
        return
        
    try:
        num_devices = int(input("How many parallel Chrome devices? ").strip())
        if choice == "1":
            loops_per_device = int(input("How many sequential loops per device? ").strip())
    except ValueError:
        print("Please enter valid numbers.")
        return
        
    users_to_process = []
    start_index = 0
    mode = "create"

    if choice == "1":
        mode = "create"
        total_needed = num_devices * loops_per_device
        csv_path = '/Users/dvdphobia/Downloads/FakeNameGenerator/FakeNameGenerator.com_77e36c85.csv'
        data_handler = UserDataHandler(csv_path)
        users_to_process, start_index = data_handler.get_users(total_needed)
        
        if not users_to_process:
            print(f"Not enough users left in CSV to spawn the requested {total_needed} accounts.")
            return
        print(f"Starting {num_devices} simultaneous creation threads (Total: {total_needed}), starting from CSV row index {start_index}...")

    elif choice == "2":
        mode = "validate"
        import os
        if not os.path.exists("accounts.txt"):
            print("File accounts.txt not found!")
            return
            
        with open("accounts.txt", "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f.readlines() if l.strip()]
            
        # Parse into dictionaries comparable to user_data handling
        for line in lines:
            parts = line.split('|')
            if len(parts) >= 3:
                users_to_process.append({"uid": parts[0], "password": parts[1], "name": parts[2], "full_line": line})
                
        if not users_to_process:
            print("No structured accounts found in accounts.txt.")
            return
            
        print(f"Loaded {len(users_to_process)} accounts! Splitting them across {num_devices} validation threads...")
        
    elif choice == "3":
        mode = "manage"
        print(f"Starting {num_devices} clean spoofed Chrome Profile(s) for manual browsing...")

    # ----- THREAD SPAWNING -----
    threads = []
    import math
    
    # Pre-compute chunk size if validating all
    chunk_size = math.ceil(len(users_to_process) / num_devices) if choice == "2" and num_devices > 0 else 0
    
    for i in range(num_devices):
        # We slice the total list of users so each thread gets its exact batch of user_data rows
        if choice == "1":
            user_subset = users_to_process[i * loops_per_device : (i + 1) * loops_per_device]
        elif choice == "2":
            user_subset = users_to_process[i * chunk_size : (i + 1) * chunk_size]
        else:
            user_subset = [{"GivenName": "Manual", "name": "Manager Profile"}]
        
        if not user_subset:
            continue
            
        t = threading.Thread(target=worker, args=(i, user_subset, mode))
        t.daemon = True # Allows application to exit cleanly on Ctrl+C
        t.start()
        threads.append(t)
        time.sleep(1.5) # Stagger initializations
        
    try:
        print("\nAll devices spawned! Waiting for threads to finish...\n")
        
        for t in threads:
            t.join()
            
        print("\nAll threads complete. Automation run finished successfully!")
    except KeyboardInterrupt:
        print("\nReceived shutdown signal. Exiting and closing browsers...")

if __name__ == "__main__":
    main()
