import csv
import os

class UserDataHandler:
    def __init__(self, csv_path, index_file='last_index.txt'):
        self.csv_path = csv_path
        self.index_file = index_file
        self.users = []
        self._load_csv()

    def _load_csv(self):
        """Loads user data from the specific CSV."""
        with open(self.csv_path, mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                self.users.append(row)

    def _get_last_index(self):
        """Reads the last processed row index from the state file."""
        if os.path.exists(self.index_file):
            with open(self.index_file, 'r') as f:
                try:
                    return int(f.read().strip())
                except ValueError:
                    return 0
        return 0

    def _save_last_index(self, index):
        """Saves the latest row index to the state file."""
        with open(self.index_file, 'w') as f:
            f.write(str(index))

    def get_users(self, count):
        """
        Fetches the next chunk of users based on required count 
        and securely updates the persistence file.
        Returns (list_of_users, start_index). If false, returns (None, -1).
        """
        current_index = self._get_last_index()
        
        if current_index + count > len(self.users):
            return None, -1
        
        selected_users = self.users[current_index : current_index + count]
        self._save_last_index(current_index + count)
        
        return selected_users, current_index
