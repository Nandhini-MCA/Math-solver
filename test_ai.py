
import google.generativeai as genai

GOOGLE_API_KEY = "AIzaSyDIlj3qrFoBy8JybmlVK4PuOuBfWXJjMNI"

try:
    genai.configure(api_key=GOOGLE_API_KEY)
    model = genai.GenerativeModel('gemini-1.5-flash')
    response = model.generate_content("Say hello")
    print(f"Status: SUCCESS")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Status: FAILED")
    print(f"Error: {e}")
