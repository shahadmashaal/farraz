"""Evaluate the classifier on the TrashNet dataset and pick the confidence threshold tau.

Runs real inference over the dataset, reports accuracy / per-class precision / recall /
F1 / confusion matrix, and derives tau as the threshold maximising Youden's J for
"prediction correct" detection. Writes results.json, results.txt and ../model/config.json.
"""
import json, os, sys, time, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import numpy as np
from app.classifier import predict, CLASSES

DATASET = sys.argv[1] if len(sys.argv) > 1 else "/tmp/build/dataset/dataset-resized"
LIMIT_PER_CLASS = int(sys.argv[2]) if len(sys.argv) > 2 else 0  # 0 = all

rows = []  # (true, pred, conf)
t0 = time.time()
for cls in CLASSES:
    folder = os.path.join(DATASET, cls)
    files = sorted(f for f in os.listdir(folder) if f.lower().endswith((".jpg", ".jpeg", ".png")))
    random.Random(42).shuffle(files)
    if LIMIT_PER_CLASS:
        files = files[:LIMIT_PER_CLASS]
    for i, f in enumerate(files):
        with open(os.path.join(folder, f), "rb") as fh:
            r = predict(fh.read())
        rows.append((cls, r["label"], r["confidence"]))
    print(f"{cls}: {len(files)} done ({time.time()-t0:.0f}s)", flush=True)

from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
y_true = [r[0] for r in rows]; y_pred = [r[1] for r in rows]; conf = np.array([r[2] for r in rows])
correct = (np.array(y_true) == np.array(y_pred))
acc = accuracy_score(y_true, y_pred)
prec, rec, f1, sup = precision_recall_fscore_support(y_true, y_pred, labels=CLASSES, zero_division=0)
mp, mr, mf1, _ = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
cm = confusion_matrix(y_true, y_pred, labels=CLASSES)

# tau via Youden's J on "correct" detection
best_tau, best_j = 0.5, -1
for tau in np.arange(0.30, 0.95, 0.01):
    accept = conf >= tau
    if accept.sum() < 30:
        continue
    tp = (accept & correct).sum(); fp = (accept & ~correct).sum()
    fn = (~accept & correct).sum(); tn = (~accept & ~correct).sum()
    tpr = tp / max(tp + fn, 1); fpr = fp / max(fp + tn, 1)
    j = tpr - fpr
    if j > best_j:
        best_j, best_tau = j, round(float(tau), 2)

per_class = {c: {"precision": round(float(p), 4), "recall": round(float(r), 4),
                 "f1": round(float(f), 4), "support": int(s)}
             for c, p, r, f, s in zip(CLASSES, prec, rec, f1, sup)}
results = {
    "dataset": "TrashNet (dataset-resized), " + ("all images" if not LIMIT_PER_CLASS else f"stratified sample of {LIMIT_PER_CLASS}/class"),
    "n_images": len(rows),
    "accuracy": round(float(acc), 4),
    "macro_precision": round(float(mp), 4), "macro_recall": round(float(mr), 4), "macro_f1": round(float(mf1), 4),
    "per_class": per_class,
    "labels": CLASSES,
    "confusion_matrix": cm.tolist(),
    "tau": best_tau, "tau_method": "Youden's J on correct-vs-incorrect detection",
    "elapsed_seconds": round(time.time() - t0, 1),
    "caveat": ("The pretrained checkpoint's training split is not published, so these figures are "
               "an evaluation on the TrashNet dataset rather than a strict held-out test."),
}
out = os.path.dirname(__file__)
with open(os.path.join(out, "results.json"), "w") as f:
    json.dump(results, f, indent=2)
with open(os.path.join(out, "..", "model", "config.json"), "w") as f:
    json.dump({"tau": best_tau, "stale_days": 365}, f)
with open(os.path.join(out, "results.txt"), "w") as f:
    f.write(json.dumps(results, indent=2))
print(json.dumps({k: results[k] for k in ("n_images", "accuracy", "macro_f1", "tau", "elapsed_seconds")}, indent=2))
