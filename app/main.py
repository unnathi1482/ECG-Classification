import os

# IMPORTANT: set these BEFORE importing tensorflow/keras
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

from io import BytesIO
from datetime import datetime, timedelta, timezone
from typing import Optional, List

import numpy as np
import cv2
import joblib

from bson import ObjectId

from fastapi import FastAPI, File, UploadFile, Depends, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse, FileResponse

from tensorflow.keras.models import load_model, Model

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

from app.database import users_collection, predictions_collection
from app.models import UserSignUp, UserLogin
from app.auth import auth_handler


app = FastAPI(title="Hybrid ECG Classification System")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")


# ---------- AI GLOBALS ----------
cnn_feature_extractor = None
pca_model = None
svm_model = None

CLASSES = [
    "Fusion Beat (F)",
    "Myocardial Infarction (M)",
    "Normal (N)",
    "Unknown Beat (Q)",
    "Supraventricular (S)",
    "Ventricular Ectopic (V)",
]


# ---------- TIME HELPERS ----------
def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_utc_iso(dt: datetime) -> str:
    if dt is None:
        dt = utc_now()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(timezone.utc)
    return dt.isoformat().replace("+00:00", "Z")


def format_dt(dt: datetime) -> str:
    if dt is None:
        dt = utc_now()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(timezone.utc)
    return dt.strftime("%b %d, %Y %I:%M %p")


# ---------- INFERENCE HELPERS ----------
def severity_from_prediction(prediction: str) -> str:
    if "Normal" in prediction:
        return "Healthy"
    if ("Infarction" in prediction) or ("Ventricular Ectopic" in prediction):
        return "High Risk"
    return "Low Risk"


def build_suggestions(prediction: str, severity: str) -> List[str]:
    base_disclaimer = "This tool is not a medical diagnosis. Use it as a screening aid only."

    if severity == "High Risk":
        if "Myocardial Infarction" in prediction:
            return [
                "High-risk pattern detected. If you have chest pain, shortness of breath, sweating, nausea, or fainting: seek emergency care immediately.",
                "Even if you feel okay, arrange urgent medical evaluation as soon as possible.",
                "Avoid strenuous activity until a clinician has reviewed your ECG.",
                base_disclaimer,
            ]
        if "Ventricular Ectopic" in prediction:
            return [
                "High-risk pattern detected. If you feel faint, have chest pain, or severe palpitations: seek urgent medical attention.",
                "Arrange a prompt clinician review; a Holter monitor or repeat ECG may be required.",
                "Reduce triggers that may worsen palpitations (caffeine, nicotine, stimulants) and prioritize rest.",
                base_disclaimer,
            ]
        return [
            "High-risk pattern detected. If you have concerning symptoms (chest pain, fainting, severe shortness of breath): seek urgent medical attention.",
            "Schedule a prompt review with a clinician/cardiologist for confirmation and guidance.",
            base_disclaimer,
        ]

    if severity == "Low Risk":
        if "Supraventricular" in prediction or "Fusion Beat" in prediction:
            return [
                "A non-normal rhythm pattern was detected. Many causes are benign, but follow-up is recommended.",
                "If you notice frequent palpitations, dizziness, or shortness of breath, book a clinician appointment.",
                "Consider keeping a symptom log (time, trigger, duration) to share with your doctor.",
                base_disclaimer,
            ]
        if "Unknown Beat" in prediction:
            return [
                "The model detected an unclear pattern. Consider uploading a clearer image or repeating the ECG.",
                "If you have symptoms, consult a clinician for confirmation testing.",
                base_disclaimer,
            ]
        return [
            "A low-risk abnormal pattern was detected. Consider a follow-up ECG or clinician review for confirmation.",
            "Seek care sooner if symptoms occur (chest pain, dizziness, fainting, severe palpitations).",
            base_disclaimer,
        ]

    return [
        "Your result appears normal. Maintain healthy habits: balanced diet, movement, hydration, and good sleep.",
        "If you experience symptoms (chest pain, dizziness, fainting), consult a clinician even with a normal result.",
        "Consider routine checkups based on your doctor’s recommendations.",
        base_disclaimer,
    ]


def build_summary(prediction: str, confidence: float, severity: str) -> str:
    if severity == "High Risk":
        return (
            f"The AI model flagged a high-risk pattern: '{prediction}' "
            f"with {confidence:.2f}% confidence. This may require urgent clinical evaluation."
        )
    if severity == "Low Risk":
        return (
            f"The AI model detected a possible abnormal rhythm: '{prediction}' "
            f"with {confidence:.2f}% confidence. Consider follow-up for confirmation."
        )
    return (
        f"The AI model predicted '{prediction}' with {confidence:.2f}% confidence. "
        f"This appears consistent with a normal/healthy pattern."
    )


def serialize_prediction(doc: dict) -> dict:
    ts = doc.get("timestamp") or doc.get("created_at") or utc_now()
    return {
        "id": str(doc["_id"]),
        "filename": doc.get("filename", ""),
        "prediction": doc.get("prediction", ""),
        "confidence": float(doc.get("confidence", 0.0)),
        "severity": doc.get("severity", ""),
        "summary": doc.get("summary", ""),
        "suggestions": doc.get("suggestions", []),
        "date": format_dt(ts),
        "timestamp": to_utc_iso(ts),
        "meta": doc.get("meta", {}),
    }


# ---------- STARTUP ----------
@app.on_event("startup")
async def load_ai_models():
    global cnn_feature_extractor, pca_model, svm_model
    print(" [SYSTEM] Loading Hybrid AI Core...")

    try:
        # Load CNN without compile state (saves memory)
        full_cnn = load_model("ml_models/cnn_base_model.h5", compile=False)
        cnn_feature_extractor = Model(
            inputs=full_cnn.inputs,
            outputs=full_cnn.get_layer("flatten").output
        )
        full_cnn = None
        print("   [OK] CNN Vision Module Loaded.")

        # PCA is large: keep memory-mapped
        pca_model = joblib.load("ml_models/pca_model.pkl", mmap_mode="r")
        print("   [OK] PCA Noise Filter Loaded.")

        # SVM is small: DO NOT mmap (prevents read-only buffer crash in predict_proba)
        svm_model = joblib.load("ml_models/svm_model.pkl")
        print("   [OK] SVM Classifier Loaded.")

        print(" [SYSTEM] System Operational.")
    except Exception as e:
        print(f" [ERROR] Failed to load models: {e}")


# ---------- ROOT ----------
@app.get("/")
async def root():
    index_path = os.path.join("static", "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Backend is running. UI not found (static/index.html missing)."}


# ---------- AUTH ----------
@app.post("/signup", status_code=201)
async def signup(user: UserSignUp):
    existing_user = await users_collection.find_one({"email": user.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    hashed_password = auth_handler.get_password_hash(user.password)
    user_doc = {
        "fullname": user.fullname,
        "email": user.email,
        "password": hashed_password,
        "created_at": utc_now(),
    }
    await users_collection.insert_one(user_doc)
    return {"message": "Account created successfully"}


@app.post("/login")
async def login(user: UserLogin):
    user_doc = await users_collection.find_one({"email": user.email})
    if not user_doc or not auth_handler.verify_password(user.password, user_doc["password"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = auth_handler.create_access_token({"sub": user.email})
    return {"access_token": token, "token_type": "bearer", "username": user_doc["fullname"], "email": user_doc["email"]}


@app.get("/me")
async def me(user_email: str = Depends(auth_handler.decode_token)):
    user_doc = await users_collection.find_one({"email": user_email}, {"password": 0})
    if not user_doc:
        raise HTTPException(status_code=404, detail="User not found")
    return {"fullname": user_doc.get("fullname", ""), "email": user_doc.get("email", ""), "created_at": user_doc.get("created_at")}


# ---------- PREDICTION ----------
@app.post("/predict")
async def predict_ecg(
    file: UploadFile = File(...),
    patient_age: Optional[int] = Form(None),
    ecg_type: Optional[str] = Form(None),
    user_email: str = Depends(auth_handler.decode_token),
):
    if cnn_feature_extractor is None or pca_model is None or svm_model is None:
        raise HTTPException(status_code=503, detail="AI models not loaded")

    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise HTTPException(status_code=400, detail="Invalid image file")

    blur = cv2.GaussianBlur(img, (5, 5), 0)
    _, thresh = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    img_resized = cv2.resize(thresh, (224, 224))
    img_normalized = img_resized / 255.0
    img_final = np.expand_dims(img_normalized, axis=-1)
    img_final = np.expand_dims(img_final, axis=0)

    features = cnn_feature_extractor.predict(img_final, verbose=0)
    features_pca = pca_model.transform(features)

    # IMPORTANT: make X writable/contiguous for libsvm predict_proba
    features_pca = np.ascontiguousarray(features_pca, dtype=np.float64)

    prediction_index = int(svm_model.predict(features_pca)[0])

    confidence_scores = svm_model.predict_proba(features_pca)[0]
    confidence = float(np.max(confidence_scores) * 100.0)

    result_class = CLASSES[prediction_index]
    severity = severity_from_prediction(result_class)
    suggestions = build_suggestions(result_class, severity)
    summary = build_summary(result_class, confidence, severity)

    record = {
        "user_email": user_email,
        "filename": file.filename,
        "prediction": result_class,
        "confidence": confidence,
        "severity": severity,
        "suggestions": suggestions,
        "summary": summary,
        "meta": {"patient_age": patient_age, "ecg_type": ecg_type},
        "timestamp": utc_now(),
    }
    insert_res = await predictions_collection.insert_one(record)

    return {
        "id": str(insert_res.inserted_id),
        "prediction": result_class,
        "confidence": confidence,
        "severity": severity,
        "suggestions": suggestions,
        "summary": summary,
        "date": format_dt(record["timestamp"]),
        "timestamp": to_utc_iso(record["timestamp"]),
        "filename": file.filename,
    }


# ---------- DASHBOARD ----------
@app.get("/dashboard-stats")
async def dashboard_stats(user_email: str = Depends(auth_handler.decode_token)):
    total = await predictions_collection.count_documents({"user_email": user_email})

    last_doc = await predictions_collection.find_one(
        {"user_email": user_email},
        sort=[("timestamp", -1)],
    )

    if not last_doc:
        return {
            "total": 0,
            "last_result": "--",
            "last_time": "--",
            "last_time_iso": None,
            "next_text": "No data yet",
            "next_date": "--",
            "next_date_iso": None,
            "activity": [],
        }

    last_ts = last_doc.get("timestamp") or utc_now()
    if last_ts.tzinfo is None:
        last_ts = last_ts.replace(tzinfo=timezone.utc)

    next_check = last_ts + timedelta(days=27)

    activity_cursor = (
        predictions_collection.find({"user_email": user_email})
        .sort("timestamp", -1)
        .limit(6)
    )
    activity_docs = await activity_cursor.to_list(length=6)

    activity = []
    for d in activity_docs:
        ts = d.get("timestamp") or utc_now()
        activity.append({"condition": d.get("prediction", ""), "date": format_dt(ts), "timestamp": to_utc_iso(ts)})

    return {
        "total": total,
        "last_result": last_doc.get("prediction", "--"),
        "last_time": format_dt(last_ts),
        "last_time_iso": to_utc_iso(last_ts),
        "next_text": "Suggested follow-up",
        "next_date": format_dt(next_check),
        "next_date_iso": to_utc_iso(next_check),
        "activity": activity,
    }


# ---------- REPORTS ----------
@app.get("/reports")
async def get_reports(user_email: str = Depends(auth_handler.decode_token)):
    cursor = (
        predictions_collection.find({"user_email": user_email})
        .sort("timestamp", -1)
        .limit(200)
    )
    docs = await cursor.to_list(length=200)
    return [serialize_prediction(d) for d in docs]


@app.get("/reports/{report_id}")
async def get_report(report_id: str, user_email: str = Depends(auth_handler.decode_token)):
    try:
        oid = ObjectId(report_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid report id")

    doc = await predictions_collection.find_one({"_id": oid, "user_email": user_email})
    if not doc:
        raise HTTPException(status_code=404, detail="Report not found")

    return serialize_prediction(doc)


@app.get("/reports/{report_id}/download")
async def download_report_pdf(report_id: str, token: str):
    user_email = auth_handler.decode_token_raw(token)

    try:
        oid = ObjectId(report_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid report id")

    doc = await predictions_collection.find_one({"_id": oid, "user_email": user_email})
    if not doc:
        raise HTTPException(status_code=404, detail="Report not found")

    rep = serialize_prediction(doc)

    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

    y = height - 60
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, "HeartCare — ECG Analysis Report")
    y -= 28

    c.setFont("Helvetica", 11)
    c.drawString(50, y, f"Filename: {rep['filename']}")
    y -= 16
    c.drawString(50, y, f"Date: {rep['date']}")
    y -= 16
    c.drawString(50, y, f"Prediction: {rep['prediction']}")
    y -= 16
    c.drawString(50, y, f"Confidence: {rep['confidence']:.2f}%")
    y -= 16
    c.drawString(50, y, f"Severity: {rep['severity']}")
    y -= 22

    summary = rep.get("summary", "")
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Summary")
    y -= 16
    c.setFont("Helvetica", 11)
    for line in (summary[i:i + 95] for i in range(0, len(summary), 95)):
        c.drawString(50, y, line)
        y -= 14
        if y < 80:
            c.showPage()
            y = height - 60

    y -= 10
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Suggestions")
    y -= 16
    c.setFont("Helvetica", 11)
    for s in rep.get("suggestions", []):
        bullet = f"• {s}"
        for line in (bullet[i:i + 95] for i in range(0, len(bullet), 95)):
            c.drawString(50, y, line)
            y -= 14
            if y < 80:
                c.showPage()
                y = height - 60

    y -= 10
    c.setFont("Helvetica-Oblique", 9)
    c.drawString(50, y, "Disclaimer: This analysis is not a medical diagnosis. Consult a clinician.")

    c.showPage()
    c.save()
    buffer.seek(0)

    headers = {"Content-Disposition": f"attachment; filename=ecg_report_{report_id}.pdf"}
    return StreamingResponse(buffer, media_type="application/pdf", headers=headers)