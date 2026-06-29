import tensorflow as tf
import numpy as np
from pathlib import Path

MODEL_DIR = Path(r"c:\Users\Acer\Desktop\Tea-app - Copy\presentation-app\backend\ml_models")
model_path = MODEL_DIR / "tea_leaf_disease_cnn_model.keras"

print(f"Loading model: {model_path}")
model = tf.keras.models.load_model(model_path)

# Create a random image
dummy_img = np.random.randint(0, 256, (1, 256, 256, 3)).astype(np.float32)

print("\n--- Test 1: Scaling [0, 255] ---")
pred1 = model.predict(dummy_img)
print(f"Raw Softmax: {pred1}")
print(f"Argmax: {np.argmax(pred1)}")
print(f"Confidence: {np.max(pred1)}")

print("\n--- Test 2: Scaling [0, 1] ---")
pred2 = model.predict(dummy_img / 255.0)
print(f"Raw Softmax: {pred2}")
print(f"Argmax: {np.argmax(pred2)}")
print(f"Confidence: {np.max(pred2)}")
