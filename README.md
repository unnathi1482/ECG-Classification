# Hybrid ECG Classification

**CNN Feature Extractor + PCA + SVM**

## Overview
End-to-end ECG image classification system built with FastAPI, JWT authentication, and MongoDB persistence. The inference pipeline combines a CNN feature extractor, PCA for dimensionality reduction, and an SVM classifier. Per-user prediction results (label, confidence, severity, summary, suggestions, timestamp, file metadata) are stored in MongoDB with endpoints for history and PDF export.

## Model Classes
| Code | Description |
| --- | --- |
| F | Fusion Beat |
| M | Myocardial Infarction |
| N | Normal |
| Q | Unknown Beat |
| S | Supraventricular |
| V | Ventricular Ectopic |

## Inference Workflow
1. User authenticates (JWT token issued).
2. User uploads an ECG image to the prediction endpoint.
3. Image preprocessing:
   - Grayscale conversion
   - Gaussian blur
   - Otsu thresholding (grid/background suppression)
   - Resize to 224x224
   - Normalize to [0, 1]
4. CNN extracts features from the processed image.
5. PCA compresses extracted features.
6. SVM predicts the class and probability distribution (confidence).
7. Application assigns a severity label and generates a summary and suggestion list.
8. Prediction is stored in MongoDB and returned to the client.

## API Endpoints (High Level)
- POST /signup — Creates a user account (password is hashed).
- POST /login — Authenticates a user and returns a JWT access token.
- POST /predict — Protected; accepts an ECG image, returns prediction results, and stores them in MongoDB.
- GET /dashboard-stats — Protected; returns user-level statistics and recent activity.
- GET /reports — Protected; returns the user report history.
- GET /reports/{id} — Protected; returns a single stored report.
- GET /reports/{id}/download?token=... — Returns a PDF export of a report.

## Data Storage (MongoDB)
Collections:
- users: fullname, email, hashed password, creation timestamp.
- predictions: user_email, filename, prediction, confidence, severity, summary, suggestions, timestamp, optional metadata.

ECG images are not stored; only prediction metadata is persisted.

## Local Setup

### Requirements
- Python 3.10+ recommended
- MongoDB (local or MongoDB Atlas)

### Environment Variables
Create a `.env` file (do not commit it):

```env
MONGO_URI=mongodb://localhost:27017
SECRET_KEY=change-me-to-a-long-random-string
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Run the Application

```bash
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/ (serves static/index.html if present).

## Model Artifacts
Required in ml_models/ for inference:
- cnn_base_model.h5
- pca_model.pkl
- svm_model.pkl

Artifacts are typically not committed to Git due to size. For deployment, download them during the build step (for example, from Releases or cloud storage) into ml_models/.

## Training (Optional)
- train_cnn.py trains a CNN on preprocessed ECG images.
- train_svm.py extracts CNN features, applies PCA, and trains an SVM classifier.

The dataset directory is intentionally excluded from version control.

## Security Notes
- Passwords are hashed using bcrypt via passlib.
- Protected endpoints require the Authorization: Bearer <token> header.
- Do not commit .env or any credentials.

## Render Deployment Notes (Checklist)
- Set environment variables:
  - MONGO_URI
  - SECRET_KEY
- Start command:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```