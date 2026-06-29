import tensorflow as tf
from pathlib import Path

MODEL_DIR = Path(r"c:\Users\Acer\Desktop\Tea-app - Copy\presentation-app\backend\ml_models")

try:
    model = tf.keras.models.load_model(MODEL_DIR / "invasive_species_cnn_model.keras")
    print("Output Shape:", model.output_shape)
    print("Summary:")
    model.summary()
    
    # Try to see if there's any metadata for classes
    if hasattr(model, 'class_indices'):
        print("Class Indices (if any):", model.class_indices)
    
except Exception as e:
    print("Error:", e)
