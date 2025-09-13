#!/usr/bin/env python3
"""
Backend API Testing for Hotel Booking Cancellation Prediction System
Tests all backend endpoints in priority order as specified in the review request.
"""

import requests
import json
from datetime import datetime, date
import sys
import os

# Get backend URL from frontend .env file
def get_backend_url():
    try:
        with open('/app/frontend/.env', 'r') as f:
            for line in f:
                if line.startswith('REACT_APP_BACKEND_URL='):
                    return line.split('=')[1].strip()
    except:
        pass
    return "https://hotelprediction.preview.emergentagent.com"

BASE_URL = get_backend_url() + "/api"
print(f"Testing backend at: {BASE_URL}")

# Test data
ADMIN_CREDENTIALS = {"display_id": "admin", "password": "admin123"}
USER_CREDENTIALS = {"display_id": "user001", "password": "user123"}

# Global variables to store tokens and data
admin_token = None
user_token = None
room_data = []
booking_id = None

def test_authentication():
    """Test authentication endpoints with demo credentials"""
    global admin_token, user_token
    
    print("\n=== TESTING AUTHENTICATION API ===")
    
    # Test admin login
    print("1. Testing admin login (admin/admin123)...")
    try:
        response = requests.post(f"{BASE_URL}/auth/login", json=ADMIN_CREDENTIALS)
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            admin_token = data.get('token')
            print(f"   ✅ Admin login successful")
            print(f"   Token: {admin_token[:20]}...")
            print(f"   Role: {data.get('role')}")
            print(f"   User: {data.get('user', {}).get('full_name')}")
        else:
            print(f"   ❌ Admin login failed: {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ Admin login error: {e}")
        return False
    
    # Test user login
    print("\n2. Testing user login (user001/user123)...")
    try:
        response = requests.post(f"{BASE_URL}/auth/login", json=USER_CREDENTIALS)
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            user_token = data.get('token')
            print(f"   ✅ User login successful")
            print(f"   Token: {user_token[:20]}...")
            print(f"   Role: {data.get('role')}")
            print(f"   User: {data.get('user', {}).get('full_name')}")
        else:
            print(f"   ❌ User login failed: {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ User login error: {e}")
        return False
    
    # Test invalid credentials
    print("\n3. Testing invalid credentials...")
    try:
        response = requests.post(f"{BASE_URL}/auth/login", json={"display_id": "invalid", "password": "wrong"})
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 401:
            print(f"   ✅ Invalid credentials properly rejected")
        else:
            print(f"   ❌ Invalid credentials should return 401, got {response.status_code}")
    except Exception as e:
        print(f"   ❌ Invalid credentials test error: {e}")
    
    return admin_token is not None and user_token is not None

def test_room_management():
    """Test room management API endpoints"""
    global room_data
    
    print("\n=== TESTING ROOM MANAGEMENT API ===")
    
    if not user_token:
        print("❌ Cannot test rooms - no user token available")
        return False
    
    print("1. Testing get rooms endpoint...")
    try:
        headers = {"Authorization": f"Bearer {user_token}"}
        response = requests.get(f"{BASE_URL}/rooms", headers=headers)
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            room_data = response.json()
            print(f"   ✅ Rooms retrieved successfully")
            print(f"   Total rooms: {len(room_data)}")
            
            for room in room_data:
                print(f"   - {room.get('room_type')}: {room.get('available_rooms')}/{room.get('total_rooms')} available, ${room.get('price')}")
            
            # Verify data structure
            if room_data and all(key in room_data[0] for key in ['id', 'room_type', 'total_rooms', 'available_rooms', 'price']):
                print(f"   ✅ Room data structure is correct")
                return True
            else:
                print(f"   ❌ Room data structure is incomplete")
                return False
        else:
            print(f"   ❌ Get rooms failed: {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ Get rooms error: {e}")
        return False

def test_booking_creation():
    """Test booking creation with ML prediction integration"""
    global booking_id
    
    print("\n=== TESTING BOOKING CREATION API ===")
    
    if not user_token or not room_data:
        print("❌ Cannot test booking creation - missing prerequisites")
        return False
    
    # Use first available room
    available_room = None
    for room in room_data:
        if room.get('available_rooms', 0) > 0:
            available_room = room
            break
    
    if not available_room:
        print("❌ No available rooms for booking test")
        return False
    
    print(f"1. Testing booking creation for {available_room['room_type']} room...")
    
    # Create realistic booking data
    booking_data = {
        "room_id": available_room['id'],
        "lead_time": 30,
        "market_segment_type": "Online",
        "no_of_children": 0,
        "no_of_adults": 2,
        "arrival_date": "2024-02-15",
        "arrival_month": 2,
        "no_of_previous_cancellations": 0,
        "room_type_reserved": available_room['room_type'],
        "no_of_week_nights": 3,
        "no_of_weekend_nights": 2,
        "repeated_guest": 0,
        "type_of_meal_plan": "Continental",
        "no_of_special_requests": 1,
        "avg_price_per_room": available_room['price']
    }
    
    try:
        headers = {"Authorization": f"Bearer {user_token}"}
        response = requests.post(f"{BASE_URL}/bookings", json=booking_data, headers=headers)
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            booking_response = response.json()
            booking_id = booking_response.get('id')
            cancellation_prediction = booking_response.get('cancellation_prediction')
            
            print(f"   ✅ Booking created successfully")
            print(f"   Booking ID: {booking_id}")
            print(f"   ML Prediction: {cancellation_prediction}")
            
            # Verify ML prediction is in valid range (0-1)
            if cancellation_prediction is not None and 0 <= cancellation_prediction <= 1:
                print(f"   ✅ ML prediction is in valid range (0-1)")
            else:
                print(f"   ❌ ML prediction is invalid: {cancellation_prediction}")
                return False
            
            # Verify room availability decreased
            print("\n2. Verifying room availability decreased...")
            response = requests.get(f"{BASE_URL}/rooms", headers=headers)
            if response.status_code == 200:
                updated_rooms = response.json()
                updated_room = next((r for r in updated_rooms if r['id'] == available_room['id']), None)
                
                if updated_room and updated_room['available_rooms'] == available_room['available_rooms'] - 1:
                    print(f"   ✅ Room availability correctly decreased from {available_room['available_rooms']} to {updated_room['available_rooms']}")
                else:
                    print(f"   ❌ Room availability not updated correctly")
                    return False
            
            return True
        else:
            print(f"   ❌ Booking creation failed: {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ Booking creation error: {e}")
        return False

def test_analytics_api():
    """Test admin dashboard analytics endpoint"""
    print("\n=== TESTING ANALYTICS API ===")
    
    if not admin_token:
        print("❌ Cannot test analytics - no admin token available")
        return False
    
    print("1. Testing analytics endpoint (admin access)...")
    try:
        headers = {"Authorization": f"Bearer {admin_token}"}
        response = requests.get(f"{BASE_URL}/analytics/bookings", headers=headers)
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            analytics_data = response.json()
            print(f"   ✅ Analytics data retrieved successfully")
            
            # Verify data structure
            required_keys = ['summary', 'probability_distribution', 'monthly_trends', 'recent_bookings']
            if all(key in analytics_data for key in required_keys):
                print(f"   ✅ Analytics data structure is complete")
                
                summary = analytics_data['summary']
                print(f"   Summary:")
                print(f"   - Total bookings: {summary.get('total_bookings')}")
                print(f"   - Active bookings: {summary.get('active_bookings')}")
                print(f"   - Cancelled bookings: {summary.get('cancelled_bookings')}")
                print(f"   - High risk bookings: {summary.get('high_risk_bookings')}")
                print(f"   - Cancellation rate: {summary.get('cancellation_rate', 0):.2%}")
                
                return True
            else:
                print(f"   ❌ Analytics data structure is incomplete")
                print(f"   Missing keys: {set(required_keys) - set(analytics_data.keys())}")
                return False
        else:
            print(f"   ❌ Analytics request failed: {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ Analytics request error: {e}")
        return False
    
    # Test non-admin access
    print("\n2. Testing analytics with user token (should fail)...")
    try:
        headers = {"Authorization": f"Bearer {user_token}"}
        response = requests.get(f"{BASE_URL}/analytics/bookings", headers=headers)
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 403:
            print(f"   ✅ Non-admin access properly denied")
        else:
            print(f"   ❌ Non-admin access should return 403, got {response.status_code}")
    except Exception as e:
        print(f"   ❌ Non-admin access test error: {e}")

def test_booking_cancellation():
    """Test booking cancellation workflow"""
    print("\n=== TESTING BOOKING CANCELLATION API ===")
    
    if not user_token or not booking_id:
        print("❌ Cannot test cancellation - missing prerequisites")
        return False
    
    # First, get current room availability
    print("1. Getting current room availability...")
    try:
        headers = {"Authorization": f"Bearer {user_token}"}
        response = requests.get(f"{BASE_URL}/rooms", headers=headers)
        
        if response.status_code == 200:
            rooms_before = response.json()
            print(f"   ✅ Current room data retrieved")
        else:
            print(f"   ❌ Failed to get room data: {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ Room data error: {e}")
        return False
    
    # Cancel the booking
    print(f"\n2. Cancelling booking {booking_id}...")
    try:
        headers = {"Authorization": f"Bearer {user_token}"}
        response = requests.delete(f"{BASE_URL}/bookings/{booking_id}", headers=headers)
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            print(f"   ✅ Booking cancelled successfully")
            
            # Verify room availability increased
            print("\n3. Verifying room availability increased...")
            response = requests.get(f"{BASE_URL}/rooms", headers=headers)
            
            if response.status_code == 200:
                rooms_after = response.json()
                
                # Find the room that was booked
                room_before = None
                room_after = None
                
                for room in room_data:  # Original room data
                    if room['id'] in [r['id'] for r in rooms_before]:
                        room_before = next(r for r in rooms_before if r['id'] == room['id'])
                        room_after = next(r for r in rooms_after if r['id'] == room['id'])
                        
                        if room_after['available_rooms'] == room_before['available_rooms'] + 1:
                            print(f"   ✅ Room availability correctly increased from {room_before['available_rooms']} to {room_after['available_rooms']}")
                            return True
                
                print(f"   ❌ Room availability not updated correctly after cancellation")
                return False
            else:
                print(f"   ❌ Failed to verify room availability: {response.text}")
                return False
        else:
            print(f"   ❌ Booking cancellation failed: {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ Booking cancellation error: {e}")
        return False

def test_role_based_access():
    """Test role-based access control"""
    print("\n=== TESTING ROLE-BASED ACCESS CONTROL ===")
    
    if not admin_token or not user_token:
        print("❌ Cannot test role-based access - missing tokens")
        return False
    
    print("1. Testing user access to bookings...")
    try:
        headers = {"Authorization": f"Bearer {user_token}"}
        response = requests.get(f"{BASE_URL}/bookings", headers=headers)
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            user_bookings = response.json()
            print(f"   ✅ User can access their bookings ({len(user_bookings)} bookings)")
        else:
            print(f"   ❌ User cannot access bookings: {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ User bookings error: {e}")
        return False
    
    print("\n2. Testing admin access to all bookings...")
    try:
        headers = {"Authorization": f"Bearer {admin_token}"}
        response = requests.get(f"{BASE_URL}/bookings", headers=headers)
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            admin_bookings = response.json()
            print(f"   ✅ Admin can access all bookings ({len(admin_bookings)} bookings)")
            return True
        else:
            print(f"   ❌ Admin cannot access bookings: {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ Admin bookings error: {e}")
        return False

def main():
    """Run all backend tests in priority order"""
    print("🏨 HOTEL BOOKING CANCELLATION PREDICTION SYSTEM - BACKEND API TESTS")
    print("=" * 80)
    
    test_results = {}
    
    # Test in priority order as specified in review request
    test_results['authentication'] = test_authentication()
    test_results['room_management'] = test_room_management()
    test_results['booking_creation'] = test_booking_creation()
    test_results['analytics'] = test_analytics_api()
    test_results['booking_cancellation'] = test_booking_cancellation()
    test_results['role_based_access'] = test_role_based_access()
    
    # Summary
    print("\n" + "=" * 80)
    print("🔍 TEST RESULTS SUMMARY")
    print("=" * 80)
    
    passed = 0
    total = len(test_results)
    
    for test_name, result in test_results.items():
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{test_name.replace('_', ' ').title()}: {status}")
        if result:
            passed += 1
    
    print(f"\nOverall: {passed}/{total} tests passed ({passed/total*100:.1f}%)")
    
    if passed == total:
        print("🎉 All backend tests passed! System is working correctly.")
        return True
    else:
        print("⚠️  Some tests failed. Please check the detailed output above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)