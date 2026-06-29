import tensorflow as tf
from pathlib import Path

MODEL_DIR = Path(r"c:\Users\Acer\Desktop\Tea-app - Copy\presentation-app\backend\ml_models")

try:
    model = tf.keras.models.load_model(MODEL_DIR / "tea_leaf_disease_cnn_model.keras")
    print("Disease Model Summary:")
    model.summary()
except Exception as e:
    print("Error:", e)
