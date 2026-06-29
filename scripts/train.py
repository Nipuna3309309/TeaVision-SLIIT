"""
YOLOv8 training script for tea leaf detection.
Usage:
    python train.py                    # Standard training
    python train.py --fast             # Quick run (30 epochs)
    python train.py --resume           # Resume from checkpoint
    python train.py --model yolov8m    # Use medium model
"""

import os
import sys
import argparse
from pathlib import Path
from datetime import datetime

os.chdir(r"C:\Nipuna\TEST")

import torch
from ultralytics import YOLO

CONFIG = {
    "data_yaml": "data.yaml",
    "project_dir": "runs/detect",
    "models": {
        "nano": "yolov8n.pt",
        "small": "yolov8s.pt",
        "medium": "yolov8m.pt",
        "large": "yolov8l.pt",
    },
    "classes": [
        "Coarse_pluck",
        "Damage_Spot",
        "Damaged_Leaf",
        "Fresh_Bud_1",
        "Fresh_Bud_2",
        "Old_Leaf",
        "stems"
    ],
    "presets": {
        "fast": {
            "model": "small",
            "epochs": 150,
            "imgsz": 640,
            "batch": 8,
            "name": "tea_fast",
        },
        "standard": {
            "model": "small",
            "epochs": 150,
            "imgsz": 640,
            "batch": 8,
            "name": "tea_standard",
        },
        "quality": {
            "model": "medium",
            "epochs": 200,
            "imgsz": 640,
            "batch": 4,
            "name": "tea_quality",
        }
    }
}


def get_device():
    if torch.cuda.is_available():
        gpu_name = torch.cuda.get_device_name(0)
        gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1e9
        print(f"GPU: {gpu_name} ({gpu_memory:.1f} GB)")
        return 0
    print("No GPU available, using CPU")
    return "cpu"


def train_model(
    preset="standard",
    model_type=None,
    epochs=None,
    imgsz=None,
    batch=None,
    resume=False,
    name=None,
    single_cls=False
):
    preset_config = CONFIG["presets"].get(preset, CONFIG["presets"]["standard"])

    model_key = model_type or preset_config["model"]
    model_path = CONFIG["models"].get(model_key, CONFIG["models"]["small"])

    train_epochs = epochs or preset_config["epochs"]
    train_imgsz = imgsz or preset_config["imgsz"]
    train_batch = batch or preset_config["batch"]
    run_name = name or f"{preset_config['name']}_{datetime.now().strftime('%Y%m%d_%H%M')}"

    device = get_device()
    workers = 2

    if device == "cpu":
        train_batch = min(train_batch, 4)

    print(f"\n{'='*60}")
    print(f"Tea Leaf Detection Training")
    print(f"{'='*60}")
    print(f"Model: {model_key} ({model_path})")
    print(f"Epochs: {train_epochs}, ImgSz: {train_imgsz}, Batch: {train_batch}")
    print(f"Device: {device}, Run: {run_name}")

    if resume:
        last_model = f"runs/detect/{run_name}/weights/last.pt"
        if os.path.exists(last_model):
            print(f"Resuming from: {last_model}")
            model = YOLO(last_model)
        else:
            print(f"No checkpoint found, starting fresh with {model_path}")
            model = YOLO(model_path)
    else:
        model = YOLO(model_path)

    print(f"Classes ({len(CONFIG['classes'])}): {', '.join(CONFIG['classes'])}")

    results = model.train(
        data=CONFIG["data_yaml"],
        epochs=train_epochs,
        imgsz=train_imgsz,
        batch=train_batch,
        device=device,
        workers=workers,
        project=CONFIG["project_dir"],
        name=run_name,
        exist_ok=True,
        amp=True,
        deterministic=False,
        optimizer="AdamW",
        lr0=0.001,
        lrf=0.01,
        momentum=0.937,
        weight_decay=0.0005,
        box=10.0,
        cls=1.0,
        dfl=2.0,
        mosaic=0.7,
        close_mosaic=15,
        mixup=0.05,
        copy_paste=0.0,
        scale=0.3,
        translate=0.05,
        fliplr=0.5,
        flipud=0.0,
        patience=30,
        save=True,
        save_period=25,
        plots=True,
        single_cls=single_cls,
        seed=42,
    )

    best_model = f"runs/detect/{run_name}/weights/best.pt"
    print(f"\nTraining complete!")
    print(f"Best model: {best_model}")

    if os.path.exists(best_model):
        print(f'Update MODEL_PATH to: r"{os.path.abspath(best_model)}"')

    return results


def main():
    parser = argparse.ArgumentParser(description="Train YOLOv8 for tea leaf detection")

    parser.add_argument("--fast", action="store_true", help="Fast preset")
    parser.add_argument("--quality", action="store_true", help="Quality preset (more epochs, bigger model)")
    parser.add_argument("--model", choices=["nano", "small", "medium", "large"])
    parser.add_argument("--epochs", type=int)
    parser.add_argument("--imgsz", type=int)
    parser.add_argument("--batch", type=int)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--name", type=str)
    parser.add_argument("--single-cls", action="store_true")

    args = parser.parse_args()

    if args.fast:
        preset = "fast"
    elif args.quality:
        preset = "quality"
    else:
        preset = "standard"

    train_model(
        preset=preset,
        model_type=args.model,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        resume=args.resume,
        name=args.name,
        single_cls=args.single_cls,
    )


if __name__ == "__main__":
    main()
