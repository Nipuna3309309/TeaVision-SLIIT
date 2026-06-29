import tensorflow as tf
from pathlib import Path

MODEL_DIR = Path(r"c:\Users\Acer\Desktop\Tea-app - Copy\presentation-app\backend\ml_models")
model_path = MODEL_DIR / "tea_leaf_disease_cnn_model.keras"

print(f"Loading model from: {model_path}")
try:
    model = tf.keras.models.load_model(model_path)
    model.summary()
    
    # Check for Rescaling layer
    has_rescaling = any("rescaling" in layer.name.lower() for layer in model.layers)
    print(f"\nHas Rescaling layer: {has_rescaling}")
    
    # Also check the input shape
    print(f"Input shape: {model.input_shape}")
    
    # Check output classes count
    print(f"Output shape: {model.output_shape}")
    
except Exception as e:
    print(f"Error: {e}")
