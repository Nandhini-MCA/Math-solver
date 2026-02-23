
import google.generativeai as genai

GOOGLE_API_KEY = "AIzaSyDIlj3qrFoBy8JybmlVK4PuOuBfWXJjMNI"

genai.configure(api_key=GOOGLE_API_KEY)

print("Available models:")
for m in genai.list_models():
  if 'generateContent' in m.supported_generation_methods:
    print(m.name)
