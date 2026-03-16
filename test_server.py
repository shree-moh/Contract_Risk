import requests
import time
import subprocess
import sys
import os
from pathlib import Path

# Configuration
SERVER_URL = "http://localhost:8000"
PDF_PATH = Path("//input_pdfs/GTC for Purchase Rev. 06 dated July 2022.pdf")

def start_server():
    print("Starting server...")
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"],
        cwd="/Users/srimanmohapatra/Downloads/contract_risk",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    # Wait for server to start
    for _ in range(30):
        try:
            requests.get(f"{SERVER_URL}/health")
            print("Server started successfully.")
            return process
        except requests.exceptions.ConnectionError:
            time.sleep(1)
    
    print("Failed to start server.")
    process.kill()
    return None

def test_analyze_endpoint():
    print(f"Testing /analyze endpoint with {PDF_PATH.name}...")
    if not PDF_PATH.exists():
        print(f"Error: Test PDF not found at {PDF_PATH}")
        return False

    with open(PDF_PATH, "rb") as f:
        files = {"file": (PDF_PATH.name, f, "application/pdf")}
        try:
            response = requests.post(f"{SERVER_URL}/analyze", files=files, timeout=300)
            if response.status_code == 200:
                data = response.json()
                print("Response received successfully.")
                print(f"Filename: {data.get('filename')}")
                print(f"Total Risks: {data.get('total_risks')}")
                if data.get('risks'):
                    print("First risk found:")
                    print(data['risks'][0])
                return True
            else:
                print(f"Error: Server returned status code {response.status_code}")
                print(response.text)
                return False
        except Exception as e:
            print(f"Error during request: {e}")
            return False

def main():
    server_process = start_server()
    if not server_process:
        sys.exit(1)

    try:
        success = test_analyze_endpoint()
        if success:
            print("Test PASSED")
        else:
            print("Test FAILED")
    finally:
        print("Stopping server...")
        server_process.terminate()
        server_process.wait()

if __name__ == "__main__":
    main()
