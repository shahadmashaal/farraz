import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app.classifier import predict, CLASSES
DATASET = "/tmp/build/dataset/dataset-resized"
part = sys.argv[1]
rows = []
t0 = time.time()
for cls in CLASSES:
    folder = os.path.join(DATASET, cls)
    for f in sorted(os.listdir(folder)):
        if not f.lower().endswith((".jpg", ".jpeg", ".png")):
            continue
        with open(os.path.join(folder, f), "rb") as fh:
            r = predict(fh.read())
        rows.append([cls, r["label"], round(r["confidence"], 4)])
    print(cls, "done", flush=True)
    if (part == "a" and cls == "metal") or (part == "b" and cls == "trash"):
        break
json.dump(rows, open(f"/tmp/build/eval_part_{part}.json", "w"))
print("saved", len(rows), "rows", round(time.time()-t0, 1), "s")
