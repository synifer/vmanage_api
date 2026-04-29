import requests
import urllib3
import sys
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Suppress warnings about missing SSL certificate validation (typical for vManage with standard self-signed cert)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class VManageAPI:
    def __init__(self, vmanage_host, username, password):
        self.base_url = f"https://{vmanage_host}"
        self.session = requests.Session()
        self.session.verify = False  # Ignore SSL Certificate validation
        self.login(username, password)

    def login(self, username, password):
        """Initialize session and retrieve X-XSRF-TOKEN"""
        login_url = f"{self.base_url}/j_security_check"
        payload = {'j_username': username, 'j_password': password}
        
        # 1. Retrieve JSESSIONID
        auth_response = self.session.post(login_url, data=payload)
        if auth_response.status_code != 200:
            print(f"Authentication failed. HTTP Status: {auth_response.status_code}")
            sys.exit(1)

        # 2. Retrieve X-XSRF-TOKEN
        token_url = f"{self.base_url}/dataservice/client/token"
        token_response = self.session.get(token_url)
        
        if token_response.status_code == 200:
            # Inject token into global session headers
            self.session.headers.update({'X-XSRF-TOKEN': token_response.text})
        elif token_response.status_code == 404:
            # For older vManage versions (<19.2) where token is not supported
            pass
        else:
            print(f"Failed to fetch X-XSRF-TOKEN. HTTP Status: {token_response.status_code}")

    def get_device_list(self):
        """Call endpoint to retrieve device list"""
        device_url = f"{self.base_url}/dataservice/device"
        response = self.session.get(device_url)
        
        if response.status_code == 200:
            # Parse JSON and return list of dictionaries from 'data' key
            return response.json().get('data', [])
        else:
            print(f"API Request failed. HTTP Status: {response.status_code}")
            return []

if __name__ == "__main__":
    # Connection parameters loaded from environment variables (.env)
    VMANAGE_IP = os.getenv("VMANAGE_IP")
    USERNAME = os.getenv("VMANAGE_USERNAME")
    PASSWORD = os.getenv("VMANAGE_PASSWORD")
    
    if not all([VMANAGE_IP, USERNAME, PASSWORD]):
        print("Error: Please set VMANAGE_IP, VMANAGE_USERNAME, and VMANAGE_PASSWORD in the .env file.")
        sys.exit(1)

    # Initialize class
    api = VManageAPI(VMANAGE_IP, USERNAME, PASSWORD)
    
    # Retrieve data
    devices = api.get_device_list()

    # Formatted output
    print(f"{'Hostname':<25} | {'System IP':<15} | {'Device Model':<15} | {'State':<15} | {'Reachability'}")
    print("-" * 90)
    
    for device in devices:
        hostname = device.get('host-name', 'N/A')
        system_ip = device.get('system-ip', 'N/A')
        device_model = device.get('device-model', 'N/A')
        state = device.get('state', 'N/A')
        reachability = device.get('reachability', 'N/A')
        
        print(f"{hostname:<25} | {system_ip:<15} | {device_model:<15} | {state:<15} | {reachability}")