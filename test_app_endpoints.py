
import requests
import json

BASE_URL = "http://127.0.0.1:5000"

def test_home():
    try:
        response = requests.get(BASE_URL)
        print(f"GET /: {response.status_code}")
        if response.status_code == 200:
            print("Home page loaded successfully.")
        else:
            print(f"Failed to load home page: {response.status_code}")
    except Exception as e:
        print(f"Error accessing home page: {e}")

def test_register():
    url = f"{BASE_URL}/register"
    # Use a random email to avoid collision on repeated runs if previous cleanup failed
    import random
    rand_id = random.randint(1000, 9999)
    email = f"testuser{rand_id}@example.com"
    
    payload = {
        "username": f"TestUser{rand_id}",
        "email": email,
        "password": "password123",
        "age": "25",
        "eduType": "Bachelor",
        "eduDetails": "Computer Science"
    }
    
    try:
        response = requests.post(url, json=payload)
        print(f"POST /register: {response.status_code}")
        print(f"Response: {response.json()}")
        if response.status_code == 200 and response.json().get("status") == "success":
            print("Registration successful.")
            return email
        else:
            print("Registration failed.")
            return None
    except Exception as e:
        print(f"Error during registration: {e}")
        return None

def test_login(email):
    if not email:
        print("Skipping login test due to registration failure.")
        return

    url = f"{BASE_URL}/login"
    payload = {
        "email": email,
        "password": "password123"
    }
    
    try:
        response = requests.post(url, json=payload)
        print(f"POST /login: {response.status_code}")
        print(f"Response: {response.json()}")
        if response.status_code == 200 and response.json().get("status") == "success":
            print("Login successful.")
        else:
            print("Login failed.")
    except Exception as e:
        print(f"Error during login: {e}")

def test_ai_solve():
    url = f"{BASE_URL}/ai-solve"
    payload = {
        "problem": "2 + 2"
    }
    
    try:
        response = requests.post(url, json=payload)
        print(f"POST /ai-solve (Math): {response.status_code}")
        print(f"Response: {response.json()}")
        
        result = response.json().get("result")
        if result and "4" in str(result):
             print("Math solver working correctly.")
        else:
             print("Math solver might have an issue.")

    except Exception as e:
        print(f"Error during AI solve: {e}")

if __name__ == "__main__":
    print("Starting tests...")
    test_home()
    email = test_register()
    test_login(email)
    test_ai_solve()
    print("Tests completed.")
