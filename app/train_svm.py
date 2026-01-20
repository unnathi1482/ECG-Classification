import numpy as np
import os
import cv2
import tensorflow as tf
from tensorflow.keras.models import load_model, Model
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from sklearn.svm import SVC
from sklearn.decomposition import PCA
from sklearn.metrics import classification_report, accuracy_score
import joblib

# --- CONFIGURATION ---
IMG_SIZE = 224
BATCH_SIZE = 32
DATA_DIR = "../ECG_Image_data"
MODEL_PATH = "../ml_models/cnn_base_model.h5"
SVM_PATH = "../ml_models/svm_model.pkl"
PCA_PATH = "../ml_models/pca_model.pkl" # NEW: We need to save the PCA reducers

# --- REUSING PREPROCESSING ---
def training_preprocess(img):
    img = img.astype('uint8')
    if len(img.shape) == 3 and img.shape[-1] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    elif len(img.shape) == 3 and img.shape[-1] == 1:
        img = np.squeeze(img, axis=-1)
    
    blur = cv2.GaussianBlur(img, (5, 5), 0)
    _, thresh = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    thresh = np.expand_dims(thresh, axis=-1)
    return thresh / 255.0

# --- 1. LOAD DATA ---
print("Setting up Data Generators...")
datagen = ImageDataGenerator(preprocessing_function=training_preprocess)

train_generator = datagen.flow_from_directory(
    os.path.join(DATA_DIR, 'train'),
    target_size=(IMG_SIZE, IMG_SIZE),
    batch_size=BATCH_SIZE,
    color_mode='grayscale',
    class_mode='categorical',
    shuffle=False 
)

test_generator = datagen.flow_from_directory(
    os.path.join(DATA_DIR, 'test'),
    target_size=(IMG_SIZE, IMG_SIZE),
    batch_size=BATCH_SIZE,
    color_mode='grayscale',
    class_mode='categorical',
    shuffle=False
)

# --- 2. EXTRACT FEATURES ---
print(f"Loading CNN model from {MODEL_PATH}...")
full_cnn = load_model(MODEL_PATH)
feature_extractor = Model(inputs=full_cnn.inputs, outputs=full_cnn.get_layer("flatten").output)

print("Extracting features (Vision Only)...")
X_train_features = feature_extractor.predict(train_generator, verbose=1)
y_train_labels = train_generator.classes

X_test_features = feature_extractor.predict(test_generator, verbose=1)
y_test_labels = test_generator.classes

print(f"Raw Features Shape: {X_train_features.shape}") # Likely (1110, 86528)

# --- 3. PCA DIMENSIONALITY REDUCTION (The Fix) ---
print("Applying PCA to reduce dimensions (Compressing 86k -> ~100 features)...")
# We keep 95% of the variance/information, discarding noise
pca = PCA(n_components=0.95, random_state=42) 

X_train_pca = pca.fit_transform(X_train_features)
X_test_pca = pca.transform(X_test_features)

print(f"New Compressed Features Shape: {X_train_pca.shape}")

# --- 4. TRAIN SVM ---
print("Training SVM Classifier on compressed data...")
svm_model = SVC(kernel='rbf', C=1.0, probability=True) 
svm_model.fit(X_train_pca, y_train_labels)

print("SVM Training Done.")

# --- 5. EVALUATE ---
print("Evaluating...")
svm_predictions = svm_model.predict(X_test_pca)
accuracy = accuracy_score(y_test_labels, svm_predictions)

print(f"---------------------------------------")
print(f"HYBRID CNN-SVM ACCURACY: {accuracy * 100:.2f}%")
print(f"---------------------------------------")

# --- 6. SAVE MODELS ---
joblib.dump(svm_model, SVM_PATH)
joblib.dump(pca, PCA_PATH)
print(f"Saved SVM to {SVM_PATH}")
print(f"Saved PCA to {PCA_PATH}")