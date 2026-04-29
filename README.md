# Cisco vManage API Toolkit

This project provides a set of Python scripts to interact with the Cisco vManage API. It is designed to extract device inventory data and retrieve system logs (alarms, events, and audit logs) from a vManage instance.

## Overview

The toolkit includes two main scripts:
1. `inventory.py`: Retrieves and displays a formatted list of all devices managed by vManage, including their hostname, system IP, device model, state, and reachability.
2. `vmanage_get_logs.py`: Connects to vManage to extract alarms, events, and audit logs. It implements a workaround for common parser crash errors (REST0001) by utilizing local client-side filtering and saves the collected logs locally in JSON format for further processing (e.g., forwarding to an SIEM like QRadar).

## Prerequisites

- Python 3.6 or higher.
- `requests` library.
- `python-dotenv` library.

You can install the dependencies using pip:
  ```bash
  pip install requests python-dotenv
  ```
- Network access to the Cisco vManage instance.
- A vManage user account (Read-Only privileges are sufficient).

## Configuration

Before running the scripts, you must configure your connection parameters using an environment file.

1. Copy the provided `.env.example` file to a new file named `.env`:
   ```bash
   cp .env.example .env
   ```

2. Open `.env` and update the variables with your specific vManage details:
   ```env
   VMANAGE_IP=192.168.60.20
   VMANAGE_USERNAME=admin
   VMANAGE_PASSWORD=your_password
   ```

## Usage

### 1. Device Inventory (`inventory.py`)

Run this script to retrieve the current status of all devices in the SD-WAN fabric.

```bash
python inventory.py
```

**Expected Output:**
A tabulated list containing:
- Hostname
- System IP
- Device Model
- State
- Reachability

### 2. Log Extraction (`vmanage_get_logs.py`)

Run this script to fetch alarms, events, and audit logs. 

```bash
python vmanage_get_logs.py
```

**Features:**
- **State Management:** The script creates a `vmanage_sync_state.txt` file to keep track of the last execution time. On its first run, it fetches logs from the last 60 minutes. On subsequent runs, it fetches logs generated since the last successful execution.
- **Data Export:** The retrieved logs are saved as JSON files in the `vmanage_logs_local` directory. These files are timestamped and can be processed by external logging systems.
- **Console Summary:** A brief, human-readable summary of the fetched logs is printed to the console during execution.

## Important Notes

- **Self-Signed Certificates:** The scripts are configured to ignore SSL certificate validation errors (typical for out-of-the-box vManage instances using self-signed certificates). 
- **CSRF Tokens:** The scripts automatically handle JSESSIONID and X-XSRF-TOKEN extraction and injection for authentication.
