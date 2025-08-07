from pymongo import MongoClient
import bcrypt
from datetime import datetime

# MongoDB connection
client = MongoClient("mongodb://localhost:27017/")
db = client["homecook"]  # Use the "homecook" database
users_collection = db["users"]  # Access the "users" collection

# User data
username = "john_doe"
email = "john@example.com"
password = "password123"  # Plain-text password

# Hash the password
hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

# Insert the user into the "users" collection
user = {
    "username": username,
    "email": email,
    "password": hashed_password,  # Store the hashed password
    "created_at": datetime.utcnow()
}

# Insert the document
result = users_collection.insert_one(user)
print(f"Inserted user with ID: {result.inserted_id}")

# Verify the inserted user
user = users_collection.find_one({"email": "john@example.com"})
if user:
    print("User found:", user)
else:
    print("User not found.")

# Verify password during login
input_password = "password123"  # Password entered by the user
hashed_password = user["password"]  # Hashed password from the database

if bcrypt.checkpw(input_password.encode('utf-8'), hashed_password):
    print("Password is correct!")
else:
    print("Invalid password.")