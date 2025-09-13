from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, date, timezone
import hashlib
import pickle
import numpy as np
import pandas as pd
from enum import Enum

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI(title="Hotel Booking Cancellation Prediction API")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Security
security = HTTPBearer()

# Enums
class UserRole(str, Enum):
    USER = "USER"
    ADMIN = "ADMIN"

class BookingStatus(str, Enum):
    ACTIVE = "Active"
    CANCELLED = "Cancelled" 
    COMPLETED = "Completed"

class OverBookingStatus(str, Enum):
    PENDING = "Pending"
    RESOLVED = "Resolved"
    CANCELLED = "Cancelled"

# Pydantic Models
class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    display_id: str
    role: UserRole = UserRole.USER
    email: str
    password_hash: str
    full_name: Optional[str] = None
    phone: Optional[str] = None
    city: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserCreate(BaseModel):
    display_id: str
    email: str
    password: str
    full_name: Optional[str] = None
    phone: Optional[str] = None
    city: Optional[str] = None
    role: UserRole = UserRole.USER

class UserLogin(BaseModel):
    display_id: str
    password: str

class Room(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    room_type: str
    total_rooms: int
    available_rooms: int
    price: float

class RoomCreate(BaseModel):
    room_type: str
    total_rooms: int
    available_rooms: int
    price: float

class Booking(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    room_id: str
    lead_time: Optional[int] = None
    market_segment_type: Optional[str] = None
    no_of_children: int = 0
    no_of_adults: int = 1
    arrival_date: date
    arrival_month: Optional[int] = None
    no_of_previous_cancellations: int = 0
    room_type_reserved: Optional[str] = None
    no_of_week_nights: Optional[int] = None
    no_of_weekend_nights: Optional[int] = None
    repeated_guest: int = 0
    type_of_meal_plan: Optional[str] = None
    no_of_special_requests: int = 0
    avg_price_per_room: Optional[float] = None
    booking_time: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    cancellation_prediction: Optional[float] = None
    status: BookingStatus = BookingStatus.ACTIVE

class BookingCreate(BaseModel):
    room_id: str
    lead_time: int
    market_segment_type: str
    no_of_children: int = 0
    no_of_adults: int = 1
    arrival_date: date
    arrival_month: int
    no_of_previous_cancellations: int = 0
    room_type_reserved: str
    no_of_week_nights: int
    no_of_weekend_nights: int
    repeated_guest: int = 0
    type_of_meal_plan: str
    no_of_special_requests: int = 0
    avg_price_per_room: float

class History(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    booking_id: str
    repeated_guest: int = 0
    cancellation_date: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class OverBooking(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    booking_id: str
    status: OverBookingStatus = OverBookingStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# ML Model Setup
class MLModelService:
    def __init__(self):
        self.model = None
        self.selected_features = [
            'lead_time', 'market_segment_type', 'no_of_children', 'arrival_date', 
            'no_of_adults', 'no_of_previous_cancellations', 'room_type_reserved', 
            'no_of_week_nights', 'arrival_month', 'no_of_weekend_nights', 
            'repeated_guest', 'type_of_meal_plan', 'no_of_special_requests', 
            'avg_price_per_room'
        ]
        self.load_model()
    
    def load_model(self):
        """Load the trained model or create a dummy one for demo"""
        try:
            # Try to load the actual model
            with open(ROOT_DIR / "saved_model.pkl", "rb") as f:
                self.model = pickle.load(f)
            with open(ROOT_DIR / "selected_features.pkl", "rb") as f:
                self.selected_features = pickle.load(f)
            logging.info("Loaded actual trained model")
        except FileNotFoundError:
            # Create a dummy model for demonstration
            logging.info("Creating dummy model for demonstration")
            self.create_dummy_model()
    
    def create_dummy_model(self):
        """Create a simple dummy model that mimics the real model behavior"""
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.preprocessing import LabelEncoder
        
        # Create dummy training data
        np.random.seed(42)
        n_samples = 1000
        
        # Generate dummy features
        dummy_data = {
            'lead_time': np.random.randint(0, 365, n_samples),
            'market_segment_type': np.random.choice(['Online', 'Offline', 'Corporate'], n_samples),
            'no_of_children': np.random.randint(0, 4, n_samples),
            'no_of_adults': np.random.randint(1, 5, n_samples),
            'no_of_previous_cancellations': np.random.randint(0, 5, n_samples),
            'room_type_reserved': np.random.choice(['Room_Type_1', 'Room_Type_2', 'Room_Type_3'], n_samples),
            'no_of_week_nights': np.random.randint(0, 7, n_samples),
            'arrival_month': np.random.randint(1, 13, n_samples),
            'no_of_weekend_nights': np.random.randint(0, 4, n_samples),
            'repeated_guest': np.random.choice([0, 1], n_samples),
            'type_of_meal_plan': np.random.choice(['Meal_Plan_1', 'Meal_Plan_2', 'Not_Selected'], n_samples),
            'no_of_special_requests': np.random.randint(0, 5, n_samples),
            'avg_price_per_room': np.random.uniform(50, 500, n_samples)
        }
        
        # Create target based on some logic (higher lead time and previous cancellations = higher chance of cancellation)
        y = []
        for i in range(n_samples):
            prob = 0.1  # base probability
            if dummy_data['lead_time'][i] > 100: prob += 0.3
            if dummy_data['no_of_previous_cancellations'][i] > 2: prob += 0.4
            if dummy_data['repeated_guest'][i] == 0: prob += 0.2
            y.append(1 if np.random.random() < prob else 0)
        
        # Encode categorical features
        le = LabelEncoder()
        for feature in ['market_segment_type', 'room_type_reserved', 'type_of_meal_plan']:
            dummy_data[feature] = le.fit_transform(dummy_data[feature])
        
        # Create and train dummy model
        X = pd.DataFrame(dummy_data)
        self.model = RandomForestClassifier(random_state=42)
        self.model.fit(X, y)
        
        logging.info("Dummy model created successfully")
    
    def prepare_features(self, booking_data: dict) -> pd.DataFrame:
        """Prepare features for prediction"""
        # Convert categorical features to numeric (simple mapping for demo)
        feature_data = booking_data.copy()
        
        # Map categorical features to numeric values
        market_segment_mapping = {'Online': 0, 'Offline': 1, 'Corporate': 2}
        room_type_mapping = {'Room_Type_1': 0, 'Room_Type_2': 1, 'Room_Type_3': 2, 'Standard': 0, 'Deluxe': 1, 'Suite': 2}
        meal_plan_mapping = {'Meal_Plan_1': 0, 'Meal_Plan_2': 1, 'Not_Selected': 2, 'Continental': 0, 'American': 1, 'European': 2}
        
        feature_data['market_segment_type'] = market_segment_mapping.get(feature_data.get('market_segment_type', 'Online'), 0)
        feature_data['room_type_reserved'] = room_type_mapping.get(feature_data.get('room_type_reserved', 'Standard'), 0)
        feature_data['type_of_meal_plan'] = meal_plan_mapping.get(feature_data.get('type_of_meal_plan', 'Continental'), 0)
        
        # Create DataFrame with the features in the right order
        feature_dict = {}
        for feature in self.selected_features:
            if feature == 'arrival_date':
                # Convert date to day of year
                arrival_date = feature_data.get('arrival_date')
                if isinstance(arrival_date, str):
                    arrival_date = datetime.fromisoformat(arrival_date).date()
                feature_dict[feature] = arrival_date.timetuple().tm_yday if arrival_date else 1
            else:
                feature_dict[feature] = feature_data.get(feature, 0)
        
        return pd.DataFrame([feature_dict])
    
    def predict_cancellation(self, booking_data: dict) -> Dict[str, float]:
        """Predict cancellation probability"""
        try:
            features_df = self.prepare_features(booking_data)
            
            # Get prediction and probability
            prediction = self.model.predict(features_df)[0]
            probabilities = self.model.predict_proba(features_df)[0]
            
            cancellation_probability = probabilities[1] if len(probabilities) > 1 else 0.5
            
            return {
                'will_cancel': bool(prediction),
                'cancellation_probability': float(cancellation_probability),
                'confidence': float(max(probabilities))
            }
        except Exception as e:
            logging.error(f"Prediction error: {e}")
            # Return default prediction if model fails
            return {
                'will_cancel': False,
                'cancellation_probability': 0.3,
                'confidence': 0.6
            }

# Initialize ML service
ml_service = MLModelService()

# Helper functions
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def prepare_for_mongo(data):
    """Convert Pydantic models to MongoDB-compatible format"""
    if isinstance(data, dict):
        result = {}
        for key, value in data.items():
            if isinstance(value, date):
                result[key] = value.isoformat()
            elif isinstance(value, datetime):
                result[key] = value.isoformat()
            elif isinstance(value, Enum):
                result[key] = value.value
            else:
                result[key] = value
        return result
    return data

def parse_from_mongo(item):
    """Parse MongoDB document back to Python objects"""
    if isinstance(item, dict):
        result = {}
        for key, value in item.items():
            if key.endswith('_date') and isinstance(value, str):
                try:
                    result[key] = datetime.fromisoformat(value).date()
                except:
                    result[key] = value
            elif key.endswith('_at') and isinstance(value, str):
                try:
                    result[key] = datetime.fromisoformat(value)
                except:
                    result[key] = value
            else:
                result[key] = value
        return result
    return item

# Authentication dependency
async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        user_id = credentials.credentials
        user = await db.users.find_one({"id": user_id})
        if not user:
            raise HTTPException(status_code=401, detail="Invalid authentication")
        return User(**parse_from_mongo(user))
    except Exception as e:
        raise HTTPException(status_code=401, detail="Invalid authentication")

# Initialize database with sample data
@app.on_event("startup")
async def initialize_db():
    """Initialize database with sample data"""
    # Check if admin user exists
    admin_exists = await db.users.find_one({"role": "ADMIN"})
    if not admin_exists:
        # Create admin user
        admin_user = User(
            display_id="admin",
            email="admin@hotel.com",
            password_hash=hash_password("admin123"),
            role=UserRole.ADMIN,
            full_name="Hotel Administrator"
        )
        await db.users.insert_one(prepare_for_mongo(admin_user.dict()))
        
        # Create regular user
        regular_user = User(
            display_id="user001",
            email="user@hotel.com", 
            password_hash=hash_password("user123"),
            role=UserRole.USER,
            full_name="John Doe"
        )
        await db.users.insert_one(prepare_for_mongo(regular_user.dict()))
        
        # Create sample rooms
        rooms = [
            Room(room_type="Standard", total_rooms=50, available_rooms=45, price=100.0),
            Room(room_type="Deluxe", total_rooms=30, available_rooms=28, price=150.0),
            Room(room_type="Suite", total_rooms=20, available_rooms=18, price=250.0)
        ]
        
        for room in rooms:
            await db.rooms.insert_one(prepare_for_mongo(room.dict()))
        
        logging.info("Database initialized with sample data")

# API Routes
@api_router.post("/auth/login")
async def login(user_login: UserLogin):
    """Authenticate user and return user data with token"""
    user = await db.users.find_one({
        "display_id": user_login.display_id,
        "password_hash": hash_password(user_login.password)
    })
    
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    user_obj = User(**parse_from_mongo(user))
    return {
        "token": user_obj.id,  # Using user ID as token for simplicity
        "user": user_obj,
        "role": user_obj.role
    }

@api_router.post("/auth/register")
async def register(user_create: UserCreate):
    """Register a new user"""
    # Check if user exists
    existing_user = await db.users.find_one({
        "$or": [
            {"display_id": user_create.display_id},
            {"email": user_create.email}
        ]
    })
    
    if existing_user:
        raise HTTPException(status_code=400, detail="User already exists")
    
    # Create new user
    user = User(
        **user_create.dict(exclude={"password"}),
        password_hash=hash_password(user_create.password)
    )
    
    await db.users.insert_one(prepare_for_mongo(user.dict()))
    return {"message": "User registered successfully"}

@api_router.get("/rooms", response_model=List[Room])
async def get_rooms(current_user: User = Depends(get_current_user)):
    """Get all available rooms"""
    rooms = await db.rooms.find().to_list(length=None)
    return [Room(**parse_from_mongo(room)) for room in rooms]

@api_router.post("/bookings", response_model=Booking)
async def create_booking(booking_create: BookingCreate, current_user: User = Depends(get_current_user)):
    """Create a new booking with ML prediction"""
    # Check room availability
    room = await db.rooms.find_one({"id": booking_create.room_id})
    if not room or room['available_rooms'] <= 0:
        raise HTTPException(status_code=400, detail="Room not available")
    
    # Create booking object
    booking_data = booking_create.dict()
    booking_data['user_id'] = current_user.id
    
    # Get ML prediction
    prediction_result = ml_service.predict_cancellation(booking_data)
    booking_data['cancellation_prediction'] = prediction_result['cancellation_probability']
    
    booking = Booking(**booking_data)
    
    # Save booking to database
    await db.bookings.insert_one(prepare_for_mongo(booking.dict()))
    
    # Update room availability
    await db.rooms.update_one(
        {"id": booking_create.room_id},
        {"$inc": {"available_rooms": -1}}
    )
    
    return booking

@api_router.get("/bookings", response_model=List[Booking])
async def get_bookings(current_user: User = Depends(get_current_user)):
    """Get bookings based on user role"""
    if current_user.role == UserRole.ADMIN:
        # Admin sees all bookings
        bookings = await db.bookings.find().to_list(length=None)
    else:
        # Users see only their bookings
        bookings = await db.bookings.find({"user_id": current_user.id}).to_list(length=None)
    
    return [Booking(**parse_from_mongo(booking)) for booking in bookings]

@api_router.delete("/bookings/{booking_id}")
async def cancel_booking(booking_id: str, current_user: User = Depends(get_current_user)):
    """Cancel a booking and update history"""
    # Find booking
    booking = await db.bookings.find_one({"id": booking_id})
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    
    # Check if user can cancel this booking
    if current_user.role != UserRole.ADMIN and booking['user_id'] != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to cancel this booking")
    
    # Update booking status
    await db.bookings.update_one(
        {"id": booking_id},
        {"$set": {"status": BookingStatus.CANCELLED}}
    )
    
    # Add to history
    history = History(
        user_id=booking['user_id'],
        booking_id=booking_id,
        repeated_guest=booking.get('repeated_guest', 0)
    )
    await db.history.insert_one(prepare_for_mongo(history.dict()))
    
    # Update room availability
    await db.rooms.update_one(
        {"id": booking['room_id']},
        {"$inc": {"available_rooms": 1}}
    )
    
    # Update user's cancellation count
    await db.users.update_one(
        {"id": booking['user_id']},
        {"$inc": {"cancellation_count": 1}}
    )
    
    return {"message": "Booking cancelled successfully"}

@api_router.get("/analytics/bookings")
async def get_booking_analytics(current_user: User = Depends(get_current_user)):
    """Get booking analytics for admin dashboard"""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    # Get all bookings
    bookings_raw = await db.bookings.find().to_list(length=None)
    
    # Parse bookings to remove MongoDB ObjectIds
    bookings = [parse_from_mongo(booking) for booking in bookings_raw]
    
    # Calculate analytics
    total_bookings = len(bookings)
    active_bookings = len([b for b in bookings if b.get('status') == 'Active'])
    cancelled_bookings = len([b for b in bookings if b.get('status') == 'Cancelled'])
    high_risk_bookings = len([b for b in bookings if b.get('cancellation_prediction', 0) > 0.7])
    
    # Cancellation probability distribution
    probabilities = [b.get('cancellation_prediction', 0) for b in bookings if b.get('cancellation_prediction')]
    
    # Monthly trends
    monthly_data = {}
    for booking in bookings:
        if booking.get('arrival_month'):
            month = booking['arrival_month']
            if month not in monthly_data:
                monthly_data[month] = {'total': 0, 'cancelled': 0}
            monthly_data[month]['total'] += 1
            if booking.get('status') == 'Cancelled':
                monthly_data[month]['cancelled'] += 1
    
    # Prepare recent bookings without ObjectIds
    recent_bookings = []
    for booking in bookings[-10:] if bookings else []:
        # Remove any remaining ObjectId fields and ensure JSON serializable
        clean_booking = {}
        for key, value in booking.items():
            if key != '_id':  # Skip MongoDB _id field
                clean_booking[key] = value
        recent_bookings.append(clean_booking)
    
    return {
        "summary": {
            "total_bookings": total_bookings,
            "active_bookings": active_bookings,
            "cancelled_bookings": cancelled_bookings,
            "high_risk_bookings": high_risk_bookings,
            "cancellation_rate": cancelled_bookings / total_bookings if total_bookings > 0 else 0
        },
        "probability_distribution": probabilities,
        "monthly_trends": monthly_data,
        "recent_bookings": recent_bookings
    }

@api_router.get("/")
async def root():
    return {"message": "Hotel Booking Cancellation Prediction API"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()