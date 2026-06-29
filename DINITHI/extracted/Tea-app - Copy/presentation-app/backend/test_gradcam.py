import tensorflow as tf
import numpy as np
import cv2
import base64
from pathlib import Path

MODEL_PATH = r'c:\Users\Acer\Desktop\Tea-app - Copy\presentation-app\backend\ml_models\tea_leaf_disease_cnn_model.keras'

def test_gradcam():
    try:
        model = tf.keras.models.load_model(MODEL_PATH)
        print("Model loaded.")
        
        img = np.random.randint(0, 255, (256, 256, 3), dtype=np.uint8)
        img_array = np.expand_dims(img, axis=0).astype(np.float32)
        
        # Call model once
        model.predict(img_array)
        
        # Find last conv layer
        conv_layers = [l for l in model.layers if 'conv' in l.name.lower()]
        if not conv_layers:
            print("No conv layers found.")
            return
            
        last_conv_layer_name = conv_layers[-1].name
        print(f"Using layer: {last_conv_layer_name}")
        
        # functionalize if needed by getting tensors from known layers
        try:
            input_tensor = model.input
            final_output_tensor = model.output
        except:
            print("Trying alternate tensor access...")
            input_tensor = model.layers[0].input
            final_output_tensor = model.layers[-1].output

        grad_model = tf.keras.models.Model(
            [input_tensor], [model.get_layer(last_conv_layer_name).output, final_output_tensor]
        )

        with tf.GradientTape() as tape:
            conv_outputs, predictions = grad_model(img_array)
            # Find index of predicted class
            pred_index = tf.argmax(predictions[0])
            class_channel = predictions[:, pred_index]

        grads = tape.gradient(class_channel, conv_outputs)
        pooled_grads = tf.reduce_mean(grads, axis=(0, 1, 2))

        conv_outputs = conv_outputs[0]
        heatmap = conv_outputs @ pooled_grads[..., tf.newaxis]
        heatmap = tf.squeeze(heatmap)

        heatmap = tf.maximum(heatmap, 0) / (tf.math.reduce_max(heatmap) + 1e-10)
        heatmap = heatmap.numpy()
        
        print("Heatmap generated successfully. Max value:", np.max(heatmap))
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Error: {e}")

if __name__ == "__main__":
    test_gradcam()
