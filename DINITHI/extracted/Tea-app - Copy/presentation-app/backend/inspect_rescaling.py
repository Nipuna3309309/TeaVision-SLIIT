import tensorflow as tf
from pathlib import Path

MODEL_DIR = Path(r"c:\Users\Acer\Desktop\Tea-app - Copy\presentation-app\backend\ml_models")
model_path = MODEL_DIR / "tea_leaf_disease_cnn_model.keras"

model = tf.keras.models.load_model(model_path)
for layer in model.layers:
    if "rescaling" in layer.name.lower():
        print(f"Layer: {layer.name}")
        print(f"Config: {layer.get_config()}")
