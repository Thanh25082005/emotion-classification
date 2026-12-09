"""
Danh gia lai MOI checkpoint de ban giao bao cao -- chay tren Kaggle (GPU), sau train_classifier.py.

Xuat ra OUT/:
  predictions/<model>.csv   du doan TUNG ANH: image_id, dataset, true_label, predicted_label,
                            confidence, p_<lop> (7 cot), model, checkpoint
  metrics.json              Accuracy / Macro-F1 / Weighted-F1 / P-R-F1 tung lop / confusion matrix,
                            tinh lai tu chinh cac file du doan tren (de doi chieu voi results.json)
  summaries/<arch>.txt      model summary (torchinfo) cua dung cau hinh da train
  params.json               so tham so tong / duoc cap nhat cua moi mang

Du lieu danh gia:
  fer_test   FER2013 test, 7.178 anh xam 48x48 (trong mien)
  raf_color  RAF-DB test, 3.068 anh mau da can mat, giu mau   (ngoai mien; chi EfficientNet)
  raf_gray   RAF-DB test, cung danh sach anh, chuyen xam        (ngoai mien)
  RAF-DB dung anh mat DA CAN CHINH san cua bo du lieu, KHONG qua detector -> 100% anh deu duoc xu ly.

Dau vao Kaggle: msambare/fer2013, shuvoalok/raf-db-dataset, <user>/emora-models (model cu cua app)
va output cua 3 kernel train (best.pth cua tung luot).
"""
import csv
import json
import os
import subprocess
import sys

import numpy as np
import torch
from torchvision import datasets

from train_classifier import (EMOTIONS, HP, INPUT, OUT, SMOKE, RafDBTest, build_model, build_tf,
                              find_dir, loader, metrics, predict)

# ten model -> (kien truc, duoi duong dan checkpoint can tim trong INPUT)
CHECKPOINTS = {
    "old_effnet": ("effnet", "efficientnet_b2_fer2013.pth"),
    "effnet_A": ("effnet", "effnet_A/best.pth"),
    "effnet_B": ("effnet", "effnet_B/best.pth"),
    "cnn_noaug": ("cnn", "cnn_noaug/best.pth"),
    "cnn_aug": ("cnn", "cnn_aug/best.pth"),
    "cnn_aug_w": ("cnn", "cnn_aug_w/best.pth"),
}


def find_ckpt(suffix):
    for root, _, files in os.walk(INPUT):
        for f in files:
            p = os.path.join(root, f)
            if p.endswith("/" + suffix):
                return p
    raise FileNotFoundError(suffix)


def image_ids(ds, root):
    """Duong dan tuong doi (vd test/angry/PrivateTest_1.jpg) cua tung anh, dung thu tu cua ds."""
    items = ds.samples if hasattr(ds, "samples") else ds.items
    return [os.path.relpath(p, root) for p, _ in items]


def save_predictions(rows, path):
    cols = ["image_id", "dataset", "true_label", "predicted_label", "confidence"] + \
           [f"p_{c}" for c in EMOTIONS] + ["model", "checkpoint"]
    with open(path, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=cols)
        wr.writeheader()
        wr.writerows(rows)


def model_summaries(out_dir):
    try:
        from torchinfo import summary
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "torchinfo"], check=False)
        try:
            from torchinfo import summary
        except ImportError:
            summary = None
    os.makedirs(out_dir, exist_ok=True)
    params = {}
    for arch, shape in (("cnn", (1, 1, 48, 48)), ("effnet", (1, 3, 260, 260))):
        m = build_model(arch, pretrained=False).eval()
        params[arch] = {"total": sum(p.numel() for p in m.parameters()),
                        "trainable": sum(p.numel() for p in m.parameters() if p.requires_grad)}
        text = str(m)
        if summary is not None:
            depth = 6 if arch == "cnn" else 4
            text = str(summary(m, input_size=shape, depth=depth, verbose=0,
                               col_names=("input_size", "output_size", "num_params", "trainable"),
                               row_settings=("var_names",))) + "\n\n" + text
        with open(os.path.join(out_dir, f"{arch}.txt"), "w") as f:
            f.write(text)
    return params


def main():
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("device:", dev, torch.cuda.get_device_name(0) if dev.type == "cuda" else "", flush=True)
    fer_root, raf_root = find_dir("train/angry"), find_dir("test/7")
    pred_dir = os.path.join(OUT, "predictions")
    os.makedirs(pred_dir, exist_ok=True)

    params = model_summaries(os.path.join(OUT, "summaries"))
    with open(os.path.join(OUT, "params.json"), "w") as f:
        json.dump(params, f, indent=2)
    print("params:", params, flush=True)

    all_metrics = {}
    for name, (arch, suffix) in CHECKPOINTS.items():
        ckpt = find_ckpt(suffix)
        model = build_model(arch, pretrained=False)
        model.load_state_dict(torch.load(ckpt, map_location="cpu"))
        model.to(dev).eval()
        ckpt_name = f"{name}.pth" if name != "old_effnet" else "efficientnet_b2_fer2013.pth (model cu)"
        rows, all_metrics[name] = [], {}

        sets = {"fer_test": datasets.ImageFolder(os.path.join(fer_root, "test"),
                                                 transform=build_tf(arch, False, False))}
        assert sets["fer_test"].classes == EMOTIONS
        if SMOKE:  # chay thu nhanh tren CPU
            sets["fer_test"].samples = sets["fer_test"].samples[::100]
        modes = {"raf_gray": True} if arch == "cnn" else {"raf_color": False, "raf_gray": True}
        for key, gray in modes.items():
            sets[key] = RafDBTest(raf_root, build_tf(arch, False, False, gray=gray))

        for key, ds in sets.items():
            y, p, _ = predict(model, loader(ds, HP[arch]["batch"], False), dev)
            all_metrics[name][key] = metrics(y, p)
            ids = image_ids(ds, fer_root if key == "fer_test" else raf_root)
            for i in range(len(y)):
                k = int(p[i].argmax())
                row = {"image_id": ids[i], "dataset": key, "true_label": EMOTIONS[int(y[i])],
                       "predicted_label": EMOTIONS[k], "confidence": round(float(p[i, k]), 5),
                       "model": name, "checkpoint": ckpt_name}
                row.update({f"p_{c}": round(float(p[i, j]), 5) for j, c in enumerate(EMOTIONS)})
                rows.append(row)
            m = all_metrics[name][key]
            print(f"{name:10s} {key:9s} n={m['n']} acc {m['accuracy']:.4f} macroF1 {m['macro_f1']:.4f}",
                  flush=True)
        save_predictions(rows, os.path.join(pred_dir, f"{name}.csv"))
        del model
        torch.cuda.empty_cache()

    with open(os.path.join(OUT, "metrics.json"), "w") as f:
        json.dump(all_metrics, f, indent=2)


if __name__ == "__main__":
    main()
