from pymongo import MongoClient
import os
from dotenv import load_dotenv

load_dotenv()
uri = os.getenv("MONGODB_URI")

try:
    client = MongoClient(uri)
    db = client["homecook"]
    print("✅ Successfully connected to MongoDB!")
    print("Collections:", db.list_collection_names())
except Exception as e:
    print("❌ Connection failed:", e)