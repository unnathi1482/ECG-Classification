import cv2
import numpy as np
import tensorflow as tf

# Standard size for Transfer Learning models (like VGG/ResNet)
IMG_SIZE = 224

def preprocess_ecg(image_path):
    """
    1. Loads the image in Grayscale.
    2. Blurs it slightly to remove sensor noise.
    3. Applies Otsu's Thresholding to remove the grid lines.
    4. Resizes to 224x224.
    5. Normalizes pixel values to 0-1 range.
    """
    # 1. Read the image in grayscale (Color is not useful for heartbeat shapes)
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    
    if img is None:
        raise ValueError(f"Could not load image at {image_path}")

    # 2. Apply Gaussian Blur
    # This smooths out 'speckles' or sensor noise so Otsu works better
    blur = cv2.GaussianBlur(img, (5, 5), 0)

    # 3. Apply Otsu's Binarization
    # This math automatically finds the best brightness to separate the Heartbeat (foreground)
    # from the Grid Paper (background).
    _, thresh = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # 4. Resize to match the AI input size
    img_resized = cv2.resize(thresh, (IMG_SIZE, IMG_SIZE))

    # 5. Normalize pixel values (0 to 1 range is faster for AI calculations)
    img_normalized = img_resized / 255.0
    
    # 6. Expand dimensions to match batch shape: (1, 224, 224, 1)
    # The AI expects a "batch" of images, even if it's just one.
    img_final = np.expand_dims(img_normalized, axis=-1) # Add channel dimension (grayscale)
    img_final = np.expand_dims(img_final, axis=0)       # Add batch dimension

    return img_final

if __name__ == "__main__":
    print("Preprocessing Engine Ready.")