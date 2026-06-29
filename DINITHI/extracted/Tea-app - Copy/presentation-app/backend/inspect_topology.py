import tensorflow as tf
import os

MODEL_PATH = r'c:\Users\Acer\Desktop\Tea-app - Copy\presentation-app\backend\ml_models\tea_leaf_disease_cnn_model.keras'

def inspect_model(model, indent=""):
    for layer in model.layers:
        print(f"{indent}- {layer.name} ({type(layer).__name__})")
        if hasattr(layer, 'layers'):
            inspect_model(layer, indent + "  ")

if __name__ == "__main__":
    if os.path.exists(MODEL_PATH):
        model = tf.keras.models.load_model(MODEL_PATH)
        print("Model Topology:")
        inspect_model(model)
    else:
        print("Model not found.")
