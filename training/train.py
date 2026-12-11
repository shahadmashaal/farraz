"""Transfer-learning training script for the waste classifier (reproducibility).

The deployed checkpoint is tonghahaha/trashnet-resnet18 (MIT), an ImageNet-pretrained
ResNet18 fine-tuned on TrashNet. This script reproduces that recipe end-to-end:
stratified 70/15/15 split, augmentation on the train split only, class-weighted
cross-entropy (the 'trash' class is underrepresented), AdamW + cosine schedule.

Usage:
    python3 training/train.py --dataset /path/to/dataset-resized --epochs 30 --out model/
Then copy the resulting checkpoint over model/best_resnet18_trashnet.pth and run
evaluation/evaluate.py to produce real metrics and the confidence threshold tau.
"""
import argparse, json, os, random
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, models, transforms

CLASSES = ["cardboard", "glass", "metal", "paper", "plastic", "trash"]

def build_model(num_classes=6, hidden=64):
    m = models.resnet18(weights="IMAGENET1K_V1")
    m.fc = nn.Sequential(nn.Linear(m.fc.in_features, hidden), nn.ReLU(),
                         nn.Dropout(0.5), nn.Linear(hidden, num_classes))
    return m

def stratified_split(dataset, ratios=(0.7, 0.15, 0.15), seed=42):
    rnd = random.Random(seed)
    by_class = {}
    for i, (_, y) in enumerate(dataset.samples):
        by_class.setdefault(y, []).append(i)
    splits = [[], [], []]
    for idxs in by_class.values():
        rnd.shuffle(idxs)
        n = len(idxs); a = int(n * ratios[0]); b = int(n * (ratios[0] + ratios[1]))
        splits[0] += idxs[:a]; splits[1] += idxs[a:b]; splits[2] += idxs[b:]
    return splits

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--out", default="model")
    args = ap.parse_args()

    train_tf = transforms.Compose([
        transforms.Resize((256, 256)), transforms.RandomCrop(224),
        transforms.RandomHorizontalFlip(), transforms.RandomRotation(15),
        transforms.ColorJitter(brightness=0.2, contrast=0.2), transforms.ToTensor()])
    eval_tf = transforms.Compose([transforms.Resize((224, 224)), transforms.ToTensor()])

    full = datasets.ImageFolder(args.dataset)
    assert full.classes == CLASSES or len(full.classes) == 6, full.classes
    tr_i, va_i, te_i = stratified_split(full)

    train_ds = Subset(datasets.ImageFolder(args.dataset, transform=train_tf), tr_i)
    val_ds = Subset(datasets.ImageFolder(args.dataset, transform=eval_tf), va_i)
    train_ld = DataLoader(train_ds, batch_size=args.batch, shuffle=True, num_workers=2)
    val_ld = DataLoader(val_ds, batch_size=args.batch)

    # class weights from train split counts
    counts = torch.zeros(6)
    for i in tr_i:
        counts[full.samples[i][1]] += 1
    weights = (counts.sum() / (counts * len(counts))).clamp(max=4.0)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = build_model().to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.epochs)
    crit = nn.CrossEntropyLoss(weight=weights.to(device))

    best = 0.0
    for epoch in range(args.epochs):
        model.train(); tot = corr = 0
        for x, y in train_ld:
            x, y = x.to(device), y.to(device)
            opt.zero_grad()
            out = model(x)
            loss = crit(out, y)
            loss.backward(); opt.step()
            tot += y.size(0); corr += (out.argmax(1) == y).sum().item()
        sched.step()
        model.eval(); vtot = vcorr = 0
        with torch.no_grad():
            for x, y in val_ld:
                x, y = x.to(device), y.to(device)
                vcorr += (model(x).argmax(1) == y).sum().item(); vtot += y.size(0)
        vacc = vcorr / vtot
        print(f"epoch {epoch+1}/{args.epochs} train_acc={corr/tot:.4f} val_acc={vacc:.4f}", flush=True)
        if vacc > best:
            best = vacc
            os.makedirs(args.out, exist_ok=True)
            torch.save(model.state_dict(), os.path.join(args.out, "best_resnet18_trashnet.pth"))
    # keep the test split indices for a clean final evaluation
    json.dump(te_i, open(os.path.join(args.out, "test_split_indices.json"), "w"))
    print(f"best val_acc={best:.4f}; checkpoint and test split saved to {args.out}")

if __name__ == "__main__":
    main()
