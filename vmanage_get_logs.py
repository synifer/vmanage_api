import requests
import urllib3
import json
import os
import sys
import time
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Disable warnings for Self-Signed certificates of vManage
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ================= LAB CONFIGURATION =================
VMANAGE_IP = os.getenv("VMANAGE_IP")
USERNAME = os.getenv("VMANAGE_USERNAME")
PASSWORD = os.getenv("VMANAGE_PASSWORD")

if not all([VMANAGE_IP, USERNAME, PASSWORD]):
    print("[ERROR] Please set VMANAGE_IP, VMANAGE_USERNAME, and VMANAGE_PASSWORD in the .env file.")
    sys.exit(1)
STATE_FILE = "vmanage_sync_state.txt"
EXPORT_DIR = "vmanage_logs_local"

# API Endpoints (Note 'event' is singular)
ENDPOINTS = {
    "alarms": "/dataservice/alarms",
    "events": "/dataservice/event",
    "audit": "/dataservice/auditlog"
}
# ============================================================

class VManageAPI:
    def __init__(self):
        self.base_url = f"https://{VMANAGE_IP}"
        self.session = requests.Session()
        self.session.verify = False  # Ignore SSL check
        self.login()

    def login(self):
        """Initialize session and retrieve Anti-CSRF token"""
        print("[*] Initializing session with vManage...")
        auth_payload = {'j_username': USERNAME, 'j_password': PASSWORD}
        res = self.session.post(f"{self.base_url}/j_security_check", data=auth_payload)
        
        if res.status_code != 200:
            print(f"[ERROR] Authentication failed. HTTP Code: {res.status_code}")
            exit(1)
            
        token_res = self.session.get(f"{self.base_url}/dataservice/client/token")
        if token_res.status_code == 200:
            self.session.headers.update({
                'X-XSRF-TOKEN': token_res.text,
                'Content-Type': 'application/json'
            })
            print("[*] JSESSIONID and X-XSRF-TOKEN retrieved successfully.")
        else:
            print(f"[WARNING] Failed to retrieve CSRF Token (Possibly older vManage version). HTTP: {token_res.status_code}")

    def fetch_logs(self, endpoint, start_time, end_time):
        """
        Workaround for REST0001 (NMS Parser Crash) error.
        Uses a basic GET request with local Client-Side Filtering.
        """
        # The count=10000 parameter ensures maximum page size retrieval
        url = f"{self.base_url}{endpoint}?count=10000"
        
        # Execute GET request (without JSON body) which never causes parser crash
        res = self.session.get(url)
        
        if res.status_code != 200:
            print(f"[ERROR] API {endpoint} returned code {res.status_code}. Body: {res.text}")
            return []
            
        raw_data = res.json().get('data', [])
        filtered_data = []
        
        # Local in-memory filtering
        for item in raw_data:
            # Normalize timestamps (different log types use different keys)
            timestamp = item.get('entry_time') or item.get('active_time') or item.get('create_time')
            
            if timestamp is not None:
                try:
                    ts_int = int(timestamp)
                    if start_time <= ts_int <= end_time:
                        filtered_data.append(item)
                except (ValueError, TypeError):
                    continue
                    
        return filtered_data

def print_parser_summary(log_type, data):
    """Local parser for console output (Human-Readable)"""
    count = len(data)
    print(f"\n[{log_type.upper()}] Found records: {count}")
    
    if count == 0:
        return

    # Output the last 2 records for illustration
    print("-" * 60)
    for i, item in enumerate(data[:2]):
        # Adapt fields for different log types
        timestamp = item.get('entry_time') or item.get('active_time')
        dt = datetime.fromtimestamp(int(timestamp)/1000).strftime('%Y-%m-%d %H:%M:%S') if timestamp else "N/A"
        
        host = item.get('host-name', 'System')
        
        if log_type == 'alarms':
            msg = item.get('message', 'N/A')
            severity = item.get('severity', 'N/A')
            print(f"[{dt}] HOST: {host} | SEV: {severity} | MSG: {msg}")
        
        elif log_type == 'events':
            event_name = item.get('eventname', 'N/A')
            msg = item.get('message', 'N/A')
            print(f"[{dt}] HOST: {host} | EVENT: {event_name} | MSG: {msg}")
            
        elif log_type == 'audit':
            user = item.get('staticaudituser', 'N/A')
            action = item.get('logmessage', 'N/A')
            print(f"[{dt}] USER: {user} | ACTION: {action}")
    
    if count > 2:
        print(f"... and {count - 2} more records.")
    print("-" * 60)

def main():
    end_time = int(time.time() * 1000)
    
    # State Management mechanism (reading last execution time)
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, 'r') as f:
            start_time = int(f.read().strip())
    else:
        # If running for the first time - gather logs for the last 60 minutes
        start_time = end_time - (60 * 60 * 1000)

    start_str = datetime.fromtimestamp(start_time/1000).strftime('%Y-%m-%d %H:%M:%S')
    end_str = datetime.fromtimestamp(end_time/1000).strftime('%Y-%m-%d %H:%M:%S')
    
    print(f"\n[*] Request Time Window: {start_str} -> {end_str}")

    api = VManageAPI()
    all_logs = {}
    total_records = 0

    # Data collection
    for log_type, endpoint in ENDPOINTS.items():
        data = api.fetch_logs(endpoint, start_time, end_time)
        all_logs[log_type] = data
        total_records += len(data)
        print_parser_summary(log_type, data)

    # Save to disk (Emulating queue before sending to QRadar)
    if total_records > 0:
        if not os.path.exists(EXPORT_DIR):
            os.makedirs(EXPORT_DIR)
        
        file_name = f"vmanage_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        file_path = os.path.join(EXPORT_DIR, file_name)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(all_logs, f, indent=4)
        print(f"\n[*] Data successfully saved to file: {file_path}")
    else:
        print("\n[*] No new events found for the specified period. File not created.")

    # Update State file for the next run
    with open(STATE_FILE, 'w') as f:
        f.write(str(end_time))
    print("[*] State file updated. Script execution finished.")

if __name__ == "__main__":
    main()