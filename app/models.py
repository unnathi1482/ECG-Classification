from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime

# --- USER MODELS ---
class UserSignUp(BaseModel):
    fullname: str = Field(..., min_length=2)
    email: EmailStr
    password: str = Field(..., min_length=6)

class UserLogin(BaseModel):
    email: EmailStr
    password: str

# --- PREDICTION MODELS ---
class PredictionResponse(BaseModel):
    filename: str
    prediction: str          
    confidence: float        
    severity: str            
    created_at: datetime

# --- MONGODB HELPER ---
class UserSchema(BaseModel):
    id: str
    fullname: str
    email: EmailStr
    class Config:
        from_attributes = True # Fixed for Pydantic V2