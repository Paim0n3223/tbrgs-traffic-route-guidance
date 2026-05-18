import torch
import pickle
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import timedelta
from models import MODEL_REGISTRY
import warnings
warnings.filterwarnings("ignore", category=UserWarning)

SAVED_MODELS_DIR = Path(__file__).parent / "saved_models"

# Cache để tránh load lại nhiều lần
_artifacts_cache = None
_model_cache = {}
_avg_volume_cache = None


def load_artifacts():
    global _artifacts_cache
    if _artifacts_cache is None:
        with open(SAVED_MODELS_DIR / "artifacts.pkl", "rb") as f:
            _artifacts_cache = pickle.load(f)
    return _artifacts_cache


def load_model(model_name: str, artifacts: dict):
    global _model_cache
    model_name = model_name.lower()
    if model_name in _model_cache:
        return _model_cache[model_name]

    if model_name not in MODEL_REGISTRY:
        raise ValueError(f"Model '{model_name}' not valid. Choose: {list(MODEL_REGISTRY.keys())}")

    model_class = MODEL_REGISTRY[model_name]
    model = model_class(
        input_size=artifacts["input_size"],
        hidden_size=artifacts["hidden_size"],
        num_layers=artifacts["num_layers"],
        output_size=artifacts["output_size"],
    )

    pth_file = SAVED_MODELS_DIR / f"{model_name}_model.pth"
    model.load_state_dict(torch.load(pth_file, map_location="cpu"))
    model.eval()
    _model_cache[model_name] = model
    return model


def load_avg_volumes(site_order: list) -> dict:
    """
    Load average Volume_scaled per site per (day_of_week, time_index)
    từ df_clean.csv — dùng làm placeholder thay cho 0.5.

    Returns:
        avg: {site_key: {(dow, time_index): volume_scaled}}
    """
    global _avg_volume_cache
    if _avg_volume_cache is not None:
        return _avg_volume_cache

    df = pd.read_csv(SAVED_MODELS_DIR / "df_clean.csv")
    df["site_key"] = df["SCATS Number"].astype(str) + "_" + df["Location"]
    df["dow"]        = pd.to_datetime(df["Datetime"]).dt.dayofweek
    df["time_index"] = pd.to_datetime(df["Datetime"]).dt.hour * 4 + \
                       pd.to_datetime(df["Datetime"]).dt.minute // 15

    avg = {}
    for site_key, group in df.groupby("site_key"):
        avg[site_key] = group.groupby(["dow", "time_index"])["Volume_scaled"].mean().to_dict()

    _avg_volume_cache = avg
    return avg


def predict_volume(scats_id: int, location: str, dt, model_name: str) -> float:
    """
    Predict traffic volume at a SCATS site at datetime dt.

    Args:
        scats_id  : SCATS site number (e.g. 2000)
        location  : location name (e.g. "TOORAK_RD W of WARRIGAL_RD")
        dt        : datetime object
        model_name: "lstm" | "gru" | "transformer"

    Returns:
        volume (float) — predicted number of vehicles in 15 minutes
    """
    artifacts  = load_artifacts()
    model      = load_model(model_name, artifacts)

    scalers    = artifacts["scalers"]
    site_order = artifacts["site_order"]
    lookback   = artifacts["lookback"]
    n_sites    = artifacts["output_size"]

    # Find target site index
    target_key = f"{scats_id}_{location}"
    if target_key not in site_order:
        raise ValueError(f"Site '{target_key}' not found in trained model.")
    target_idx = site_order.index(target_key)

    key = (scats_id, location)
    if key not in scalers:
        raise ValueError(f"No scaler found for ({scats_id}, '{location}')")
    scaler = scalers[key]

    # Load average volumes per site (dùng thay cho placeholder 0.5)
    avg_volumes = load_avg_volumes(site_order)

    # Build lookback sequence
    sequences = []
    for i in range(lookback, 0, -1):
        past_dt    = dt - timedelta(minutes=15 * i)
        hour       = past_dt.hour
        minute     = past_dt.minute
        dow        = past_dt.weekday()
        time_index = hour * 4 + minute // 15

        # Sin/cos encoding
        time_index_sin = np.sin(2 * np.pi * time_index / 96)
        time_index_cos = np.cos(2 * np.pi * time_index / 96)
        dow_sin        = np.sin(2 * np.pi * dow / 7)
        dow_cos        = np.cos(2 * np.pi * dow / 7)

        # Volume per site: dùng average cùng (dow, time_index)
        site_volumes = []
        for site_key in site_order:
            vol = avg_volumes.get(site_key, {}).get((dow, time_index), 0.5)
            site_volumes.append(float(vol))

        row = site_volumes + [time_index_sin, time_index_cos, dow_sin, dow_cos]
        sequences.append(row)

    X = torch.tensor([sequences], dtype=torch.float32)  # (1, 12, n_sites+4)

    with torch.no_grad():
        pred = model(X)  # (1, n_sites)

    volume_scaled = pred[0, target_idx].item()
    volume = scaler.inverse_transform([[volume_scaled]])[0][0]
    
    return max(0.0, float(volume))