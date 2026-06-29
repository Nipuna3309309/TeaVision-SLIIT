import joblib
import pandas as pd
from pathlib import Path

MODEL_DIR = Path(r"c:\Users\Acer\Desktop\Tea-app - Copy\presentation-app\backend\ml_models")

try:
    model = joblib.load(MODEL_DIR / "tea_seosanal_final_ensemble_model.pkl")
    
    # Create a dummy dataframe
    dummy_data = pd.DataFrame([{
        'Month': 3,
        'Season': 'Spring',
        'Region': 'Kandy',
        'Temperature_C': 25.5,
        'Humidity_%': 80.0,
        'Rainfall_mm': 100.0,
        'Temp_Humidity': 25.5 * 80.0,
        'Season_Region': 'Spring_Kandy'
    }])
    
    print("Testing with strings/ints...")
    pred = model.predict(dummy_data)
    print("Prediction:", pred)
except Exception as e:
    import traceback
    traceback.print_exc()
