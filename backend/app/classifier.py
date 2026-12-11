"""Waste image classifier: fine-tuned ResNet18 on TrashNet (transfer learning).

Model: tonghahaha/trashnet-resnet18 (MIT licence) — ImageNet-pretrained ResNet18
backbone with a custom Linear(64)->ReLU->Dropout(0.5)->Linear(6) head, fine-tuned
on the TrashNet dataset. Loaded once, CPU inference.
"""
import os, io
import torch
import torch.nn as nn
from torchvision import models, transforms
from PIL import Image

MODEL_PATH = os.environ.get("ECOSORT_MODEL", os.path.join(os.path.dirname(__file__), "..", "..", "model", "best_resnet18_trashnet.pth"))
MODEL_VERSION = "resnet18-trashnet-ft-v1 (tonghahaha/trashnet-resnet18)"

# Model label order (from the published checkpoint)
CLASSES = ["cardboard", "glass", "metal", "paper", "plastic", "trash"]

_transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
])

_model = None

def _build_model(num_classes=6, hidden=64):
    m = models.resnet18(weights=None)
    m.fc = nn.Sequential(
        nn.Linear(m.fc.in_features, hidden),
        nn.ReLU(),
        nn.Dropout(0.5),
        nn.Linear(hidden, num_classes),
    )
    return m

HF_URL = "https://huggingface.co/tonghahaha/trashnet-resnet18/resolve/main/best_resnet18_trashnet.pth"

def _ensure_checkpoint():
    """Download the pretrained checkpoint from Hugging Face on first run if missing."""
    if os.path.exists(MODEL_PATH):
        return
    import urllib.request
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    print(f"Downloading model checkpoint from {HF_URL} ...")
    urllib.request.urlretrieve(HF_URL, MODEL_PATH)
    print("Model downloaded.")

def load_model():
    global _model
    if _model is None:
        _ensure_checkpoint()
        m = _build_model(len(CLASSES))
        m.load_state_dict(torch.load(MODEL_PATH, map_location="cpu", weights_only=True))
        m.eval()
        _model = m
    return _model

def predict(image_bytes: bytes):
    """Return {label, confidence, top_k:[{label, confidence}]}. Raises ValueError on unreadable image."""
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception:
        raise ValueError("unreadable_image")
    model = load_model()
    x = _transform(img).unsqueeze(0)
    with torch.no_grad():
        logits = model(x)
    probs = torch.softmax(logits, dim=1)[0]
    k = min(3, len(CLASSES))
    vals, idxs = torch.topk(probs, k)
    top_k = [{"label": CLASSES[i], "confidence": round(float(v), 4)} for v, i in zip(vals.tolist(), idxs.tolist())]
    return {"label": top_k[0]["label"], "confidence": top_k[0]["confidence"], "top_k": top_k}
