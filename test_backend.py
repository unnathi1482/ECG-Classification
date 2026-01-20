import requests
import os

# --- CONFIG ---
BASE_URL = "http://127.0.0.1:8000"
TEST_EMAIL = "test_doctor@hospital.com"
TEST_PASS = "securepass123"
# We need a real image to test. Let's find one from your test set.
# Adjust this path if necessary to point to a real image file on your disk
TEST_IMAGE_PATH = "ECG_Image_data/test/N/N17.png" 

def run_test():
    print("------------------------------------------------")
    print("GRAND ECG BACKEND DIAGNOSTIC TOOL")
    print("------------------------------------------------")

    # 1. SIGN UP
    print(f"\n[1] Testing Registration ({TEST_EMAIL})...")
    payload = {"fullname": "Dr. Test", "email": TEST_EMAIL, "password": TEST_PASS}
    response = requests.post(f"{BASE_URL}/signup", json=payload)
    
    if response.status_code == 201:
        print("   Registration Successful.")
    elif response.status_code == 400 and "registered" in response.text:
        print("   User already exists (That's okay).")
    else:
        print(f"   Registration Failed: {response.text}")
        return

    # 2. LOGIN
    print(f"\n[2] Testing Login...")
    login_payload = {"email": TEST_EMAIL, "password": TEST_PASS}
    response = requests.post(f"{BASE_URL}/login", json=login_payload)
    
    if response.status_code == 200:
        token = response.json().get("access_token")
        print(f"   Login Successful. Token acquired.")
        # print(f"   Token: {token[:20]}...")
    else:
        print(f"   Login Failed: {response.text}")
        return

    # 3. PREDICTION
    print(f"\n[3] Testing Hybrid AI Prediction...")
    if not os.path.exists(TEST_IMAGE_PATH):
        print(f"   Error: Test image not found at {TEST_IMAGE_PATH}")
        print("   Please check the path in the script.")
        return

    headers = {"Authorization": f"Bearer {token}"}
    files = {"file": open(TEST_IMAGE_PATH, "rb")}
    
    try:
        response = requests.post(f"{BASE_URL}/predict", headers=headers, files=files)
        if response.status_code == 200:
            result = response.json()
            print("   PREDICTION SUCCESSFUL!")
            print(f"   Model Prediction: {result['prediction']}")
            print(f"  Confidence:       {result['confidence']}")
            print(f"   Severity:         {result['severity']}")
            print("\n  BACKEND IS 100% READY FOR UI.")
        else:
            print(f"   Prediction API Failed: {response.text}")
    except Exception as e:
        print(f"   Connection Error: {e}")

if __name__ == "__main__":
    run_test()