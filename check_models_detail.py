
import google.generativeai as genai

GOOGLE_API_KEY = "AIzaSyDIlj3qrFoBy8JybmlVK4PuOuBfWXJjMNI"
genai.configure(api_key=GOOGLE_API_KEY)

try:
    print("Listing all models...")
    for m in genai.list_models():
        print(f"Name: {m.name}, Methods: {m.supported_generation_methods}")
except Exception as e:
    print(f"Error: {e}")
