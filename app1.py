from pymongo import MongoClient
import bcrypt

# Connect to MongoDB
client = MongoClient('mongodb://localhost:27017/')  # Replace with your MongoDB URI
db = client['homecook']  # Use the 'homecook' database
users_collection = db['users']  # Use the 'users' collection

def register_user(email, password):
    # Check if the user already exists
    if users_collection.find_one({'email': email}):
        return False, 'User already exists'

    # Hash the password
    hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

    # Insert the user into the database
    user = {
        'email': email,
        'password': hashed_password
    }
    users_collection.insert_one(user)

    return True, 'User registered successfully'

def login_user(email, password):
    # Find the user by email
    user = users_collection.find_one({'email': email})
    if not user:
        return False, 'Invalid credentials'

    # Compare the provided password with the hashed password
    if bcrypt.checkpw(password.encode('utf-8'), user['password']):
        return True, 'Login successful'
    else:
        return False, 'Invalid credentials'

if __name__ == '__main__':
    # Test registration
    email = 'user@example.com'
    password = 'password123'

    success, message = register_user(email, password)
    print(message)  # Output: User registered successfully

    # Test login
    success, message = login_user(email, password)
    print(message)  # Output: Login successful

    # Test login with wrong password
    success, message = login_user(email, 'wrongpassword')
    print(message)  # Output: Invalid credentials