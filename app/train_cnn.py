import tensorflow as tf
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Conv2D, MaxPooling2D, Flatten, Dense, Dropout, Input
import cv2
import numpy as np
import os

# --- CONFIGURATION ---
IMG_SIZE = 224
BATCH_SIZE = 32
EPOCHS = 10 
DATA_DIR = "../ECG_Image_data" 

# --- CUSTOM PREPROCESSING FOR TRAINING ---
def training_preprocess(img):
    """
    Applies Otsu's binarization.
    Input img from generator will be (224, 224, 1) or (224, 224, 3).
    We force it to be a clean (224, 224, 1) binary image.
    """
    # 1. Convert to uint8 for OpenCV
    img = img.astype('uint8')
    
    # 2. Handle dimensions
    # If RGB (3 channels), convert to Grayscale
    if len(img.shape) == 3 and img.shape[-1] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    # If already Grayscale (1 channel), just squeeze it to 2D for processing
    elif len(img.shape) == 3 and img.shape[-1] == 1:
        img = np.squeeze(img, axis=-1)
    
    # 3. Blur and Otsu
    # Now img is strictly 2D: (224, 224)
    blur = cv2.GaussianBlur(img, (5, 5), 0)
    _, thresh = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    
    # 4. Reshape back to (224, 224, 1) for the CNN
    thresh = np.expand_dims(thresh, axis=-1)
    
    # 5. Normalize to 0-1 range
    return thresh / 255.0

# --- DATA GENERATORS ---
print("Setting up Data Generators...")

train_datagen = ImageDataGenerator(
    preprocessing_function=training_preprocess
)

val_datagen = ImageDataGenerator(
    preprocessing_function=training_preprocess
)

# UPDATED: We explicitly set color_mode='grayscale' here
train_generator = train_datagen.flow_from_directory(
    os.path.join(DATA_DIR, 'train'),
    target_size=(IMG_SIZE, IMG_SIZE),
    batch_size=BATCH_SIZE,
    color_mode='grayscale',  # FORCE GRAYSCALE
    class_mode='categorical'
)

val_generator = val_datagen.flow_from_directory(
    os.path.join(DATA_DIR, 'test'),
    target_size=(IMG_SIZE, IMG_SIZE),
    batch_size=BATCH_SIZE,
    color_mode='grayscale',  # FORCE GRAYSCALE
    class_mode='categorical'
)

# --- MODEL ARCHITECTURE (2D CNN) ---
print("Building CNN Model...")

model = Sequential([
    # Input Layer using Input() object to avoid warnings
    Input(shape=(IMG_SIZE, IMG_SIZE, 1)),
    
    # Layer 1
    Conv2D(32, (3, 3), activation='relu'),
    MaxPooling2D(2, 2),
    
    # Layer 2
    Conv2D(64, (3, 3), activation='relu'),
    MaxPooling2D(2, 2),
    
    # Layer 3
    Conv2D(128, (3, 3), activation='relu'),
    MaxPooling2D(2, 2),
    
    # Flattening features
    Flatten(),
    
    # Intermediate Dense layer
    Dense(128, activation='relu'),
    Dropout(0.5),
    
    # Output Layer (6 classes)
    Dense(6, activation='softmax') 
])

model.compile(
    optimizer='adam',
    loss='categorical_crossentropy',
    metrics=['accuracy']
)

# --- TRAINING ---
print(f"Starting Training for {EPOCHS} epochs...")
print("Validating on Test data after every epoch.")

history = model.fit(
    train_generator,
    validation_data=val_generator,
    epochs=EPOCHS
)

# --- SAVE MODEL ---
if not os.path.exists("../ml_models"):
    os.makedirs("../ml_models")

model.save("../ml_models/cnn_base_model.h5")
print("Training Complete. Model saved as 'cnn_base_model.h5'")