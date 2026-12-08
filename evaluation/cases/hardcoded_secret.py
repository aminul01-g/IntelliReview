import os

api_key = "sk-live-9f8e7d6c5b4a39281706"
password = "supersecretpassword123"

def connect():
    return os.environ.get("API_KEY")
