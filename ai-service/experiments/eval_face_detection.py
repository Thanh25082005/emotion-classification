"""
So sanh phat hien khuon mat: Haar Cascade (OpenCV) vs YOLOv8n (best.pt cua du an)
tren tap WIDER FACE validation CHINH THUC (3.226 anh).

YOLO cua du an duoc train tren 12.880 anh WIDER *train* -> chua tung thay tap val nay.
Chay tren Kaggle CPU de do toc do giong moi truong trien khai (may khong GPU).

Chi so (box dung khi IoU >= 0.5 voi mot mat that; mat bi danh dau 'invalid' duoc bo qua):
  - AP@0.5 (dien tich duoi duong Precision-Recall)
  - Precision / Recall / F1 tai diem van hanh (Haar: minNeighbors=5; YOLO: conf >= 0.4 nhu trong app)
  - Recall theo kich thuoc mat: nho < 32px, vua 32-96px, lon >= 96px (canh = sqrt(w*h))
  - Thoi gian xu ly / anh tren CPU
Dataset Kaggle can gan: mksaad/wider-face-a-face-detection-benchmark + dataset chua best.pt
"""
import json
import os
import subprocess
import sys
import time

import cv2
import numpy as np

CV2_DEFAULT_THREADS = cv2.getNumThreads()  # Ultralytics goi cv2.setNumThreads(0) khi import -> Haar chi con 1 luong
SMOKE = os.environ.get("SMOKE") == "1"
INPUT = os.environ.get("INPUT_ROOT", "/kaggle/input")

try:
    from ultralytics import YOLO
except ImportError:
    # Kernel Kaggle co the khong co internet -> cai tu cac file .whl co san trong dataset dinh kem
    wheels = next((r for r, _, fs in os.walk(INPUT) if any(f.startswith("ultralytics-") for f in fs)), None)
    cmd = [sys.executable, "-m", "pip", "install", "-q"]
    cmd += ["--no-index", "--find-links", wheels] if wheels else []
    subprocess.run(cmd + ["ultralytics"], check=True)
    from ultralytics import YOLO
OUT = os.environ.get("OUT_DIR", "/kaggle/working")
IOU_THR = 0.5
YOLO_CONF_APP = 0.4
HAAR_PARAMS = dict(scaleFactor=1.1, minNeighbors=5, minSize=(24, 24))
SIZE_BUCKETS = [("small", 0, 32), ("medium", 32, 96), ("large", 96, 1e9)]


def find_file(name):
    for root, _, files in os.walk(INPUT):
        if name in files:
            return os.path.join(root, name)
    raise FileNotFoundError(name)


def find_val_images():
    for root, dirs, _ in os.walk(INPUT):
        if os.path.basename(root) == "images" and "WIDER_val" in root and any(d.startswith("0--") for d in dirs):
            return root
    raise FileNotFoundError("WIDER_val/images")


def parse_gt(path):
    """wider_face_val_bbx_gt.txt -> [(ten_anh, box_hop_le[n,4], box_invalid[m,4])], box dang x1y1x2y2."""
    lines = [l.strip() for l in open(path) if l.strip()]
    out, i = [], 0
    while i < len(lines):
        name, n = lines[i], int(lines[i + 1])
        rows = lines[i + 2:i + 2 + max(n, 1)]
        i += 2 + max(n, 1)
        valid, invalid = [], []
        for r in rows[:n]:
            v = [int(x) for x in r.split()[:10]]
            x, y, w, h, inv = v[0], v[1], v[2], v[3], v[7]
            if w <= 0 or h <= 0:
                continue
            (invalid if inv == 1 else valid).append([x, y, x + w, y + h])
        out.append((name, np.array(valid, float).reshape(-1, 4), np.array(invalid, float).reshape(-1, 4)))
    return out


def iou(a, b):
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)))
    x1 = np.maximum(a[:, None, 0], b[None, :, 0])
    y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2])
    y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area_a = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    area_b = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return inter / (area_a[:, None] + area_b[None, :] - inter + 1e-9)


def match(records, score_thr):
    """Ghep box du doan voi mat that theo thu tu diem giam dan (kieu VOC).
    records: list dict(valid, invalid, boxes, scores). Tra ve (tp, fp, scores, matched_flags)."""
    dets = []
    for k, r in enumerate(records):
        for j in np.where(r["scores"] >= score_thr)[0]:
            dets.append((r["scores"][j], k, j))
    dets.sort(key=lambda d: -d[0])
    matched = [np.zeros(len(r["valid"]), bool) for r in records]
    ious_v = [iou(r["boxes"], r["valid"]) for r in records]
    ious_i = [iou(r["boxes"], r["invalid"]) for r in records]
    tp, fp, sc = [], [], []
    for s, k, j in dets:
        iv = ious_v[k][j] if ious_v[k].shape[1] else np.zeros(0)
        best = int(iv.argmax()) if len(iv) else -1
        if best >= 0 and iv[best] >= IOU_THR and not matched[k][best]:
            matched[k][best] = True
            tp.append(1), fp.append(0), sc.append(s)
        elif best >= 0 and iv[best] >= IOU_THR:
            tp.append(0), fp.append(1), sc.append(s)  # trung lap
        elif ious_i[k].shape[1] and ious_i[k][j].max() >= IOU_THR:
            continue  # trung vung 'invalid' -> bo qua, khong tinh dung/sai
        else:
            tp.append(0), fp.append(1), sc.append(s)
    return np.array(tp), np.array(fp), np.array(sc), matched


def average_precision(tp, fp, n_gt):
    if len(tp) == 0:
        return 0.0, np.zeros(1), np.zeros(1)
    ctp, cfp = np.cumsum(tp), np.cumsum(fp)
    rec = ctp / max(n_gt, 1)
    prec = ctp / np.maximum(ctp + cfp, 1e-9)
    mrec = np.concatenate([[0], rec, [rec[-1]]])
    mpre = np.concatenate([[1], prec, [0]])
    for i in range(len(mpre) - 2, -1, -1):
        mpre[i] = max(mpre[i], mpre[i + 1])
    idx = np.where(mrec[1:] != mrec[:-1])[0]
    return float(np.sum((mrec[idx + 1] - mrec[idx]) * mpre[idx + 1])), rec, prec


def summarize(records, score_thr, all_thr):
    n_gt = sum(len(r["valid"]) for r in records)
    tp, fp, _, _ = match(records, all_thr)
    ap, rec, prec = average_precision(tp, fp, n_gt)
    tp_o, fp_o, _, matched = match(records, score_thr)
    TP, FP = int(tp_o.sum()), int(fp_o.sum())
    P = TP / max(TP + FP, 1)
    R = TP / max(n_gt, 1)
    sizes = np.concatenate([np.sqrt((r["valid"][:, 2] - r["valid"][:, 0]) * (r["valid"][:, 3] - r["valid"][:, 1]))
                            for r in records if len(r["valid"])] or [np.zeros(0)])
    hit = np.concatenate([m for m, r in zip(matched, records) if len(r["valid"])] or [np.zeros(0, bool)])
    by_size = {}
    for name, lo, hi in SIZE_BUCKETS:
        sel = (sizes >= lo) & (sizes < hi)
        by_size[name] = {"faces": int(sel.sum()), "recall": float(hit[sel].mean()) if sel.any() else None}
    return {
        "faces_gt": int(n_gt), "AP50": ap, "TP": TP, "FP": FP, "FN": int(n_gt - TP),
        "precision": P, "recall": R, "f1": 2 * P * R / max(P + R, 1e-9),
        "recall_by_size": by_size, "_curve": (rec[:: max(1, len(rec) // 400)].tolist(),
                                              prec[:: max(1, len(prec) // 400)].tolist()),
    }


def haar_detect(cascade, img):
    gray = cv2.equalizeHist(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    rects, _, weights = cascade.detectMultiScale3(gray, outputRejectLevels=True, **HAAR_PARAMS)
    if len(rects) == 0:
        return np.zeros((0, 4)), np.zeros(0)
    r = np.array(rects, float).reshape(-1, 4)
    return np.c_[r[:, 0], r[:, 1], r[:, 0] + r[:, 2], r[:, 1] + r[:, 3]], np.array(weights, float).reshape(-1)


def yolo_detect(model, img, conf):
    res = model.predict(img, imgsz=640, conf=conf, iou=0.7, verbose=False, device="cpu")[0]
    return res.boxes.xyxy.cpu().numpy().astype(float), res.boxes.conf.cpu().numpy().astype(float)


def draw(img, gt, boxes, color, label):
    vis = img.copy()
    for b in gt.astype(int):
        cv2.rectangle(vis, (b[0], b[1]), (b[2], b[3]), (0, 200, 0), 1)
    for b in boxes.astype(int):
        cv2.rectangle(vis, (b[0], b[1]), (b[2], b[3]), color, 2)
    cv2.putText(vis, f"{label}: {len(boxes)} mat", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2)
    return vis


def main():
    os.makedirs(OUT, exist_ok=True)
    gt = parse_gt(find_file("wider_face_val_bbx_gt.txt"))
    img_root = find_val_images()
    if SMOKE:
        gt = gt[:3]
    print(f"WIDER val: {len(gt)} anh, {sum(len(v) for _, v, _ in gt)} mat hop le | anh: {img_root}", flush=True)

    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    yolo = YOLO(find_file("best.pt"))
    yolo.predict(np.zeros((640, 640, 3), np.uint8), verbose=False, device="cpu")  # khoi dong
    cv2.setNumThreads(CV2_DEFAULT_THREADS)  # cho Haar dung du luong nhu YOLO (PyTorch), de so thoi gian cong bang

    rec_h, rec_y, t_h, t_y = [], [], [], []
    samples = []
    for k, (name, valid, invalid) in enumerate(gt):
        img = cv2.imread(os.path.join(img_root, name))
        t0 = time.perf_counter()
        hb, hs = haar_detect(cascade, img)
        t_h.append(time.perf_counter() - t0)
        t0 = time.perf_counter()
        yb, ys = yolo_detect(yolo, img, 0.001)
        t_y.append(time.perf_counter() - t0)
        rec_h.append(dict(valid=valid, invalid=invalid, boxes=hb, scores=hs))
        rec_y.append(dict(valid=valid, invalid=invalid, boxes=yb, scores=ys))
        big = np.sqrt((valid[:, 2] - valid[:, 0]) * (valid[:, 3] - valid[:, 1])) if len(valid) else np.zeros(0)
        if len(samples) < 8 and 1 <= len(valid) <= 6 and (big >= 64).all() and k % 7 == 0:
            samples.append(k)
        if (k + 1) % 250 == 0:
            print(f"  {k + 1}/{len(gt)} anh | Haar {np.mean(t_h) * 1000:.0f} ms | YOLO {np.mean(t_y) * 1000:.0f} ms",
                  flush=True)

    res = {
        "dataset": "WIDER FACE val (chinh thuc)", "images": len(gt), "iou_thr": IOU_THR,
        "haar": summarize(rec_h, -1e9, -1e9), "yolo": summarize(rec_y, YOLO_CONF_APP, 0.001),
        "timing": {"opencv_threads": cv2.getNumThreads(), "cpu_count": os.cpu_count(),
                   "note": "chua gom imread; YOLO do voi conf 0.001 (de tinh AP)"},
    }
    res["haar"].update(params=HAAR_PARAMS | {"minSize": list(HAAR_PARAMS["minSize"])},
                       ms_per_image=float(np.mean(t_h) * 1000))
    res["yolo"].update(params={"imgsz": 640, "conf_app": YOLO_CONF_APP, "iou_nms": 0.7},
                       ms_per_image=float(np.mean(t_y) * 1000))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 5))
    for key, lab in (("haar", "Haar Cascade"), ("yolo", "YOLOv8n")):
        r, p = res[key].pop("_curve")
        ax.plot(r, p, label=f"{lab} (AP50 = {res[key]['AP50']:.3f})")
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.set_title("WIDER FACE val - đường Precision-Recall (IoU 0.5)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "pr_curve_detection.png"), dpi=130)
    plt.close(fig)

    os.makedirs(os.path.join(OUT, "samples"), exist_ok=True)
    for k in samples:
        name, valid, _ = gt[k]
        img = cv2.imread(os.path.join(img_root, name))
        hb = rec_h[k]["boxes"]
        yb = rec_y[k]["boxes"][rec_y[k]["scores"] >= YOLO_CONF_APP]
        vis = np.hstack([draw(img, valid, hb, (0, 0, 255), "Haar"), draw(img, valid, yb, (255, 120, 0), "YOLO")])
        cv2.imwrite(os.path.join(OUT, "samples", os.path.basename(name)), vis)

    with open(os.path.join(OUT, "detection_results.json"), "w") as f:
        json.dump(res, f, indent=2)
    for key in ("haar", "yolo"):
        r = res[key]
        print(f"{key:5s} AP50 {r['AP50']:.3f} | P {r['precision']:.3f} R {r['recall']:.3f} F1 {r['f1']:.3f} | "
              f"recall nho/vua/lon " + "/".join(f"{v['recall']:.3f}" if v["recall"] is not None else "-"
                                                for v in r["recall_by_size"].values())
              + f" | {r['ms_per_image']:.0f} ms/anh")


if __name__ == "__main__":
    main()
