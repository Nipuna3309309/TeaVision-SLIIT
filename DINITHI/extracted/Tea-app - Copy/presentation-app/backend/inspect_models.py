import tensorflow as tf
from pathlib import Path

MODEL_DIR = Path(r"c:\Users\Acer\Desktop\Tea-app - Copy\presentation-app\backend\ml_models")

def inspect(name):
    path = MODEL_DIR / name
    print(f"\n--- Inspecting {name} ---")
    if not path.exists():
        print("File not found")
        return
    try:
        model = tf.keras.models.load_model(path)
        print(f"Input shape: {model.input_shape}")
        print(f"Output shape: {model.output_shape}")
        has_rescaling = any("rescaling" in layer.name.lower() for layer in model.layers)
        print(f"Has Rescaling: {has_rescaling}")
    except Exception as e:
        print(f"Error: {e}")

inspect("tea_leaf_disease_cnn_model.keras")
inspect("invasive_species_cnn_model.keras")
