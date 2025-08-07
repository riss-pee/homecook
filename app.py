from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, make_response
from pymongo import MongoClient
from dotenv import load_dotenv
import os
from datetime import datetime
import bcrypt  # For password hashing and verification
from bson.objectid import ObjectId
from werkzeug.utils import secure_filename
from datetime import timedelta
from functools import wraps
import re

# Load environment variables from .env file
load_dotenv()

# Print MongoDB URI for debugging
mongodb_uri = os.getenv("MONGODB_URI")
print("MongoDB URI:", mongodb_uri)

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")  # Set secret key for session management

# Enhanced session configuration
app.config.update(
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),  # Session expires after 30 minutes
    SESSION_COOKIE_SECURE=True,  # Requires HTTPS
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',  # Helps prevent CSRF
    SESSION_REFRESH_EACH_REQUEST=True,  # Refresh session on each request
    SESSION_COOKIE_NAME='homecook_session',  # Custom session cookie name
    SESSION_COOKIE_PATH='/',
)

# Initialize MongoDB variables
db = None
client = None

# MongoDB connection
try:
    client = MongoClient(mongodb_uri)  # Connect to MongoDB
    db = client["homecook"]  # Use the "homecook" database

    # Collections
    users_collection = db["users"]
    cook_users_collection = db["cook_users"]  # New collection for cooks
    restaurants_collection = db["restaurants"]
    dishes_collection = db["dishes"]
    orders_collection = db["orders"]
    order_items_collection = db["order_items"]
    notifications_collection = db["notifications"]
    reviews_collection = db["reviews"]

    print("Successfully connected to MongoDB!")
except Exception as e:
    print(f"Failed to connect to MongoDB: {e}")

# Configure upload folder
UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Decorator to check if user is logged in
def login_required(role=None):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                session['original_request'] = request.url
                flash('Please login to access this page.', 'error')
                return redirect(url_for('user_login'))
            
            if role and session.get('role') != role:
                flash('You do not have permission to access this page.', 'error')
                return redirect(url_for('index'))
            
            # Set no-cache headers for authenticated pages
            response = make_response(f(*args, **kwargs))
            response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
            response.headers['Pragma'] = 'no-cache'
            response.headers['Expires'] = '-1'
            return response
        return decorated_function
    return decorator

def validate_password(password):
    """Check if password meets requirements"""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter"
    
    if not re.search(r"[0-9]", password):
        return False, "Password must contain at least one number"
    
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        return False, "Password must contain at least one special character"
    
    return True, ""

def validate_email(email):
    """Basic email validation"""
    return re.match(r"[^@]+@[^@]+\.[^@]+", email)

# Home page
@app.route('/')
def index():
    if db is None:
        return "MongoDB connection failed. Please check your connection settings."
    try:
        db.command('ping')
        return render_template('index.html')
    except Exception as e:
        return f"MongoDB connection error: {str(e)}"

# User registration
@app.route('/register_cook', methods=['GET', 'POST'])
def register_cook():
    if db is None:
        return "MongoDB connection failed. Please check your connection settings."
    
    if request.method == 'POST':
        try:
            name = request.form['name']
            email = request.form['email']
            password = request.form['password']
            phone = request.form['phone']
            specialty = request.form['specialty']
            address = request.form['address']
            available_from = request.form['available_from']
            available_to = request.form['available_to']
            
            # Validate email
            if not validate_email(email):
                flash('Invalid email format!', 'error')
                return redirect(url_for('register_cook'))
            
            # Validate password
            is_valid, message = validate_password(password)
            if not is_valid:
                flash(message, 'error')
                return redirect(url_for('register_cook'))

            if cook_users_collection.find_one({"email": email}):
                flash('Email already registered!', 'error')
                return redirect(url_for('register_cook'))

            hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
            cook = {
                "name": name,
                "email": email,
                "phone": phone,
                "specialty": specialty,
                "address": address,
                "available_hours": {
                    "from": available_from,
                    "to": available_to
                },
                "password": hashed_password,
                "role": "cook",
                "dishes": [],
                "created_at": datetime.utcnow(),
                "status": "active"
            }
            cook_users_collection.insert_one(cook)
            flash('Cook registration successful! Please login.', 'success')
            return redirect(url_for('cook_login'))
        
        except KeyError as e:
            flash(f'Missing required field: {e}', 'error')
            return redirect(url_for('register_cook'))
    
    return render_template('register_cook.html')

# User Registration Route
@app.route('/register_user', methods=['GET', 'POST'])
def register_user():
    if db is None:
        return "MongoDB connection failed. Please check your connection settings."
    
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        address = request.form.get('address', '')
        
        # Validate email
        if not validate_email(email):
            flash('Invalid email format!', 'error')
            return redirect(url_for('register_user'))
        
        # Validate password
        is_valid, message = validate_password(password)
        if not is_valid:
            flash(message, 'error')
            return redirect(url_for('register_user'))
        
        if users_collection.find_one({"email": email}):
            flash('Email already registered!', 'error')
            return redirect(url_for('register_user'))

        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        user = {
            "username": username,
            "email": email,
            "address": address,
            "password": hashed_password,
            "role": "user",
            "created_at": datetime.utcnow(),
            "favorites": []
        }
        users_collection.insert_one(user)
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('user_login'))
    
    return render_template('register_user.html')

# User login
@app.route('/user_login', methods=['GET', 'POST'])
def user_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        user = users_collection.find_one({"email": email, "role": "user"})
        if user and bcrypt.checkpw(password.encode('utf-8'), user['password']):
            session.permanent = True
            session['user_id'] = str(user['_id'])
            session['username'] = user['username']
            session['email'] = user['email']
            session['role'] = 'user'
            
            # Create a response object to set cookies
            response = make_response(redirect(url_for('user_dashboard')))
            
            # Set secure cookies
            response.set_cookie(
                'user_auth',
                value='1',
                secure=True,
                httponly=True,
                samesite='Lax',
                max_age=1800  # 30 minutes
            )
            
            # Redirect to original request or dashboard
            next_url = session.pop('original_request', None) or url_for('user_dashboard')
            return redirect(next_url)
        
        flash('Invalid credentials!', 'error')
    
    return render_template('user_login.html')

# Cook login
@app.route('/cook_login', methods=['GET', 'POST'])
def cook_login():
    if db is None:
        return "MongoDB connection failed. Please check your connection settings."
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        cook = cook_users_collection.find_one({"email": email, "role": "cook"})
        if cook and bcrypt.checkpw(password.encode('utf-8'), cook['password']):
            session.permanent = True
            session['user_id'] = str(cook['_id'])
            session['email'] = cook['email']
            session['role'] = 'cook'
            
            # Create a response object to set cookies
            response = make_response(redirect(url_for('cook_dashboard')))
            
            # Set secure cookies
            response.set_cookie(
                'cook_auth',
                value='1',
                secure=True,
                httponly=True,
                samesite='Lax',
                max_age=1800  # 30 minutes
            )
            
            flash('Cook login successful!', 'success')
            return response
        else:
            flash('Invalid credentials!', 'error')
    return render_template('cook_login.html')

@app.route('/update_profile', methods=['POST'])
@login_required(role='user')
def update_profile():
    if request.method == 'POST':
        try:
            user_id = session['user_id']
            current_password = request.form['current_password']
            new_password = request.form.get('new_password')
            
            # Verify current password if changing password
            if new_password:
                user = users_collection.find_one({"_id": ObjectId(user_id)})
                if not user or not bcrypt.checkpw(current_password.encode('utf-8'), user['password']):
                    flash('Current password is incorrect', 'error')
                    return redirect(url_for('user_dashboard'))
            
            # Update basic info
            update_data = {
                "username": request.form['username'],
                "email": request.form['email'],
                "phone": request.form['phone'],
                "address": request.form['address']
            }
            
            # Update password if provided
            if new_password:
                hashed_password = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt())
                update_data['password'] = hashed_password
            
            # Handle profile picture upload
            if 'profile_pic' in request.files:
                file = request.files['profile_pic']
                if file and allowed_file(file.filename):
                    filename = secure_filename(f"{user_id}.jpg")
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], 'profile_pics', filename))
                    update_data['profile_pic'] = filename
            
            users_collection.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": update_data}
            )
            
            # Update session data
            session['username'] = request.form['username']
            session['email'] = request.form['email']
            
            flash('Profile updated successfully!', 'success')
            return redirect(url_for('user_dashboard'))
        
        except Exception as e:
            flash(f'Error updating profile: {str(e)}', 'error')
            return redirect(url_for('user_dashboard'))
    
    return redirect(url_for('user_dashboard'))

@app.route('/meals')
@login_required(role='user')
def meals():
    print("DEBUG: Fetching meals...")  # Add debug print
    meals = list(dishes_collection.find())
    print(f"DEBUG: Found {len(meals)} meals")  # Debug count
    
    # Debug: Print first meal if exists
    if meals:
        print("DEBUG: First meal:", meals[0])
    
    return render_template('meals.html', meals=meals)

@app.route('/edit_dish/<dish_id>', methods=['GET', 'POST'])
@login_required(role='cook')
def edit_dish(dish_id):
    # Get the dish and verify ownership
    dish = dishes_collection.find_one({
        "_id": ObjectId(dish_id), 
        "cook_id": ObjectId(session['user_id'])
    })
    
    if not dish:
        flash('Dish not found or you do not have permission to edit it', 'error')
        return redirect(url_for('cook_dashboard'))
    
    # Get cook's information
    cook = cook_users_collection.find_one({"_id": ObjectId(session['user_id'])})
    
    if request.method == 'POST':
        # Handle form submission and update dish
        updates = {
            "name": request.form['name'],
            "description": request.form['description'],
            "price": float(request.form['price']),
            "ingredients": [i.strip() for i in request.form['ingredients'].split(',')],
            "cooking_time": int(request.form['cooking_time']),
            "spice_level": request.form['spice_level'],
            "available": 'available' in request.form
        }
        
        # Handle image upload if provided
        if 'image' in request.files:
            file = request.files['image']
            if file and allowed_file(file.filename):
                filename = secure_filename(f"{dish_id}.{file.filename.rsplit('.', 1)[1].lower()}")
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                updates['image_url'] = f'uploads/{filename}'
        
        dishes_collection.update_one({"_id": ObjectId(dish_id)}, {"$set": updates})
        flash('Dish updated successfully!', 'success')
        return redirect(url_for('cook_dashboard'))
    
    return render_template('edit_dish.html', dish=dish, cook=cook)

@app.route('/delete_dish/<dish_id>', methods=['POST'])
@login_required(role='cook')
def delete_dish(dish_id):
    # Verify dish belongs to current cook (same security check as edit_dish)
    dish = dishes_collection.find_one({
        "_id": ObjectId(dish_id),
        "cook_id": ObjectId(session['user_id'])
    })
    
    if not dish:
        flash('Dish not found or permission denied', 'error')
        return redirect(url_for('cook_dashboard'))
    
    try:
        # 1. Delete the dish image if it exists
        if dish.get('image_url'):
            try:
                image_path = os.path.join(app.config['UPLOAD_FOLDER'], dish['image_url'].split('/')[-1])
                if os.path.exists(image_path):
                    os.remove(image_path)
            except Exception as e:
                app.logger.error(f"Error deleting image: {str(e)}")
        
        # 2. Remove dish from dishes collection
        dishes_collection.delete_one({"_id": ObjectId(dish_id)})
        
        # 3. Remove reference from cook's dishes array
        cook_users_collection.update_one(
            {"_id": ObjectId(session['user_id'])},
            {"$pull": {"dishes": ObjectId(dish_id)}}
        )
        
        # 4. Clean up any related orders (optional)
        order_items_collection.delete_many({"dish_id": ObjectId(dish_id)})
        
        flash('Dish deleted successfully', 'success')
    
    except Exception as e:
        flash(f'Error deleting dish: {str(e)}', 'error')
        app.logger.error(f"Dish deletion failed: {str(e)}")
    
    return redirect(url_for('cook_dashboard'))

# User Dashboard (Menu)
@app.route('/menu')
@login_required(role='user')
def menu():
    dishes = list(dishes_collection.aggregate([
        {
            "$lookup": {
                "from": "cook_users",
                "localField": "cook_id",
                "foreignField": "_id",
                "as": "cook_info"
            }
        },
        {"$unwind": "$cook_info"},
        {
            "$project": {
                "name": 1,
                "description": 1,
                "price": 1,
                "ingredients": 1,
                "cooking_time": 1,
                "spice_level": 1,
                "image_url": 1,
                "available": 1,
                "cook_name": "$cook_info.name",
                "cook_specialty": "$cook_info.specialty",
                "cook_rating": "$cook_info.rating",
                "created_at": 1
            }
        },
        {"$sort": {"created_at": -1}}  # Newest dishes first
    ]))
    
    return render_template('menu.html', dishes=dishes)

# Cook Dashboard
@app.route('/cook_dashboard')
@login_required(role='cook')
def cook_dashboard():
    cook_id = session['user_id']
    # Get cook's dishes and information
    cook = cook_users_collection.find_one({"_id": ObjectId(cook_id)})
    dishes = list(dishes_collection.find({"cook_id": ObjectId(cook_id)}))
    
    return render_template('cook_dashboard.html', cook=cook, dishes=dishes)

@app.route('/user_dashboard')
@login_required(role='user')
def user_dashboard():
    # Get order count
    order_count = order_items_collection.count_documents({
        "user_id": ObjectId(session['user_id']),
        "status": {"$ne": "cancelled"}
    })
    
    # Get last order date
    last_order = order_items_collection.find_one(
        {"user_id": ObjectId(session['user_id'])},
        sort=[("order_date", -1)]
    )
    
    last_order_date = last_order['order_date'].strftime("%B %d, %Y") if last_order else "No orders yet"
    
    return render_template('user_dashboard.html',
                         order_count=order_count,
                         last_order_date=last_order_date)

@app.route('/add_dish', methods=['GET', 'POST'])
@login_required(role='cook')
def add_dish():
    # Get cook's information
    cook = cook_users_collection.find_one({"_id": ObjectId(session['user_id'])})
    
    if request.method == 'POST':
        try:
            cook_id = session['user_id']
            name = request.form['name']
            description = request.form['description']
            price = float(request.form['price'])
            ingredients = [i.strip() for i in request.form['ingredients'].split(',')]
            cooking_time = int(request.form['cooking_time'])
            spice_level = request.form['spice_level']
            available = 'available' in request.form
            
            # Handle file upload
            image_url = None
            if 'image' in request.files:
                file = request.files['image']
                if file and allowed_file(file.filename):
                    filename = secure_filename(f"{cook_id}_{name}.{file.filename.rsplit('.', 1)[1].lower()}")
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                    image_url = url_for('static', filename=f'uploads/{filename}')
            
            dish = {
                "cook_id": ObjectId(cook_id),
                "name": name,
                "description": description,
                "price": price,
                "ingredients": ingredients,
                "cooking_time": cooking_time,
                "spice_level": spice_level,
                "image_url": image_url,
                "available": available,
                "created_at": datetime.utcnow(),
                "rating": 0,
                "rating_count": 0
            }
            
            # Insert dish and update cook's dishes list
            result = dishes_collection.insert_one(dish)
            cook_users_collection.update_one(
                {"_id": ObjectId(cook_id)},
                {"$push": {"dishes": result.inserted_id}}
            )
            
            flash('Dish added successfully!', 'success')
            return redirect(url_for('cook_dashboard'))
        
        except Exception as e:
            flash(f'Error adding dish: {str(e)}', 'error')
            return redirect(url_for('add_dish'))
    
    return render_template('add_dish.html', cook=cook) 

@app.route('/place_order', methods=['POST'])
@login_required(role='user')
def place_order():
    try:
        data = request.get_json()
        meal_id = data.get('meal_id')
        cook_id = data.get('cook_id')
        user_id = session['user_id']
        meal_name = data.get('meal_name')
        meal_price = float(data.get('meal_price', 0))

        # Verify meal exists
        meal = dishes_collection.find_one({"_id": ObjectId(meal_id)})
        if not meal:
            return jsonify({"success": False, "message": "Meal not found."}), 404

        # Get user details
        user = users_collection.find_one({"_id": ObjectId(user_id)})
        if not user:
            return jsonify({"success": False, "message": "User not found."}), 404

        # Create order document for order_items collection
        order_data = {
            "user_id": ObjectId(user_id),
            "user_name": user.get('username', 'Anonymous'),
            "user_email": user.get('email', ''),
            "cook_id": ObjectId(cook_id),
            "meal_id": ObjectId(meal_id),
            "meal_name": meal_name,
            "meal_price": meal_price,
            "meal_image": meal.get('image_url', ''),
            "status": "pending",
            "order_date": datetime.utcnow(),
            "delivery_address": user.get('address', 'Not specified'),
            "special_requests": "",
            "payment_status": "unpaid",
            "quantity": 1
        }

        # Insert into order_items collection
        result = order_items_collection.insert_one(order_data)
        order_id = str(result.inserted_id)

        # Create notification for cook
        notification_data = {
            "cook_id": ObjectId(cook_id),
            "order_id": ObjectId(order_id),
            "message": f"New order for {meal_name} from {user.get('username', 'a customer')}",
            "is_read": False,
            "created_at": datetime.utcnow(),
            "type": "new_order"
        }
        notifications_collection.insert_one(notification_data)

        return jsonify({
            "success": True,
            "message": "Order placed successfully!",
            "order_id": order_id
        })

    except ValueError as e:
        return jsonify({"success": False, "message": "Invalid price value"}), 400
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Error placing order: {str(e)}"
        }), 500
    
@app.route('/get_notifications')
@login_required(role='cook')
def get_notifications():
    cook_id = session['user_id']
    notifications = list(db.notifications.find(
        {"cook_id": ObjectId(cook_id)},
        {"_id": 0, "message": 1, "created_at": 1}
    ).sort("created_at", -1).limit(10))

    # Mark as read (optional)
    db.notifications.update_many(
        {"cook_id": ObjectId(cook_id), "is_read": False},
        {"$set": {"is_read": True}}
    )

    return jsonify(notifications)

@app.route('/my_orders')
@login_required()
def my_orders():
    # Get the user's orders sorted by date (newest first)
    orders = list(order_items_collection.find(
        {"user_id": ObjectId(session['user_id'])},
        sort=[("order_date", -1)]
    ))
    
    # Add this code to count active orders (excluding cancelled ones)
    order_count = order_items_collection.count_documents({
        "user_id": ObjectId(session['user_id']),
        "status": {"$ne": "cancelled"}  # $ne means "not equal"
    })
    
    return render_template('my_orders.html', 
                         orders=orders, 
                         order_count=order_count)

@app.route('/cook_orders')
@login_required(role='cook')
def cook_orders():
    orders = list(order_items_collection.find(
        {"cook_id": ObjectId(session['user_id'])},
        sort=[("order_date", -1)]
    ))
    return render_template('cook_orders.html', orders=orders)

@app.route('/cancel_order', methods=['POST'])
@login_required()
def cancel_order():
    data = request.get_json()
    order_id = data.get('order_id')
    
    if not order_id:
        return jsonify({"success": False, "message": "Missing order ID"}), 400
    
    # Check if order belongs to user and is cancellable
    order = order_items_collection.find_one({
        "_id": ObjectId(order_id),
        "user_id": ObjectId(session['user_id']),
        "status": "pending"
    })
    
    if not order:
        return jsonify({"success": False, "message": "Order cannot be cancelled"}), 400
    
    # Update order status
    result = order_items_collection.update_one(
        {"_id": ObjectId(order_id)},
        {"$set": {"status": "cancelled"}}
    )
    
    if result.modified_count == 1:
        # Notify cook
        db.notifications.insert_one({
            "cook_id": order['cook_id'],
            "order_id": ObjectId(order_id),
            "message": f"Order #{str(order_id)[-6:]} for {order['meal_name']} was cancelled",
            "is_read": False,
            "created_at": datetime.utcnow(),
            "type": "order_cancelled"
        })
        return jsonify({"success": True, "message": "Order cancelled"})
    else:
        return jsonify({"success": False, "message": "Failed to cancel order"}), 400

@app.route('/confirm_delivery', methods=['POST'])
@login_required()
def confirm_delivery():
    data = request.get_json()
    order_id = data.get('order_id')
    
    if not order_id:
        return jsonify({"success": False, "message": "Missing order ID"}), 400
    
    # Check if order belongs to user and is ready
    order = order_items_collection.find_one({
        "_id": ObjectId(order_id),
        "user_id": ObjectId(session['user_id']),
        "status": "ready"
    })
    
    if not order:
        return jsonify({"success": False, "message": "Order not ready for delivery confirmation"}), 400
    
    # Update order status
    result = order_items_collection.update_one(
        {"_id": ObjectId(order_id)},
        {"$set": {"status": "delivered"}}
    )
    
    if result.modified_count == 1:
        # Notify cook
        db.notifications.insert_one({
            "cook_id": order['cook_id'],
            "order_id": ObjectId(order_id),
            "message": f"Order #{str(order_id)[-6:]} for {order['meal_name']} was delivered",
            "is_read": False,
            "created_at": datetime.utcnow(),
            "type": "order_delivered"
        })
        return jsonify({"success": True, "message": "Delivery confirmed"})
    else:
        return jsonify({"success": False, "message": "Failed to confirm delivery"}), 400

@app.route('/logout')
def logout():
    # Clear session and cookies
    session.clear()
    response = make_response(redirect(url_for('index')))
    response.set_cookie('homecook_session', '', expires=0)
    response.set_cookie('user_auth', '', expires=0)
    response.set_cookie('cook_auth', '', expires=0)
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    return response

if __name__ == '__main__':
    app.run(debug=True)