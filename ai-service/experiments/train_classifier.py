"""
Thuc nghiem phan lop cam xuc tren FER2013 -- chay tren Kaggle (GPU).

Cac phien ban (dat trong RUNS):
  effnet_A   EfficientNet-B2 (ImageNet) + augmentation, KHONG trong so lop
  effnet_B   EfficientNet-B2 (ImageNet) + augmentation, CO trong so lop
  cnn_aug    CNN tu xay (48x48 xam) + augmentation, khong trong so lop
  cnn_noaug  CNN tu xay, KHONG augmentation      -> do tac dung chong overfitting cua augmentation
  cnn_aug_w  CNN tu xay + augmentation, co trong so lop

Quy trinh GIONG NHAU cho moi phien ban (de so sanh cong bang):
  - Tach 10% tap train FER2013 lam validation (phan tang theo lop, seed 42).
    Tap test chi dung MOT lan o cuoi.
  - Augmentation: lat ngang, xoay +-15 do, DICH CHUYEN 10%, do sang/tuong phan +-20%.
  - Trong so lop (neu bat): can bac hai cua nghich dao tan suat, chuan hoa trung binh = 1.
  - ReduceLROnPlateau + EarlyStopping theo val loss; luu checkpoint co val macro-F1 cao nhat.
  - Danh gia: FER2013 test (anh xam) va RAF-DB test (anh MAU, ngoai tap du lieu)
    o 2 che do dau vao: giu mau / chuyen xam (chi EfficientNet; CNN luon nhan anh xam).

Dataset Kaggle can gan: msambare/fer2013, shuvoalok/raf-db-dataset
(+ dataset chua efficientnet_b2_fer2013.pth neu EVAL_OLD = True).
Ket qua ghi vao OUT/<ten phien ban>/: history.csv, curves.png, best.pth, results.json, cm_*.png
"""
import csv
import json
import os
import random
import shutil
import time

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from PIL import Image
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, Dataset, Subset
from torchvision import datasets, models, transforms

RUNS = ["effnet_A"]   # sua dong nay khi tao kernel: effnet_A | effnet_B | cnn_aug | cnn_noaug | cnn_aug_w
EVAL_OLD = False      # danh gia them model cu dang dung trong app (efficientnet_b2_fer2013.pth)

SMOKE = os.environ.get("SMOKE") == "1"  # chay thu rat nhanh tren CPU de bat loi code
INPUT = os.environ.get("INPUT_ROOT", "/kaggle/input")
OUT = os.environ.get("OUT_DIR", "/kaggle/working")
SEED = 42

EMOTIONS = ["angry", "disgust", "fear", "happy", "neutral", "sad", "surprise"]
# Nhan RAF-DB: 1 Surprise, 2 Fear, 3 Disgust, 4 Happiness, 5 Sadness, 6 Anger, 7 Neutral
RAF_LABELS = {"1": "surprise", "2": "fear", "3": "disgust", "4": "happy",
              "5": "sad", "6": "angry", "7": "neutral"}

CONFIGS = {
    "effnet_A": dict(arch="effnet", aug=True, class_weight=False),
    "effnet_B": dict(arch="effnet", aug=True, class_weight=True),
    "cnn_aug": dict(arch="cnn", aug=True, class_weight=False),
    "cnn_noaug": dict(arch="cnn", aug=False, class_weight=False),
    "cnn_aug_w": dict(arch="cnn", aug=True, class_weight=True),
}
# Sieu tham so EfficientNet giu NGUYEN nhu notebook goc (efficientnet-b02.ipynb).
HP = {
    "effnet": dict(size=260, batch=64, lr=1e-3, wd=1e-4, epochs=60, patience=7, sched_patience=3,
                   mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    "cnn": dict(size=48, batch=64, lr=1e-3, wd=1e-4, epochs=80, patience=10, sched_patience=4,
                mean=[0.5], std=[0.5]),
}
if SMOKE:  # chay thu tren CPU: batch nho de khong ngon RAM
    for _hp in HP.values():
        _hp["batch"] = 4


# ----------------------------------------------------------------------------- tien ich
def seed_all(s):
    random.seed(s)
    np.random.seed(s)
    torch.manual_seed(s)
    torch.cuda.manual_seed_all(s)


def find_dir(rel):
    """Tim thu muc goc chua duong dan con `rel` (Kaggle doi cau truc /kaggle/input theo thoi gian)."""
    for root, _, _ in os.walk(INPUT):
        if os.path.isdir(os.path.join(root, rel)):
            return root
    raise FileNotFoundError(f"Khong tim thay thu muc chua '{rel}' trong {INPUT}")


def find_file(name):
    for root, _, files in os.walk(INPUT):
        if name in files:
            return os.path.join(root, name)
    return None


def prepare_offline_weights():
    """Kernel Kaggle co the khong co internet: neu dataset dinh kem co san trong so ImageNet
    cua EfficientNet-B2 thi chep vao cache cua torch de torchvision khong phai tai."""
    fname = os.path.basename(models.EfficientNet_B2_Weights.IMAGENET1K_V1.url)
    src = find_file(fname)
    if src is None:
        return
    dst_dir = os.path.join(torch.hub.get_dir(), "checkpoints")
    os.makedirs(dst_dir, exist_ok=True)
    if not os.path.exists(os.path.join(dst_dir, fname)):
        shutil.copy(src, dst_dir)
    print("Trong so ImageNet lay tu dataset:", src)


# ----------------------------------------------------------------------------- du lieu
def build_tf(arch, train, aug, gray=True):
    """gray=True: chuyen anh ve xam (EfficientNet: xam nhan 3 kenh; CNN: 1 kenh).
    Voi FER2013 (von da xam) buoc nay khong doi gi; voi anh mau RAF-DB thi co."""
    hp = HP[arch]
    t = []
    if arch == "cnn":
        t.append(transforms.Grayscale(1))
    elif gray:
        t.append(transforms.Grayscale(3))
    t.append(transforms.Resize((hp["size"], hp["size"])))
    if train and aug:
        t += [
            transforms.RandomHorizontalFlip(),
            transforms.RandomAffine(degrees=15, translate=(0.1, 0.1)),
            transforms.ColorJitter(brightness=0.2, contrast=0.2),
        ]
    t += [transforms.ToTensor(), transforms.Normalize(hp["mean"], hp["std"])]
    return transforms.Compose(t)


class RafDBTest(Dataset):
    """Tap test RAF-DB (anh mau da can mat), nhan doi sang ten lop cua FER2013."""

    def __init__(self, root, tf):
        self.items = []
        for k, name in RAF_LABELS.items():
            d = os.path.join(root, "test", k)
            for f in sorted(os.listdir(d)):
                self.items.append((os.path.join(d, f), EMOTIONS.index(name)))
        if SMOKE:
            self.items = self.items[::max(1, len(self.items) // 64)]
        self.tf = tf

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        path, y = self.items[i]
        return self.tf(Image.open(path).convert("RGB")), y


def loader(ds, batch, shuffle):
    workers = 0 if SMOKE else min(4, os.cpu_count() or 2)
    return DataLoader(ds, batch_size=batch, shuffle=shuffle, num_workers=workers,
                      pin_memory=torch.cuda.is_available())


def class_weights(targets):
    counts = np.bincount(targets, minlength=len(EMOTIONS)).astype(float)
    w = np.sqrt(counts.sum() / (len(counts) * counts))
    return torch.tensor(w / w.mean(), dtype=torch.float32)


# ----------------------------------------------------------------------------- mo hinh
def conv_block(cin, cout):
    """Conv3x3 -> BN -> ReLU (x2) -> MaxPool 2x2 -> Dropout."""
    return nn.Sequential(
        nn.Conv2d(cin, cout, 3, padding=1, bias=False), nn.BatchNorm2d(cout), nn.ReLU(inplace=True),
        nn.Conv2d(cout, cout, 3, padding=1, bias=False), nn.BatchNorm2d(cout), nn.ReLU(inplace=True),
        nn.MaxPool2d(2), nn.Dropout(0.25),
    )


class EmotionCNN(nn.Module):
    """CNN tu xay kieu VGG cho anh xam 48x48: 4 khoi tich chap 48->24->12->6->3, roi 2 tang FC."""

    def __init__(self, n_classes=7):
        super().__init__()
        self.features = nn.Sequential(conv_block(1, 64), conv_block(64, 128),
                                      conv_block(128, 256), conv_block(256, 512))
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(512 * 3 * 3, 512, bias=False), nn.BatchNorm1d(512), nn.ReLU(inplace=True),
            nn.Dropout(0.5),
            nn.Linear(512, n_classes),
        )

    def forward(self, x):
        return self.classifier(self.features(x))


def build_model(arch, pretrained=True):
    if arch == "cnn":
        return EmotionCNN(len(EMOTIONS))
    # Giong HET notebook goc de file .pth dung duoc ngay voi export_to_onnx.py
    weights = models.EfficientNet_B2_Weights.IMAGENET1K_V1 if pretrained else None
    m = models.efficientnet_b2(weights=weights)
    m.classifier[1] = nn.Sequential(nn.Dropout(p=0.5, inplace=True),
                                    nn.Linear(m.classifier[1].in_features, len(EMOTIONS)))
    return m


# ----------------------------------------------------------------------------- danh gia
def predict(model, dl, dev, crit=None):
    model.eval()
    ys, ps, loss_sum, n = [], [], 0.0, 0
    use_amp = dev.type == "cuda"
    with torch.no_grad(), torch.autocast(dev.type, dtype=torch.float16, enabled=use_amp):
        for x, y in dl:
            x, y = x.to(dev, non_blocking=True), y.to(dev, non_blocking=True)
            out = model(x).float()
            if crit is not None:
                loss_sum += crit(out, y).item() * x.size(0)
                n += x.size(0)
            ps.append(torch.softmax(out, 1).cpu())
            ys.append(y.cpu())
    return torch.cat(ys).numpy(), torch.cat(ps).numpy(), (loss_sum / n if n else None)


def metrics(y, probs):
    pred = probs.argmax(1)
    labels = list(range(len(EMOTIONS)))
    rep = classification_report(y, pred, labels=labels, target_names=EMOTIONS,
                                output_dict=True, zero_division=0)
    return {
        "n": int(len(y)),
        "accuracy": float(accuracy_score(y, pred)),
        "macro_f1": float(f1_score(y, pred, labels=labels, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y, pred, labels=labels, average="weighted", zero_division=0)),
        "per_class": {c: {k: float(v) for k, v in rep[c].items()} for c in EMOTIONS},
        "confusion_matrix": confusion_matrix(y, pred, labels=labels).tolist(),
    }


def plot_cm(cm, title, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cm = np.array(cm)
    norm = cm / cm.sum(1, keepdims=True).clip(min=1)
    fig, ax = plt.subplots(figsize=(7, 6))
    im = ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(EMOTIONS)), EMOTIONS, rotation=45, ha="right")
    ax.set_yticks(range(len(EMOTIONS)), EMOTIONS)
    for i in range(len(EMOTIONS)):
        for j in range(len(EMOTIONS)):
            ax.text(j, i, f"{norm[i, j] * 100:.0f}%\n{cm[i, j]}", ha="center", va="center",
                    fontsize=7, color="white" if norm[i, j] > 0.5 else "black")
    ax.set_xlabel("Dự đoán")
    ax.set_ylabel("Thực tế")
    ax.set_title(title)
    fig.colorbar(im)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def plot_curves(history, title, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ep = [h["epoch"] for h in history]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
    a1.plot(ep, [h["train_loss"] for h in history], label="train")
    a1.plot(ep, [h["val_loss"] for h in history], label="val")
    a1.set_title("Loss")
    a1.set_xlabel("epoch")
    a1.legend()
    a2.plot(ep, [h["train_acc"] for h in history], label="train acc")
    a2.plot(ep, [h["val_acc"] for h in history], label="val acc")
    a2.plot(ep, [h["val_macro_f1"] for h in history], label="val macro-F1", linestyle="--")
    a2.set_title("Accuracy / macro-F1")
    a2.set_xlabel("epoch")
    a2.legend()
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def evaluate_all(model, arch, fer_root, raf_root, dev, out_dir, tag):
    """Danh gia tren FER2013 test + RAF-DB test (mau / xam). Tra ve dict ket qua."""
    hp = HP[arch]
    res = {}
    ds = datasets.ImageFolder(os.path.join(fer_root, "test"), transform=build_tf(arch, False, False))
    assert ds.classes == EMOTIONS, ds.classes
    if SMOKE:
        ds = Subset(ds, list(range(0, len(ds), max(1, len(ds) // 64))))
    y, p, _ = predict(model, loader(ds, hp["batch"], False), dev)
    res["fer_test"] = metrics(y, p)
    plot_cm(res["fer_test"]["confusion_matrix"], f"{tag} - FER2013 test",
            os.path.join(out_dir, "cm_fer_test.png"))

    modes = {"raf_gray": True} if arch == "cnn" else {"raf_color": False, "raf_gray": True}
    for key, gray in modes.items():
        y, p, _ = predict(model, loader(RafDBTest(raf_root, build_tf(arch, False, False, gray=gray)),
                                        hp["batch"], False), dev)
        res[key] = metrics(y, p)
        plot_cm(res[key]["confusion_matrix"], f"{tag} - RAF-DB test ({'xám' if gray else 'màu'})",
                os.path.join(out_dir, f"cm_{key}.png"))
    return res


# ----------------------------------------------------------------------------- huan luyen
def train_run(name, fer_root, raf_root, dev):
    cfg = CONFIGS[name]
    arch = cfg["arch"]
    hp = HP[arch]
    out_dir = os.path.join(OUT, name)
    os.makedirs(out_dir, exist_ok=True)
    seed_all(SEED)

    train_dir = os.path.join(fer_root, "train")
    base = datasets.ImageFolder(train_dir)
    assert base.classes == EMOTIONS, base.classes
    targets = np.array(base.targets)
    tr_idx, va_idx = train_test_split(np.arange(len(targets)), test_size=0.1,
                                      stratify=targets, random_state=SEED)
    if SMOKE:
        tr_idx, va_idx = tr_idx[:192], va_idx[:96]
    ds_tr = Subset(datasets.ImageFolder(train_dir, transform=build_tf(arch, True, cfg["aug"])), tr_idx)
    ds_va = Subset(datasets.ImageFolder(train_dir, transform=build_tf(arch, False, False)), va_idx)
    dl_tr = loader(ds_tr, hp["batch"], True)
    dl_va = loader(ds_va, hp["batch"], False)
    counts = np.bincount(targets[tr_idx], minlength=len(EMOTIONS))
    print(f"[{name}] train {len(tr_idx)} | val {len(va_idx)} | so anh/lop (train): "
          + ", ".join(f"{c}={n}" for c, n in zip(EMOTIONS, counts)), flush=True)

    model = build_model(arch, pretrained=not SMOKE).to(dev)
    n_params = sum(p.numel() for p in model.parameters())
    w = class_weights(targets[tr_idx]) if cfg["class_weight"] else None
    if w is not None:
        print(f"[{name}] trong so lop: " + ", ".join(f"{c}={v:.2f}" for c, v in zip(EMOTIONS, w.tolist())))
    crit = nn.CrossEntropyLoss(weight=w.to(dev) if w is not None else None)
    opt = optim.Adam(model.parameters(), lr=hp["lr"], weight_decay=hp["wd"])
    sched = optim.lr_scheduler.ReduceLROnPlateau(opt, mode="min", factor=0.1,
                                                 patience=hp["sched_patience"])
    use_amp = dev.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    epochs = 2 if SMOKE else hp["epochs"]
    best_f1, best_epoch, best_loss, bad = -1.0, 0, float("inf"), 0
    history = []
    t_start = time.time()
    ckpt = os.path.join(out_dir, "best.pth")
    for epoch in range(1, epochs + 1):
        model.train()
        t0 = time.time()
        loss_sum, correct, n = 0.0, 0, 0
        for x, y in dl_tr:
            x, y = x.to(dev, non_blocking=True), y.to(dev, non_blocking=True)
            opt.zero_grad(set_to_none=True)
            with torch.autocast(dev.type, dtype=torch.float16, enabled=use_amp):
                out = model(x)
                loss = crit(out.float(), y)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            loss_sum += loss.item() * x.size(0)
            correct += (out.argmax(1) == y).sum().item()
            n += x.size(0)

        yv, pv, val_loss = predict(model, dl_va, dev, crit)
        pred = pv.argmax(1)
        val_acc = float(accuracy_score(yv, pred))
        val_f1 = float(f1_score(yv, pred, average="macro", zero_division=0))
        lr = opt.param_groups[0]["lr"]
        history.append(dict(epoch=epoch, lr=lr, train_loss=loss_sum / n, train_acc=correct / n,
                            val_loss=val_loss, val_acc=val_acc, val_macro_f1=val_f1,
                            sec=round(time.time() - t0, 1)))
        print(f"[{name}] ep {epoch:3d} lr {lr:.0e} | train loss {loss_sum / n:.4f} acc {correct / n:.4f}"
              f" | val loss {val_loss:.4f} acc {val_acc:.4f} F1 {val_f1:.4f} | {time.time() - t0:.0f}s",
              flush=True)

        sched.step(val_loss)
        if val_f1 > best_f1:
            best_f1, best_epoch = val_f1, epoch
            torch.save(model.state_dict(), ckpt)
        if val_loss < best_loss:
            best_loss, bad = val_loss, 0
        else:
            bad += 1
            if bad >= hp["patience"]:
                print(f"[{name}] early stopping o epoch {epoch}", flush=True)
                break
    train_min = (time.time() - t_start) / 60

    with open(os.path.join(out_dir, "history.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(history[0].keys()))
        wr.writeheader()
        wr.writerows(history)
    plot_curves(history, name, os.path.join(out_dir, "curves.png"))

    model.load_state_dict(torch.load(ckpt, map_location=dev))
    res = evaluate_all(model, arch, fer_root, raf_root, dev, out_dir, name)
    res.update(name=name, config=cfg, hyper=hp, params=n_params, best_epoch=best_epoch,
               epochs_run=len(history), best_val_macro_f1=best_f1, train_minutes=round(train_min, 1),
               class_weights=None if w is None else dict(zip(EMOTIONS, w.tolist())),
               train_counts=dict(zip(EMOTIONS, counts.tolist())))
    with open(os.path.join(out_dir, "results.json"), "w") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    return res


def eval_old(fer_root, raf_root, dev):
    """Model cu cua app. Luu y: checkpoint nay da duoc CHON theo tap test -> so tren test bi lac quan."""
    path = find_file("efficientnet_b2_fer2013.pth")
    if path is None:
        print("[old] khong tim thay efficientnet_b2_fer2013.pth -> bo qua")
        return None
    out_dir = os.path.join(OUT, "old_effnet")
    os.makedirs(out_dir, exist_ok=True)
    model = build_model("effnet", pretrained=False)
    model.load_state_dict(torch.load(path, map_location="cpu"))
    model.to(dev)
    res = evaluate_all(model, "effnet", fer_root, raf_root, dev, out_dir, "Model cũ (app)")
    res.update(name="old_effnet", params=sum(p.numel() for p in model.parameters()))
    with open(os.path.join(out_dir, "results.json"), "w") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    return res


def main():
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("device:", dev, torch.cuda.get_device_name(0) if dev.type == "cuda" else "")
    if dev.type != "cuda" and not SMOKE:
        # Tren CPU mot epoch EfficientNet mat ~2 gio -> dung ngay thay vi chay vo ich toi gioi han 12h.
        raise SystemExit("KHONG CO GPU: kiem tra accelerator / xac minh so dien thoai Kaggle")
    fer_root = find_dir("train/angry")
    raf_root = find_dir("test/7")
    print("FER2013:", fer_root, "| RAF-DB:", raf_root)
    prepare_offline_weights()

    summary = {}
    if EVAL_OLD:
        r = eval_old(fer_root, raf_root, dev)
        if r:
            summary["old_effnet"] = r
    for name in RUNS:
        summary[name] = train_run(name, fer_root, raf_root, dev)

    print("\n===== TOM TAT =====")
    for k, r in summary.items():
        line = f"{k:12s} FER test acc {r['fer_test']['accuracy']:.4f} macroF1 {r['fer_test']['macro_f1']:.4f}"
        for key in ("raf_color", "raf_gray"):
            if key in r:
                line += f" | {key} acc {r[key]['accuracy']:.4f} F1 {r[key]['macro_f1']:.4f}"
        print(line)
    with open(os.path.join(OUT, "summary.json"), "w") as f:
        json.dump({k: {kk: v[kk] for kk in v if kk in ("fer_test", "raf_color", "raf_gray", "params",
                                                       "best_epoch", "train_minutes")}
                   for k, v in summary.items()}, f, indent=2)


if __name__ == "__main__":
    main()
