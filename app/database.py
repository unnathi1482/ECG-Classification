import motor.motor_asyncio
import os
from dotenv import load_dotenv

load_dotenv()
MONGO_URI = os.getenv("MONGO_URI")

if not MONGO_URI:
    MONGO_URI = "mongodb://localhost:27017" # Fallback

client = motor.motor_asyncio.AsyncIOMotorClient(MONGO_URI)
database = client.HeartDiseaseDB

# EXPORT THESE VARIABLES EXPLICITLY
users_collection = database.get_collection("users")
predictions_collection = database.get_collection("predictions")