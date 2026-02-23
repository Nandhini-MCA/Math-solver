
import requests
import sys
import random

BASE_URL = "http://127.0.0.1:5000"

def run_test():
    print("--- Starting Test ---")
    
    # 1. Register
    rand_id = random.randint(10000, 99999)
    email = f"user_{rand_id}@test.com"
    payload = {
        "username": f"User_{rand_id}",
        "email": email,
        "password": "password123",
        "age": "30",
        "eduType": "Master",
        "eduDetails": "Physics"
    }
    
    print(f"Attempting to register: {email}")
    try:
        resp = requests.post(f"{BASE_URL}/register", json=payload)
        print(f"Register status: {resp.status_code}")
        print(f"Register body: {resp.text}")
    except Exception as e:
        print(f"Register failed with exception: {e}")
        return

    # 2. Login
    print(f"Attempting to login: {email}")
    login_payload = {
        "email": email,
        "password": "password123"
    }
    try:
        resp = requests.post(f"{BASE_URL}/login", json=login_payload)
        print(f"Login status: {resp.status_code}")
        print(f"Login body: {resp.text}")
    except Exception as e:
        print(f"Login failed with exception: {e}")

if __name__ == "__main__":
    run_test()
