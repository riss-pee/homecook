from pymongo import MongoClient

# MongoDB connection string for local instance without authentication
mongodb_uri = "mongodb://localhost:27017/"

# Connect to MongoDB
try:
    client = MongoClient(mongodb_uri)
    print("Successfully connected to MongoDB!")
except Exception as e:
    print(f"Failed to connect to MongoDB: {e}")
    exit()

# Access the database
db = client["homecook"]  # Replace "homecook" with your database name

# Test the connection by listing all databases
try:
    databases = client.list_database_names()
    print("Databases:", databases)
except Exception as e:
    print(f"Failed to list databases: {e}")

# Example: Insert a document into a collection
try:
    # Access the "users" collection
    users_collection = db["users"]

    # Insert a document
    user = {
        "name": "John Doe",
        "email": "john@example.com",
        "age": 30
    }
    result = users_collection.insert_one(user)
    print(f"Inserted document with ID: {result.inserted_id}")
except Exception as e:
    print(f"Failed to insert document: {e}")

# Example: Query the "users" collection
try:
    # Find all documents in the "users" collection
    users = users_collection.find()
    print("Users in the collection:")
    for user in users:
        print(user)
except Exception as e:
    print(f"Failed to query documents: {e}")

# Close the connection
client.close()
print("MongoDB connection closed.")