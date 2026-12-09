"""
Tao bang (CSV) + hinh (PNG 220 dpi, kem SVG voi bieu do) cho thu muc report_assets/ (ban giao bao cao).
Chi ve hinh va suy luan vai anh -> chay CPU nhe. Moi so lieu lay tu file ket qua goc, khong nhap tay.

Dau vao:
  --fer / --raf       FER2013 (train/, test/) va RAF-DB (test/1..7)
  --eval              output cua report_eval.py (predictions/, metrics.json, summaries/, params.json)
  --rt                output cua benchmark_realtime.py (+ --video, --segments da dung khi do)
  --wider-img/--wider-gt  vai anh WIDER FACE val + file GT (hinh Haar vs YOLO)
Vi du: xem report_assets/README.md
"""
import argparse
import csv
import glob
import json
import os
import shutil
import sys

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch, Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

EMOTIONS = ["angry", "disgust", "fear", "happy", "neutral", "sad", "surprise"]
RAF_LABELS = {"1": "surprise", "2": "fear", "3": "disgust", "4": "happy", "5": "sad", "6": "angry", "7": "neutral"}
RAF_NAMES = {"1": "Surprise", "2": "Fear", "3": "Disgust", "4": "Happiness", "5": "Sadness", "6": "Anger", "7": "Neutral"}

# ---- phong cach chung (bang mau da kiem tra bang validator: an toan mu mau, nhan truc tiep) ----
INK, INK2, GRID, AXIS, SURF = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
OURS, BASE, AQUA, VIOLET, MUTED = "#257de0", "#f47230", "#00b894", "#6a4ce2", "#b3b3b3"
GOOD, WARN, CRIT = "#0aac23", "#fbb315", "#dc3c3d"
SEQ = LinearSegmentedColormap.from_list("seq_blue", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
EMO_COLOR = {"happy": "#f5b331", "sad": "#4f8cff", "angry": "#f05252", "fear": "#a78bfa",
             "surprise": "#fb8a3c", "disgust": "#34d399", "neutral": "#94a3b8"}  # = frontend/src/lib/emotions.js
MODEL_NAME = {"cnn_noaug": "CNN tự xây · không aug", "cnn_aug": "CNN tự xây · aug", "cnn_aug_w": "CNN tự xây · aug + W-CE",
              "effnet_A": "EfficientNet-B2 · aug", "effnet_B": "EfficientNet-B2 · aug + W-CE",
              "old_effnet": "EfficientNet-B2 cũ (notebook)"}

plt.rcParams.update({
    "font.family": ["Noto Sans", "DejaVu Sans"], "font.size": 10, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.linewidth": 0.8, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "xtick.color": INK2, "ytick.color": INK2,
    "xtick.major.size": 0, "ytick.major.size": 0, "axes.titlesize": 11.5, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.titlepad": 10, "legend.frameon": False, "legend.fontsize": 9,
    "lines.linewidth": 2, "lines.solid_capstyle": "round", "savefig.dpi": 220, "savefig.bbox": "tight",
    "savefig.pad_inches": 0.15, "svg.fonttype": "path", "figure.facecolor": SURF,
    "figure.subplot.left": 0.035, "figure.subplot.right": 0.99,
})


def vn(x, d=3):
    """So thap phan kieu Viet Nam (dau phay)."""
    return f"{x:.{d}f}".replace(".", ",")


class CommaFormatter(matplotlib.ticker.ScalarFormatter):
    """Nhan truc so kieu Viet Nam: 0,25 thay cho 0.25."""
    def __call__(self, x, pos=None):
        return super().__call__(x, pos).replace(".", ",").replace("-", "−")


def save(fig, path, svg=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for a in fig.axes:
        for ax in (a.xaxis, a.yaxis):
            if type(ax.get_major_formatter()) is matplotlib.ticker.ScalarFormatter:
                ax.set_major_formatter(CommaFormatter())
    _place_suptitle(fig)
    fig.savefig(path + ".png")
    if svg:
        fig.savefig(path + ".svg")
    plt.close(fig)
    print("  +", os.path.relpath(path, REPO) + (".png/.svg" if svg else ".png"))


def write_csv(path, rows, cols=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    cols = cols or list(rows[0].keys())
    with open(path, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=cols)
        wr.writeheader()
        wr.writerows(rows)
    print("  +", os.path.relpath(path, REPO))


def suptitle(fig, title, sub=None, y=None):
    """Ghi nho tieu de; vi tri duoc tinh luc save() theo bbox thuc cua cac o (khong chong len tieu de o)."""
    fig._sup = (title, sub)


def _place_suptitle(fig):
    if not getattr(fig, "_sup", None):
        return
    title, sub = fig._sup
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    boxes = [a.get_tightbbox(r) for a in fig.axes if a.get_visible()]
    boxes += [lg.get_window_extent(r) for lg in fig.legends]
    boxes = [b for b in boxes if b is not None]
    inv = fig.transFigure.inverted()
    x0 = inv.transform((min(b.x0 for b in boxes), 0))[0]
    y1 = inv.transform((0, max(b.y1 for b in boxes)))[1]
    tr = matplotlib.transforms.offset_copy(fig.transFigure, fig=fig, y=10, units="points")
    gap = 10
    if sub:
        t = fig.text(x0, y1, sub, fontsize=9.5, color=INK2, ha="left", va="bottom", transform=tr)
        h = t.get_window_extent(r).height * 72 / fig.dpi
        gap += h + 3
    fig.text(x0, y1, title, fontsize=13.5, fontweight="bold", ha="left", va="bottom",
             transform=matplotlib.transforms.offset_copy(fig.transFigure, fig=fig, y=gap, units="points"))
    fig._sup = None


def read_csv(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def fer_split(fer):
    """Tach train/val GIONG HET train_classifier.py: ImageFolder + stratified 10%, seed 42."""
    from sklearn.model_selection import train_test_split
    from torchvision import datasets
    base = datasets.ImageFolder(os.path.join(fer, "train"))
    assert base.classes == EMOTIONS
    t = np.array(base.targets)
    tr, va = train_test_split(np.arange(len(t)), test_size=0.1, stratify=t, random_state=42)
    test = datasets.ImageFolder(os.path.join(fer, "test"))
    return base, t, tr, va, np.array(test.targets)


# ============================================================================ 1. PIPELINE
def box(ax, x, y, w, h, title, sub, accent, fs=9.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.12", lw=1, ec="#d9d9d9", fc="#fafafa"))
    ax.add_patch(Rectangle((x, y + 0.08), 0.05, h - 0.16, color=accent, lw=0))
    ax.text(x + 0.16, y + h - 0.22, title, fontsize=fs + 0.6, fontweight="bold", va="top", color=INK)
    ax.text(x + 0.16, y + h - 0.62, sub, fontsize=fs - 0.6, va="top", color=INK2, linespacing=1.4)


def fig_pipeline_overview(out):
    fig = plt.figure(figsize=(15, 4.6))
    ax = fig.add_axes([0, 0, 1, 0.9])
    ax.set_xlim(0, 30.6)
    ax.set_ylim(0.4, 8.1)
    ax.axis("off")
    lanes = [
        (4.6, OURS, "Hệ thống đề xuất · YOLOv8n + EfficientNet-B2", [
            ("Khung hình", "BGR, vd 1280×720\n(webcam / ảnh / video)"),
            ("Phát hiện mặt", "YOLOv8n ONNX\nletterbox 640×640\nconf ≥ 0,4 · NMS IoU 0,7"),
            ("Cắt ROI vuông", "cạnh = cạnh dài của box\ncùng tâm, cắt theo biên\n(box YOLO cao ~1,4× rộng)"),
            ("Tiền xử lý", "BGR → xám → 3 kênh\nresize 260×260\n÷255 · chuẩn hoá ImageNet"),
            ("Phân lớp", "EfficientNet-B2 ONNX\n7,71 tr tham số\n(ImageNet → FER2013)"),
            ("Kết quả", "softmax 7 lớp\nnhãn = argmax\nscore = xác suất")]),
        (0.6, BASE, "Baseline · Haar Cascade + CNN tự xây", [
            ("Khung hình", "BGR, cùng nguồn\nvới hệ thống đề xuất"),
            ("Phát hiện mặt", "Haar Cascade (OpenCV)\nxám + cân bằng histogram\nscale 1,1 · minNeighbors 5"),
            ("Cắt ROI", "frame[y1:y2, x1:x2]\nmỗi mặt một ROI"),
            ("Tiền xử lý", "BGR → xám (1 kênh)\nresize 48×48\n(x/255 − 0,5) / 0,5"),
            ("Phân lớp", "CNN tự xây ONNX\n7,05 tr tham số\n(train từ đầu)"),
            ("Kết quả", "softmax 7 lớp\nnhãn = argmax\nscore = xác suất")]),
    ]
    bw, gap = 4.25, 0.83
    for y0, color, name, steps in lanes:
        ax.text(0.05, y0 + 2.95, name, fontsize=11.5, fontweight="bold", color=INK)
        ax.add_patch(Rectangle((0.05, y0 + 2.72), 0.9, 0.08, color=color, lw=0))
        for i, (t, s) in enumerate(steps):
            x = 0.05 + i * (bw + gap)
            box(ax, x, y0, bw, 2.45, t, s, color)
            if i < len(steps) - 1:
                ax.annotate("", xy=(x + bw + gap - 0.08, y0 + 1.22), xytext=(x + bw + 0.08, y0 + 1.22),
                            arrowprops=dict(arrowstyle="-|>", color="#8c8c8c", lw=1.3, mutation_scale=12))
    suptitle(fig, "Luồng nhận diện biểu cảm của hai hệ thống",
             "Cùng một khung hình đi qua 4 bước: phát hiện mặt → cắt ROI → tiền xử lý → phân lớp 7 biểu cảm", y=0.95)
    save(fig, os.path.join(out, "fig01_pipeline_overview"))


def fig_pipeline_steps(out, frame_bgr, source_note):
    from realtime_emotion import EmotionPipeline, preprocess_face, softmax, square_crop
    M = os.path.join(REPO, "ai-service", "models")
    p = EmotionPipeline(os.path.join(M, "face_yolo.onnx"), os.path.join(M, "emotion_effnet.onnx"))
    r = p.detector(frame_bgr, conf=p.conf, verbose=False)[0]
    xyxy, confs = r.boxes.xyxy.cpu().numpy().astype(int), r.boxes.conf.cpu().numpy()
    k = int(np.argmax((xyxy[:, 2] - xyxy[:, 0]) * (xyxy[:, 3] - xyxy[:, 1])))
    x1, y1, x2, y2 = xyxy[k]
    roi = square_crop(frame_bgr, (x1, y1, x2, y2))
    side = max(x2 - x1, y2 - y1)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    g260 = cv2.resize(gray, (260, 260))
    tensor = preprocess_face(roi)
    probs = softmax(p.classifier.run(None, {p.in_name: tensor})[0][0])
    H, W = frame_bgr.shape[:2]

    fig = plt.figure(figsize=(17, 4.4))
    gs = fig.add_gridspec(1, 5, width_ratios=[1.05, 1, 1, 1, 1.15], wspace=0.25)
    axs = [fig.add_subplot(gs[0, i]) for i in range(5)]
    for a in axs[:4]:
        a.axis("off")
    axs[0].imshow(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
    axs[0].set_xlim(W * 0.24, W * 0.76)  # chi bo bot nen trang hai ben de nhin ro mat
    axs[0].set_ylim(H, 0)
    axs[0].add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fill=False, ec=OURS, lw=2.2))
    axs[0].add_patch(Rectangle((cx - side / 2, cy - side / 2), side, side, fill=False, ec=INK, lw=1.4, ls=(0, (4, 3))))
    axs[0].text(x1, y1 - 12, f" face {vn(confs[k], 2)} ", color="white", fontsize=9, va="bottom",
                bbox=dict(boxstyle="round,pad=0.25", fc=OURS, ec="none"))
    axs[0].set_title(f"① Khung gốc {W}×{H}\nbox {x2 - x1}×{y2 - y1} · vuông {side}×{side}", fontsize=10)
    axs[1].imshow(cv2.cvtColor(roi, cv2.COLOR_BGR2RGB))
    axs[1].set_title(f"② ROI vuông sau khi cắt\n{roi.shape[1]}×{roi.shape[0]} px · màu BGR", fontsize=10)
    axs[2].imshow(gray, cmap="gray", vmin=0, vmax=255)
    axs[2].set_title(f"③ Chuyển xám\n{gray.shape[1]}×{gray.shape[0]} px · 1 kênh", fontsize=10)
    axs[3].imshow(g260, cmap="gray", vmin=0, vmax=255)
    axs[3].set_title("④ Resize 260×260, lặp 3 kênh\n÷255 → chuẩn hoá ImageNet", fontsize=10)
    axs[3].text(0.5, -0.05, f"tensor vào model 1×3×260×260\nsau chuẩn hoá: mean {vn(tensor.mean(), 2)} · std {vn(tensor.std(), 2)}",
                transform=axs[3].transAxes, ha="center", va="top", fontsize=8.5, color=INK2)
    a = axs[4]
    a.set_box_aspect(1)
    order = np.argsort(probs)
    a.barh(range(7), probs[order], height=0.62, color=[OURS if i == order[-1] else "#cfd8e3" for i in order], lw=0)
    a.set_yticks(range(7), [EMOTIONS[i] for i in order])
    a.set_xlim(0, 1.18)
    a.set_xticks([0, 0.5, 1], ["0", "0,5", "1"])
    a.grid(axis="y", visible=False)
    for j, i in enumerate(order):
        a.text(probs[i] + 0.02, j, f"{vn(probs[i] * 100, 1)}%", va="center", fontsize=8.5, color=INK if j == 6 else INK2)
    a.set_title(f"⑤ Softmax 7 lớp\nnhãn: {EMOTIONS[order[-1]]} · {probs[order[-1]] * 100:.1f}%".replace(".", ","), fontsize=10)
    suptitle(fig, "Các bước xử lý trên cùng một khung hình (hệ thống đề xuất)", source_note, y=0.98)
    save(fig, os.path.join(out, "fig02_pipeline_steps"), svg=False)
    return {"frame_size": [W, H], "box": [int(x1), int(y1), int(x2), int(y2)], "det_conf": float(confs[k]),
            "roi_size": [int(roi.shape[1]), int(roi.shape[0])], "pred": EMOTIONS[int(order[-1])],
            "probs": {e: float(probs[i]) for i, e in enumerate(EMOTIONS)}}


def pipeline_config(out):
    rows = []
    sysA, sysB = "YOLOv8n + EfficientNet-B2", "Haar Cascade + CNN tự xây"
    for system, steps in (
        (sysA, [
            ("Đọc khung", "Khung BGR uint8 (OpenCV)", "-", "ai-service/realtime_emotion.py · EmotionPipeline.predict"),
            ("Phát hiện mặt", "YOLOv8n ONNX qua Ultralytics", "letterbox 640×640; conf ≥ 0,4; NMS IoU 0,7; 1 lớp face",
             "models/face_yolo.onnx (từ models/best.pt)"),
            ("Cắt ROI", "square_crop: hình vuông cùng tâm box, cạnh = max(w, h), cắt theo biên khung", "box trả về giao diện vẫn là box YOLO gốc", "realtime_emotion.square_crop"),
            ("Chuyển xám", "cv2.COLOR_BGR2GRAY", "1 kênh", "realtime_emotion.preprocess_face"),
            ("Resize", "cv2.resize", "260×260", "preprocess_face"),
            ("Lặp 3 kênh", "cv2.COLOR_GRAY2RGB", "260×260×3", "preprocess_face"),
            ("Chia 255", "float32 / 255", "[0, 1]", "preprocess_face"),
            ("Chuẩn hoá", "(x − mean) / std", "mean (0,485; 0,456; 0,406), std (0,229; 0,224; 0,225)", "preprocess_face"),
            ("Phân lớp", "EfficientNet-B2 ONNX, NCHW 1×3×260×260", "softmax 7 lớp; nhãn = argmax",
             "models/emotion_effnet.onnx (từ efficientnet_b2_fer2013.pth = effnet_B)")]),
        (sysB, [
            ("Đọc khung", "Khung BGR uint8 (OpenCV)", "-", "ai-service/experiments/benchmark_realtime.py · Baseline"),
            ("Phát hiện mặt", "Haar Cascade haarcascade_frontalface_default.xml",
             "xám + equalizeHist; scaleFactor 1,1; minNeighbors 5; minSize 24×24", "Baseline.detect"),
            ("Cắt ROI", "frame[y1:y2, x1:x2]", "không thêm lề", "benchmark_realtime.run"),
            ("Chuyển xám", "cv2.COLOR_BGR2GRAY", "1 kênh", "Baseline.classify"),
            ("Resize", "cv2.resize", "48×48", "Baseline.classify"),
            ("Chuẩn hoá", "(x/255 − 0,5) / 0,5", "[−1, 1]", "Baseline.classify"),
            ("Phân lớp", "CNN tự xây ONNX, NCHW 1×1×48×48", "softmax 7 lớp; nhãn = argmax",
             "experiments/checkpoints/cnn_aug_w.onnx (từ cnn_aug_w.pth)")]),
    ):
        for i, (step, op, param, ref) in enumerate(steps, 1):
            rows.append({"system": system, "order": i, "step": step, "operation": op, "parameters": param, "code_or_checkpoint": ref})
    write_csv(os.path.join(out, "pipeline_config.csv"), rows)


def raf_color_gray(out, ev, raf):
    rows = []
    for m in ("old_effnet", "effnet_A", "effnet_B", "cnn_noaug", "cnn_aug", "cnn_aug_w"):
        for mode in ("raf_color", "raf_gray"):
            if mode in ev["metrics"][m]:
                r = ev["metrics"][m][mode]
                rows.append({"model": m, "mode": "màu" if mode == "raf_color" else "xám", "images": 3068,
                             "processed": r["n"], "accuracy": round(r["accuracy"], 4), "macro_f1": round(r["macro_f1"], 4),
                             "weighted_f1": round(r["weighted_f1"], 4),
                             "roi": "ảnh mặt đã căn chỉnh của RAF-DB (aligned 100×100), không qua detector"})
    write_csv(os.path.join(out, "raf_color_vs_gray.csv"), rows)

    pr = read_csv(os.path.join(ev["dir"], "predictions", "effnet_B.csv"))
    col = {r["image_id"]: r for r in pr if r["dataset"] == "raf_color"}
    gry = {r["image_id"]: r for r in pr if r["dataset"] == "raf_gray"}
    changed = []
    for iid, c in col.items():
        g = gry[iid]
        if c["predicted_label"] != g["predicted_label"]:
            changed.append({"image_id": iid, "true_label": c["true_label"], "pred_color": c["predicted_label"],
                            "conf_color": c["confidence"], "pred_gray": g["predicted_label"], "conf_gray": g["confidence"],
                            "color_correct": int(c["predicted_label"] == c["true_label"]),
                            "gray_correct": int(g["predicted_label"] == g["true_label"])})
    write_csv(os.path.join(out, "raf_color_vs_gray_changed_effnet_B.csv"), changed)
    fixed = sorted([r for r in changed if r["gray_correct"] and not r["color_correct"]],
                   key=lambda r: -float(r["conf_gray"]))
    broke = sorted([r for r in changed if r["color_correct"] and not r["gray_correct"]],
                   key=lambda r: -float(r["conf_color"]))
    # chon da dang nhan that cho hinh: 6 anh "xam sua dung" + 2 anh "xam lam sai"
    pick, seen = [], set()
    for r in fixed:
        if r["true_label"] not in seen and len(pick) < 6:
            pick.append(r)
            seen.add(r["true_label"])
    pick += broke[:2]
    fig, axs = plt.subplots(2, 4, figsize=(14, 4.9))
    for a, r in zip(axs.flat, pick):
        img = cv2.imread(os.path.join(raf, r["image_id"]))
        rgb = cv2.cvtColor(cv2.resize(img, (200, 200), interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2RGB)
        g = cv2.cvtColor(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
        a.imshow(np.hstack([rgb, np.full((200, 6, 3), 255, np.uint8), g]))
        a.axis("off")
        ok_c, ok_g = r["color_correct"], r["gray_correct"]
        a.set_title(f"nhãn thật: {r['true_label']}", fontsize=10.5, loc="center")
        a.text(0.25, -0.04, f"{'✓' if ok_c else '✗'} màu: {r['pred_color']} {float(r['conf_color']) * 100:.0f}%",
               transform=a.transAxes, ha="center", va="top", fontsize=9.5, color=GOOD if ok_c else CRIT)
        a.text(0.75, -0.04, f"{'✓' if ok_g else '✗'} xám: {r['pred_gray']} {float(r['conf_gray']) * 100:.0f}%",
               transform=a.transAxes, ha="center", va="top", fontsize=9.5, color=GOOD if ok_g else CRIT)
    for a in list(axs.flat)[len(pick):]:
        a.axis("off")
    n_fix, n_brk = len(fixed), len(broke)
    suptitle(fig, "Cùng checkpoint effnet_B, cùng ảnh RAF-DB: dự đoán khi giữ màu và khi chuyển xám",
             f"{len(changed)}/3.068 ảnh đổi nhãn giữa hai chế độ · {n_fix} ảnh chỉ đúng khi xám, {n_brk} ảnh chỉ đúng khi giữ màu · "
             "6 ảnh đầu: chuyển xám sửa thành đúng · 2 ảnh cuối: chuyển xám làm sai", y=0.93)
    fig.subplots_adjust(hspace=0.42, wspace=0.08, top=0.9, bottom=0.08)
    save(fig, os.path.join(out, "fig03_raf_color_vs_gray_examples"), svg=False)
    return {"changed": len(changed), "fixed_by_gray": n_fix, "broken_by_gray": n_brk}


# ============================================================================ 2. MO HINH
def models_section(out, ev, results_dir):
    shutil.copy(os.path.join(ev["dir"], "summaries", "cnn.txt"), os.path.join(out, "cnn_summary.txt"))
    shutil.copy(os.path.join(ev["dir"], "summaries", "effnet.txt"), os.path.join(out, "effnet_b2_summary.txt"))
    print("  + report_assets/02_models/cnn_summary.txt, effnet_b2_summary.txt")
    pa = ev["params"]
    write_csv(os.path.join(out, "params.csv"), [
        {"model": "CNN tự xây (EmotionCNN)", "input": "1×48×48 (xám)", "pretrained": "không (khởi tạo ngẫu nhiên)",
         "total_params": pa["cnn"]["total"], "trainable_params": pa["cnn"]["trainable"],
         "head": "Flatten 4608 → Linear 512 (no bias) → BN1d → ReLU → Dropout 0,5 → Linear 7"},
        {"model": "EfficientNet-B2 (torchvision)", "input": "3×260×260 (xám lặp 3 kênh)",
         "pretrained": "ImageNet-1K, torchvision IMAGENET1K_V1 (efficientnet_b2_rwightman-c35c1473.pth)",
         "total_params": pa["effnet"]["total"], "trainable_params": pa["effnet"]["trainable"],
         "head": "AdaptiveAvgPool → Dropout 0,3 → Dropout 0,5 → Linear 1408 → 7 (fine-tune toàn mạng)"}])
    hp = {"effnet": "260 / 64 / 1e-3 / 1e-4 / 60 / 7 / 3", "cnn": "48 / 64 / 1e-3 / 1e-4 / 80 / 10 / 4"}
    rows = []
    for run in ("cnn_noaug", "cnn_aug", "cnn_aug_w", "effnet_A", "effnet_B"):
        j = json.load(open(os.path.join(results_dir, run, "results.json")))
        c, h = j["config"], j["hyper"]
        rows.append({
            "run": run, "architecture": "EfficientNet-B2" if c["arch"] == "effnet" else "CNN tự xây",
            "input": f"{h['size']}×{h['size']}", "augmentation": "có" if c["aug"] else "không",
            "loss": "Weighted Cross-Entropy" if c["class_weight"] else "Cross-Entropy",
            "optimizer": "Adam", "lr": h["lr"], "batch_size": h["batch"], "weight_decay": h["wd"],
            "scheduler": f"ReduceLROnPlateau(val loss, factor 0,1, patience {h['sched_patience']})",
            "early_stopping": f"val loss, patience {h['patience']}", "max_epochs": h["epochs"],
            "checkpoint_rule": "val Macro-F1 cao nhất", "validation": "10% train, phân tầng, seed 42 (độc lập với test)",
            "mixed_precision": "có (AMP fp16)", "hardware": "Kaggle GPU Tesla T4",
            "best_epoch": j["best_epoch"], "epochs_run": j["epochs_run"], "train_minutes": j["train_minutes"],
            "best_val_macro_f1": round(j["best_val_macro_f1"], 4)})
    rows.append({"run": "old_effnet", "architecture": "EfficientNet-B2", "input": "260×260", "augmentation": "có",
                 "loss": "Cross-Entropy", "optimizer": "Adam", "lr": 1e-3, "batch_size": 64, "weight_decay": 1e-4,
                 "scheduler": "ReduceLROnPlateau(TEST loss, factor 0,1, patience 3)", "early_stopping": "TEST loss, patience 7",
                 "max_epochs": 100, "checkpoint_rule": "TEST accuracy cao nhất (lạc quan)",
                 "validation": "không có — dùng tập test làm validation", "mixed_precision": "không rõ",
                 "hardware": "Kaggle GPU (notebook efficientnet-b02.ipynb)", "best_epoch": "", "epochs_run": "",
                 "train_minutes": "", "best_val_macro_f1": ""})
    write_csv(os.path.join(out, "training_config.csv"), rows)
    return hp


# ============================================================================ 3. DU LIEU & HUAN LUYEN
def data_section(out, fer, raf, results_dir):
    base, t, tr, va, te = fer_split(fer)
    rows = []
    for split, idx in (("train", t[tr]), ("val", t[va]), ("test", te)):
        cnt = np.bincount(idx, minlength=7)
        for c, n in zip(EMOTIONS, cnt):
            rows.append({"split": split, "class_name": c, "count": int(n), "percentage": round(100 * n / cnt.sum(), 2)})
    write_csv(os.path.join(out, "class_distribution.csv"), rows)
    log_train = [3596, 392, 3687, 6493, 4469, 4347, 2854]  # dong in trong log Kaggle
    assert list(np.bincount(t[tr], minlength=7)) == log_train, "tach train/val lech voi luc train"

    cnt_tr = np.bincount(t[tr], minlength=7)
    w = np.sqrt(cnt_tr.sum() / (7 * cnt_tr))
    w = w / w.mean()
    write_csv(os.path.join(out, "class_weights.csv"), [
        {"class_name": c, "n_train": int(n), "raw_weight_sqrt_N_over_K_nc": round(float(np.sqrt(cnt_tr.sum() / (7 * n))), 4),
         "weight_normalized_mean1": round(float(x), 4)} for c, n, x in zip(EMOTIONS, cnt_tr, w)])
    raf_rows = []
    for k, name in RAF_NAMES.items():
        raf_rows.append({"raf_id": k, "raf_name": name, "model_label": RAF_LABELS[k],
                         "model_index": EMOTIONS.index(RAF_LABELS[k]),
                         "test_images": len(os.listdir(os.path.join(raf, "test", k)))})
    write_csv(os.path.join(out, "raf_label_mapping.csv"), raf_rows)

    # --- hinh phan bo lop: 3 o nho, chung thu tu lop
    fig, axs = plt.subplots(1, 3, figsize=(14, 4.2), sharey=True)
    for a, (split, idx) in zip(axs, (("Train (sau khi tách)", t[tr]), ("Validation", t[va]), ("Test", te))):
        cnt = np.bincount(idx, minlength=7)
        yy = np.arange(7)[::-1]
        a.barh(yy, cnt, height=0.62, color=OURS, lw=0)
        a.set_yticks(yy, EMOTIONS)
        a.grid(axis="y", visible=False)
        a.set_xlim(0, cnt.max() * 1.25)
        for y_, n in zip(yy, cnt):
            a.text(n + cnt.max() * 0.02, y_, f"{n:,}".replace(",", "."), va="center", fontsize=9, color=INK)
        a.set_title(f"{split} · {cnt.sum():,} ảnh".replace(",", "."))
        a.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", ".")))
    ratio = cnt_tr.max() / cnt_tr.min()
    suptitle(fig, "Phân bố lớp FER2013 sau khi tách validation (10%, phân tầng, seed 42)",
             f"Mất cân bằng mạnh: happy nhiều gấp {vn(ratio, 1)} lần disgust ở tập train; tỉ lệ các lớp giữ nguyên giữa train và val",
             y=0.93)
    save(fig, os.path.join(out, "fig04_class_distribution"))

    # --- hinh augmentation: dung dung cac phep bien doi trong build_tf (train_classifier.py)
    import torchvision.transforms.functional as TF
    from PIL import Image
    from train_classifier import build_tf
    tf = build_tf("effnet", True, True)
    pre = [x for x in tf.transforms if type(x).__name__ in ("Grayscale", "Resize")]
    flip, aff, jit = [next(x for x in tf.transforms if type(x).__name__ == n)
                      for n in ("RandomHorizontalFlip", "RandomAffine", "ColorJitter")]
    src = sorted(glob.glob(os.path.join(fer, "train", "happy", "*")))[12]
    img = Image.open(src).convert("RGB")
    for x in pre:
        img = x(img)
    deg, (tx, ty) = aff.degrees[1], aff.translate
    b, c = jit.brightness, jit.contrast
    variants = [
        ("Gốc (260×260, xám 3 kênh)", img),
        ("Lật ngang (p = 0,5)", TF.hflip(img)),
        (f"Xoay +{deg:.0f}°", TF.affine(img, angle=deg, translate=[0, 0], scale=1, shear=[0.0])),
        (f"Xoay −{deg:.0f}°", TF.affine(img, angle=-deg, translate=[0, 0], scale=1, shear=[0.0])),
        (f"Dịch {tx * 100:.0f}% (x, y)", TF.affine(img, angle=0, translate=[int(tx * 260), int(ty * 260)], scale=1, shear=[0.0])),
        (f"Độ sáng ×{vn(b[1], 1)}", TF.adjust_brightness(img, b[1])),
        (f"Độ sáng ×{vn(b[0], 1)}", TF.adjust_brightness(img, b[0])),
        (f"Tương phản ×{vn(c[1], 1)}", TF.adjust_contrast(img, c[1])),
    ]
    import torch
    torch.manual_seed(7)
    for i in range(4):
        x = img
        for op in (flip, aff, jit):
            x = op(x)
        variants.append((f"Ngẫu nhiên #{i + 1} (cả chuỗi)", x))
    fig, axs = plt.subplots(2, 6, figsize=(15, 6))
    for a, (name, im) in zip(axs.flat, variants):
        a.imshow(np.asarray(im))
        a.axis("off")
        a.set_title(name, fontsize=9.5, loc="center")
    suptitle(fig, "Data augmentation lấy từ đúng hàm transform lúc train (train_classifier.build_tf)",
             f"RandomHorizontalFlip() · RandomAffine(degrees=±{deg:.0f}, translate=({tx}, {ty})) · "
             f"ColorJitter(brightness={jit.brightness[1] - 1:.1f}, contrast={jit.contrast[1] - 1:.1f}) · "
             "mỗi phép áp dụng ngẫu nhiên mỗi epoch; CNN dùng cùng các phép ở 48×48", y=0.93)
    fig.subplots_adjust(hspace=0.22, wspace=0.05)
    save(fig, os.path.join(out, "fig05_augmentation"), svg=False)

    # --- log tung epoch + bang lan chay
    logs = os.path.join(out, "logs")
    os.makedirs(logs, exist_ok=True)
    runs = ("cnn_noaug", "cnn_aug", "cnn_aug_w", "effnet_A", "effnet_B")
    H = {}
    for r in runs:
        j = json.load(open(os.path.join(results_dir, r, "results.json")))
        hist = read_csv(os.path.join(results_dir, r, "history.csv"))
        for h in hist:
            h["selected_checkpoint"] = int(int(h["epoch"]) == j["best_epoch"])
        write_csv(os.path.join(logs, f"{r}_history.csv"), hist)
        H[r] = (hist, j["best_epoch"])
    fig_curves_aug(out, H)
    fig_curves_all(out, H)
    return {"split_counts_match_log": True}


def _f(rows, k):
    return np.array([float(r[k]) for r in rows])


def fig_curves_aug(out, H):
    fig, axs = plt.subplots(1, 2, figsize=(14, 4.6), sharey=True)
    for a, run in zip(axs, ("cnn_noaug", "cnn_aug")):
        hist, best = H[run]
        ep = _f(hist, "epoch")
        a.plot(ep, _f(hist, "train_loss"), color=OURS, label="train loss")
        a.plot(ep, _f(hist, "val_loss"), color=BASE, label="val loss")
        b = best - 1
        tr_acc, va_acc = float(hist[b]["train_acc"]), float(hist[b]["val_acc"])
        a.axvline(best, color=AXIS, lw=1)
        a.plot([best], [float(hist[b]["val_loss"])], "o", ms=8, color=BASE, mec=SURF, mew=2, zorder=5)
        a.text(best + 0.6, 1.75, f"epoch chọn: {best}\ntrain acc {vn(tr_acc)}\nval acc {vn(va_acc)}\n"
               f"chênh {vn(abs(tr_acc - va_acc) * 100, 1)} điểm", fontsize=8.8, va="top", color=INK)
        a.set_xlabel("epoch")
        a.set_title("Không augmentation (cnn_noaug)" if run == "cnn_noaug" else "Có augmentation (cnn_aug)")
        a.text(ep[-1], _f(hist, "train_loss")[-1], "  train", color=INK2, fontsize=9, va="center")
        a.text(ep[-1], _f(hist, "val_loss")[-1], "  val", color=INK2, fontsize=9, va="center")
    axs[0].set_ylabel("cross-entropy loss")
    axs[0].set_ylim(0, 1.9)
    suptitle(fig, "Augmentation chống overfitting: đường loss của CNN tự xây",
             "Không aug: train loss giảm về 0,2 trong khi val loss tăng lại từ ~epoch 12. Có aug: hai đường đi sát nhau. "
             "Đường dọc = epoch được chọn (val Macro-F1 cao nhất)", y=0.93)
    save(fig, os.path.join(out, "fig06_curves_aug_vs_noaug"))


def fig_curves_all(out, H):
    runs = list(H)
    fig, axs = plt.subplots(2, 5, figsize=(17, 6.6), sharex="col")
    for i, run in enumerate(runs):
        hist, best = H[run]
        ep = _f(hist, "epoch")
        a = axs[0, i]
        a.plot(ep, _f(hist, "train_loss"), color=OURS, lw=1.8)
        a.plot(ep, _f(hist, "val_loss"), color=BASE, lw=1.8)
        a.axvline(best, color=AXIS, lw=1)
        a.set_title(run, fontsize=10.5)
        a.set_ylim(0, 1.9)
        a = axs[1, i]
        a.plot(ep, _f(hist, "train_acc"), color=OURS, lw=1.8)
        a.plot(ep, _f(hist, "val_acc"), color=BASE, lw=1.8)
        a.plot(ep, _f(hist, "val_macro_f1"), color=VIOLET, lw=1.8)
        a.axvline(best, color=AXIS, lw=1)
        a.set_ylim(0.2, 1.0)
        a.set_xlabel("epoch")
    axs[0, 0].set_ylabel("loss")
    axs[1, 0].set_ylabel("accuracy / Macro-F1")
    fig.legend(handles=[Line2D([], [], color=OURS, label="train"), Line2D([], [], color=BASE, label="val"),
                        Line2D([], [], color=VIOLET, label="val Macro-F1 (hàng dưới)"),
                        Line2D([], [], color=AXIS, lw=1, label="epoch được chọn")],
               loc="upper right", ncol=4, bbox_to_anchor=(1.0, 1.02))
    suptitle(fig, "Log huấn luyện theo epoch của 5 lượt chạy (cùng tập val độc lập)",
             "Hàng trên: train/val loss · hàng dưới: train/val accuracy và val Macro-F1 · loss của lượt W-CE là loss có trọng số", y=0.95)
    fig.subplots_adjust(hspace=0.15, wspace=0.22)
    save(fig, os.path.join(out, "fig07_curves_all_runs"))


def fig_class_weight(out, ev):
    pairs = (("cnn_aug", "cnn_aug_w", "CNN tự xây"), ("effnet_A", "effnet_B", "EfficientNet-B2"))
    fig, axs = plt.subplots(1, 4, figsize=(16, 4.6), sharey=True)
    yy = np.arange(7)[::-1]
    for col, (a_name, b_name, arch) in enumerate(pairs):
        for k, metric in enumerate(("recall", "precision")):
            a = axs[col * 2 + k]
            pa = ev["metrics"][a_name]["fer_test"]["per_class"]
            pb = ev["metrics"][b_name]["fer_test"]["per_class"]
            for y_, c in zip(yy, EMOTIONS):
                va_, vb_ = pa[c][metric], pb[c][metric]
                a.plot([va_, vb_], [y_, y_], color="#d0d0d0", lw=2, zorder=1)
                a.plot([va_], [y_], "o", ms=8, color=MUTED, mec=SURF, mew=2, zorder=3)
                a.plot([vb_], [y_], "o", ms=8, color=OURS, mec=SURF, mew=2, zorder=4)
                if c in ("disgust", "fear"):
                    a.text(max(va_, vb_) + 0.03, y_, f"{(vb_ - va_) * 100:+.0f}".replace("-", "−"), va="center", fontsize=9, color=INK)
            a.set_xlim(0.3, 1.0)
            a.set_yticks(yy, EMOTIONS)
            a.grid(axis="y", visible=False)
            a.set_title(f"{arch} · {metric.capitalize()}", fontsize=10.5)
    fig.legend(handles=[Line2D([], [], marker="o", ls="", ms=8, color=MUTED, label="Cross-Entropy thường"),
                        Line2D([], [], marker="o", ls="", ms=8, color=OURS, label="Weighted Cross-Entropy")],
               loc="upper right", ncol=2, bbox_to_anchor=(1.0, 1.04))
    suptitle(fig, "Tác động của trọng số lớp lên Precision/Recall từng lớp (FER2013 test)",
             "Số bên cạnh = thay đổi (điểm %) với hai lớp hiếm disgust và fear · cặp so sánh chỉ khác hàm loss", y=0.95)
    save(fig, os.path.join(out, "fig08_class_weight_effect"))


# ============================================================================ 4. KET QUA
def match(dets, gt, inv, thr=0.5):
    """Ghép tham lam kiểu VOC (IoU >= 0,5). Tra ve (tp_mask_det, fp_mask_det, matched_gt_mask)."""
    def iou(a, b):
        ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
        iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
        u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
        return ix * iy / u if u > 0 else 0
    used = np.zeros(len(gt), bool)
    tp, fp, ign = [], [], []
    for d in dets:
        ious = [iou(d, g) for g in gt]
        j = int(np.argmax(ious)) if ious else -1
        if j >= 0 and ious[j] >= thr and not used[j]:
            used[j] = True
            tp.append(d)
        elif any(iou(d, g) >= thr for g in inv):
            ign.append(d)
        else:
            fp.append(d)
    return tp, fp, used


def detection_section(out, results_dir, wider_img, wider_gt, wider_pick=None):
    det = json.load(open(os.path.join(results_dir, "face_detection", "detection_results.json")))
    shutil.copy(os.path.join(results_dir, "face_detection", "detection_results.json"), os.path.join(out, "detection_results.json"))
    shutil.copy(os.path.join(results_dir, "face_detection", "pr_curve_detection.png"), os.path.join(out, "pr_curve_detection_kaggle.png"))
    rows = []
    for k, name in (("haar", "Haar Cascade"), ("yolo", "YOLOv8n")):
        d = det[k]
        rows.append({"detector": name, "images": det["images"], "gt_faces_valid": d["faces_gt"], "AP50": round(d["AP50"], 4),
                     "TP": d["TP"], "FP": d["FP"], "FN": d["FN"], "precision": round(d["precision"], 4),
                     "recall": round(d["recall"], 4), "f1": round(d["f1"], 4),
                     "recall_small_lt32": round(d["recall_by_size"]["small"]["recall"], 4),
                     "recall_medium_32_96": round(d["recall_by_size"]["medium"]["recall"], 4),
                     "recall_large_ge96": round(d["recall_by_size"]["large"]["recall"], 4),
                     "ms_per_image": round(d["ms_per_image"], 1),
                     "timing_comparable": "không" if "timing" not in det else "có",
                     "operating_point": "conf ≥ 0,4; imgsz 640; NMS IoU 0,7" if k == "yolo" else
                     "scaleFactor 1,1; minNeighbors 5; minSize 24×24; equalizeHist",
                     "cpu": "Kaggle CPU kernel (cấu hình mặc định 4 lõi; model CPU không được ghi lại), 1 tiến trình",
                     "timing_note": ("" if "timing" in det else
                                     "Haar chạy 1 luồng OpenCV (Ultralytics đặt cv2.setNumThreads khi import) còn YOLO "
                                     "(PyTorch) dùng đủ lõi, nên cột ms_per_image không dùng để so tốc độ hai detector; "
                                     "so tốc độ ở 05_realtime/realtime_benchmark.csv")})
    write_csv(os.path.join(out, "detection_summary.csv"), rows)

    # recall theo co mat
    fig, a = plt.subplots(figsize=(10, 4.2))
    groups = [("small", "Nhỏ < 32 px"), ("medium", "Vừa 32–96 px"), ("large", "Lớn ≥ 96 px")]
    x = np.arange(3)
    for off, k, col, nm in ((-0.17, "haar", BASE, "Haar Cascade"), (0.17, "yolo", OURS, "YOLOv8n")):
        v = [det[k]["recall_by_size"][g]["recall"] for g, _ in groups]
        a.bar(x + off, v, width=0.3, color=col, lw=0, label=nm)
        for xi, vi in zip(x + off, v):
            a.text(xi, vi + 0.02, f"{vi:.2f}".replace(".", ","), ha="center", fontsize=9.5)
    a.set_xticks(x, [f"{n}\n({det['yolo']['recall_by_size'][g]['faces']:,} mặt)".replace(",", ".") for g, n in groups])
    a.set_ylim(0, 1.1)
    a.set_ylabel("recall (IoU ≥ 0,5)")
    a.grid(axis="x", visible=False)
    a.legend(loc="upper left")
    suptitle(fig, "Recall theo kích thước mặt trên WIDER FACE val (3.226 ảnh, 39.112 mặt)",
             f"AP@0,5: Haar {vn(det['haar']['AP50'])} · YOLOv8n {vn(det['yolo']['AP50'])}  ·  "
             "IoU ≥ 0,5, ngưỡng chạy thật (YOLO conf 0,4)",
             y=0.93)
    save(fig, os.path.join(out, "fig09_recall_by_face_size"))

    # anh dat canh nhau
    if not wider_img:
        return
    from eval_face_detection import parse_gt
    from ultralytics import YOLO
    gt_all = {os.path.basename(n): (v, i) for n, v, i in parse_gt(wider_gt)}
    yolo = YOLO(os.path.join(REPO, "ai-service", "models", "best.pt"))
    cas = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    best = None
    for path in sorted(glob.glob(os.path.join(wider_img, "**", "*.jpg"), recursive=True)):
        if wider_pick and os.path.basename(path) != wider_pick:
            continue
        img = cv2.imread(path)
        gt, inv = gt_all[os.path.basename(path)]
        g = cv2.equalizeHist(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
        hb = [(x, y, x + w, y + h) for x, y, w, h in cas.detectMultiScale(g, scaleFactor=1.1, minNeighbors=5, minSize=(24, 24))]
        yb = [tuple(b) for b in yolo(img, imgsz=640, conf=0.4, iou=0.7, device="cpu", verbose=False)[0].boxes.xyxy.cpu().numpy()]
        mh, my = match(hb, gt, inv), match(yb, gt, inv)
        score = (len(my[0]) - len(mh[0])) * 2 + len(mh[1]) + (1 if len(mh[0]) else -3)
        if best is None or score > best[0]:
            best = (score, path, img, gt, hb, yb, mh, my)
    _, path, img, gt, hb, yb, mh, my = best
    ih, iw = img.shape[:2]
    fig, axs = plt.subplots(1, 2, figsize=(16, 16 * 0.485 * ih / iw + 0.9))
    for a, (name, (tp, fp, used), col) in zip(axs, (("Haar Cascade", mh, BASE), ("YOLOv8n", my, OURS))):
        a.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        a.axis("off")
        for b in tp:
            a.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fill=False, ec=GOOD, lw=2.4))
        for b in fp:
            a.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fill=False, ec=WARN, lw=2.4))
        for b, u in zip(gt, used):
            if not u:
                a.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fill=False, ec=CRIT, lw=2, ls=(0, (4, 3))))
        a.set_title(f"{name} · đúng {len(tp)}/{len(gt)} mặt · bỏ sót {int((~used).sum())} · báo nhầm {len(fp)}",
                    fontsize=11, loc="left")
    fig.legend(handles=[Patch(fc="none", ec=GOOD, lw=2.4, label="✓ phát hiện đúng (IoU ≥ 0,5)"),
                        Patch(fc="none", ec=CRIT, lw=2, ls="--", label="✗ mặt bỏ sót (ground truth)"),
                        Patch(fc="none", ec=WARN, lw=2.4, label="! báo nhầm (không phải mặt)")],
               loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.0))
    suptitle(fig, "Cùng một ảnh WIDER FACE val: Haar Cascade và YOLOv8n",
             f"Ảnh {os.path.basename(path)} · ngưỡng như khi chạy thật (YOLO conf 0,4; Haar minNeighbors 5) · "
             "khung đỏ nét đứt = mặt có trong nhãn gốc nhưng detector bỏ sót", y=0.95)
    fig.subplots_adjust(wspace=0.03, left=0.0, right=1.0, top=0.95, bottom=0.08)
    save(fig, os.path.join(out, "fig10_haar_vs_yolo_same_image"), svg=False)
    return os.path.basename(path)


def classification_section(out, ev, fer):
    pd = os.path.join(out, "predictions")
    os.makedirs(pd, exist_ok=True)
    for f in glob.glob(os.path.join(ev["dir"], "predictions", "*.csv")):
        shutil.copy(f, pd)
    shutil.copy(os.path.join(ev["dir"], "metrics.json"), os.path.join(out, "metrics_all.json"))
    print("  + report_assets/04_results/predictions/*.csv, metrics_all.json")
    sel = {"old_effnet": "TEST (lạc quan)"}
    summ, per = [], []
    for m, d in ev["metrics"].items():
        for ds, r in d.items():
            summ.append({"model": m, "description": MODEL_NAME[m],
                         "checkpoint": "efficientnet_b2_fer2013.pth (model cũ)" if m == "old_effnet" else f"{m}.pth",
                         "selected_on": sel.get(m, "validation"), "dataset": ds,
                         "domain": "trong miền" if ds == "fer_test" else "ngoài miền", "n": r["n"],
                         "accuracy": round(r["accuracy"], 4), "macro_f1": round(r["macro_f1"], 4),
                         "weighted_f1": round(r["weighted_f1"], 4)})
            for c in EMOTIONS:
                pc = r["per_class"][c]
                per.append({"model": m, "dataset": ds, "class_name": c, "precision": round(pc["precision"], 4),
                            "recall": round(pc["recall"], 4), "f1": round(pc["f1-score"], 4), "support": int(pc["support"])})
    write_csv(os.path.join(out, "classification_summary.csv"), summ)
    write_csv(os.path.join(out, "per_class_metrics.csv"), per)

    # tong quan: 2 he thong cung cong thuc train (aug + W-CE) + model cu
    fig, a = plt.subplots(figsize=(12, 4.4))
    cats = [("fer_test", "accuracy", "FER2013 test\nAccuracy"), ("fer_test", "macro_f1", "FER2013 test\nMacro-F1"),
            ("raf_gray", "accuracy", "RAF-DB test (xám)\nAccuracy"), ("raf_gray", "macro_f1", "RAF-DB test (xám)\nMacro-F1")]
    x = np.arange(4)
    for off, m, col in ((-0.2, "cnn_aug_w", BASE), (0.2, "effnet_B", OURS)):
        v = [ev["metrics"][m][ds][k] for ds, k, _ in cats]
        a.bar(x + off, v, width=0.36, color=col, lw=0, label=MODEL_NAME[m])
        for xi, vi in zip(x + off, v):
            a.text(xi, vi + 0.012, f"{vi:.3f}".replace(".", ","), ha="center", fontsize=9.5)
    a.set_xticks(x, [c[2] for c in cats])
    a.set_ylim(0, 0.85)
    a.grid(axis="x", visible=False)
    a.legend(loc="upper right", ncol=2)
    suptitle(fig, "CNN tự xây và EfficientNet-B2 cùng công thức huấn luyện (aug + Weighted CE)",
             "Trong miền (FER2013) EfficientNet-B2 hơn rõ; ngoài miền (RAF-DB, ảnh chưa từng thấy) hai mạng gần ngang nhau", y=0.93)
    save(fig, os.path.join(out, "fig11_cnn_vs_effnet_metrics"))

    # ma tran nham lan: cung thu tu nhan, chuan hoa theo hang, chung thang mau
    for ds, fig_no, title in (("fer_test", 12, "FER2013 test (7.178 ảnh, trong miền)"),
                              ("raf_gray", 13, "RAF-DB test, chế độ xám (3.068 ảnh, ngoài miền)")):
        fig, axs = plt.subplots(1, 2, figsize=(12.6, 6.3), gridspec_kw={"wspace": 0.22})
        for a, m in zip(axs, ("cnn_aug_w", "effnet_B")):
            cm = np.array(ev["metrics"][m][ds]["confusion_matrix"])
            nm = cm / cm.sum(1, keepdims=True)
            im = a.imshow(nm, cmap=SEQ, vmin=0, vmax=1)
            a.grid(False)
            a.set_xticks(range(7), EMOTIONS, rotation=35, ha="right")
            a.set_yticks(range(7), EMOTIONS)
            for i in range(7):
                for j in range(7):
                    a.text(j, i, f"{nm[i, j] * 100:.0f}%\n{cm[i, j]:,}".replace(",", "."), ha="center", va="center", fontsize=7.8,
                           color="white" if nm[i, j] > 0.55 else INK, linespacing=1.15)
            r = ev["metrics"][m][ds]
            a.set_title(f"{MODEL_NAME[m]}\nacc {vn(r['accuracy'])} · Macro-F1 {vn(r['macro_f1'])}", fontsize=10.5)
            a.set_xlabel("nhãn dự đoán")
            if m == "cnn_aug_w":
                a.set_ylabel("nhãn thật")
            for s in a.spines.values():
                s.set_visible(False)
        cb = fig.colorbar(im, ax=axs, fraction=0.025, pad=0.02)
        cb.set_label("tỉ lệ theo hàng (recall)", color=INK2)
        cb.outline.set_visible(False)
        suptitle(fig, f"Ma trận nhầm lẫn · {title}",
                 "Chuẩn hoá theo hàng nhãn thật (đường chéo = recall) · ô ghi tỉ lệ % và số ảnh · hai ma trận dùng chung thang màu 0–1",
                 y=0.97)
        save(fig, os.path.join(out, f"fig{fig_no}_confusion_{ds}"))

    # cap de nham
    rows = []
    for m in ("cnn_aug_w", "effnet_B"):
        for ds in ("fer_test", "raf_gray"):
            cm = np.array(ev["metrics"][m][ds]["confusion_matrix"])
            cand = [(cm[i, j] / cm[i].sum(), i, j) for i in range(7) for j in range(7) if i != j]
            for rank, (rate, i, j) in enumerate(sorted(cand, reverse=True)[:6], 1):
                rows.append({"model": m, "dataset": ds, "rank_by_rate": rank, "true_label": EMOTIONS[i],
                             "predicted_label": EMOTIONS[j], "n_confused": int(cm[i, j]), "n_true_total": int(cm[i].sum()),
                             "rate": round(rate, 4), "reverse_direction_rate": round(cm[j, i] / cm[j].sum(), 4)})
    write_csv(os.path.join(out, "confusable_pairs.csv"), rows)

    # cum anh sai tu 2 chieu nham noi bat nhat (theo ti le, bo qua lop qua it) cua effnet_B tren FER test
    top = [r for r in rows if r["model"] == "effnet_B" and r["dataset"] == "fer_test" and r["n_true_total"] >= 200][:2]
    pr = read_csv(os.path.join(ev["dir"], "predictions", "effnet_B.csv"))
    fig, axs = plt.subplots(2, 6, figsize=(14, 5.9))
    for row_i, t in enumerate(top):
        errs = sorted([r for r in pr if r["dataset"] == "fer_test" and r["true_label"] == t["true_label"]
                       and r["predicted_label"] == t["predicted_label"]], key=lambda r: -float(r["confidence"]))
        step = max(1, len(errs) // 6)
        for a, r in zip(axs[row_i], errs[::step][:6]):
            im = cv2.resize(cv2.imread(os.path.join(fer, r["image_id"]), cv2.IMREAD_GRAYSCALE), (192, 192),
                            interpolation=cv2.INTER_CUBIC)
            a.imshow(im, cmap="gray", vmin=0, vmax=255)
            a.set_xticks([])
            a.set_yticks([])
            for s in a.spines.values():
                s.set_visible(False)
            a.set_xlabel(f"{r['true_label']} → {r['predicted_label']} ({float(r['confidence']) * 100:.0f}%)", fontsize=9.5,
                         color=INK)
        axs[row_i][0].set_ylabel(f"{t['true_label']} → {t['predicted_label']}\n{t['n_confused']}/{t['n_true_total']} ảnh "
                                 f"({vn(t['rate'] * 100, 1)}%)", fontsize=10, color=INK, rotation=0, ha="right", va="center",
                                 labelpad=12)
    suptitle(fig, "Ảnh FER2013 test bị nhầm theo hai chiều nổi bật nhất (EfficientNet-B2, effnet_B)",
             "Dưới mỗi ảnh: nhãn thật → nhãn dự đoán (confidence) · ảnh trải đều theo confidence từ cao xuống thấp", y=0.95)
    fig.subplots_adjust(wspace=0.08, hspace=0.32)
    save(fig, os.path.join(out, "fig14_confusable_examples"), svg=False)
    return [(t["true_label"], t["predicted_label"], t["n_confused"], t["n_true_total"]) for t in top]


# ============================================================================ 5. REALTIME
def fig_crop_study(out):
    rows = read_csv(os.path.join(HERE, "results", "crop_study.csv"))
    shutil.copy(os.path.join(HERE, "results", "crop_study.csv"), os.path.join(out, "crop_study.csv"))
    print("  + report_assets/05_realtime/crop_study.csv")
    variants = [("haar", "raw (baseline)", "cnn", "Haar + CNN (baseline)", BASE),
                ("yolo", "raw (prod cu)", "effnet", "YOLO box gốc → EffNet (trước)", MUTED),
                ("yolo", "vuong x1.0 (CHON)", "effnet", "YOLO cắt vuông → EffNet (sau)", OURS),
                ("haar", "raw", "effnet", "Haar box → EffNet (tham khảo)", VIOLET)]
    fig, axs = plt.subplots(1, 2, figsize=(14, 4.4), sharey=True)
    for a, split, title in zip(axs, ("validation", "test"),
                               ("Diễn viên 03–04 · dùng để CHỌN cách cắt", "Diễn viên 01–02 · video benchmark")):
        vals = []
        for det, crop, clf, name, col in variants:
            r = next(r for r in rows if r["split"] == split and r["detector"] == det and r["crop"] == crop
                     and r["classifier"] == clf and r["classifier_input"] in ("260", "48"))
            vals.append((name, float(r["accuracy"]), float(r["macro_f1"]), col))
        yy = np.arange(len(vals))[::-1]
        a.barh(yy, [v[1] for v in vals], height=0.56, color=[v[3] for v in vals], lw=0)
        for y_, v in zip(yy, vals):
            a.text(v[1] + 0.01, y_, f"{v[1]:.3f}".replace(".", ",") + f"  (F1 {v[2]:.3f})".replace(".", ","),
                   va="center", fontsize=9.3)
        a.set_yticks(yy, [v[0] for v in vals])
        a.set_xlim(0, 0.85)
        a.grid(axis="y", visible=False)
        a.set_xlabel("accuracy theo khung")
        a.set_title(title, fontsize=10.5)
    suptitle(fig, "Cách cắt ROI quyết định độ chính xác trên video: box YOLO cao ~1,4 lần bề rộng làm méo mặt khi resize vuông",
             "Cắt vuông (cạnh = cạnh dài của box, cùng tâm) được chọn trên diễn viên 03–04 rồi mới kiểm tra trên video benchmark · "
             "thu ROI về 48×48 trước khi phóng 260 không giúp ích (xem crop_study.csv)", y=0.93)
    save(fig, os.path.join(out, "fig17_crop_study"))


def realtime_section(out, rt, segments_csv, rt_before=None, rt_ram=None):
    for f in ("realtime_benchmark.csv", "realtime_results.json", "realtime_frames.csv"):
        shutil.copy(os.path.join(rt, f), os.path.join(out, f))
    if rt_ram:
        # RAM do trong lan chay chinh la RSS cua CA tien trinh (nap ca 2 pipeline) -> khong so sanh duoc.
        # Do lai moi pipeline trong tien trinh rieng (benchmark_realtime.py --only ... --max-frames 300).
        iso = {}
        for k in ("ours", "baseline"):
            r = json.load(open(os.path.join(rt_ram, f"{k}.json")))["results"][0]
            iso[r["pipeline"]] = r
        write_csv(os.path.join(out, "realtime_ram_isolated.csv"), [
            {"pipeline": n, "process": "riêng (chỉ nạp pipeline này)", "frames": r["frames"],
             "rss_after_model_load_mb": round(r["rss_mb_after_model_load"], 1), "rss_peak_mb": round(r["rss_mb_peak"], 1),
             "cpu_avg_percent_of_one_thread": r["cpu_percent_avg"],
             "note": "300 khung đầu của cùng video; chỉ dùng cho RAM, độ trễ lấy từ lần chạy đủ 1.620 khung"}
            for n, r in iso.items()])
        rows = read_csv(os.path.join(out, "realtime_benchmark.csv"))
        for row in rows:
            row["ram_peak_mb_shared_process"] = row.pop("ram_peak_mb")
            row["ram_peak_mb_isolated"] = round(iso[row["pipeline"]]["rss_mb_peak"], 1)
        write_csv(os.path.join(out, "realtime_benchmark.csv"), rows)
    if rt_before:
        d = os.path.join(out, "truoc_khi_cat_vuong")
        os.makedirs(d, exist_ok=True)
        for f in ("realtime_benchmark.csv", "realtime_results.json", "realtime_frames.csv"):
            shutil.copy(os.path.join(rt_before, f), os.path.join(d, f))
        print("  + report_assets/05_realtime/truoc_khi_cat_vuong/ (lan do voi box YOLO goc)")
    fig_crop_study(out)
    shutil.copy(segments_csv, os.path.join(out, "video_segments.csv"))
    print("  + report_assets/05_realtime/realtime_benchmark.csv, realtime_results.json, realtime_frames.csv, video_segments.csv")
    R = json.load(open(os.path.join(rt, "realtime_results.json")))
    fr = read_csv(os.path.join(rt, "realtime_frames.csv"))
    segs = read_csv(segments_csv)
    fps_v = R["environment"]["input_fps"]
    res = {r["key"]: r for r in R["results"]}

    # toc do
    fig, axs = plt.subplots(1, 2, figsize=(14, 4.4), gridspec_kw={"width_ratios": [1.5, 1]})
    a = axs[0]
    bins = np.linspace(0, max(float(r["latency_ms"]) for r in fr) * 1.02, 60)
    for key, col in (("baseline", BASE), ("ours", OURS)):
        v = [float(r["latency_ms"]) for r in fr if r["pipeline"] == key]
        a.hist(v, bins=bins, color=col, alpha=0.28, lw=0, histtype="stepfilled")
        a.hist(v, bins=bins, color=col, lw=1.6, histtype="step", label=res[key]["pipeline"].replace("tu xay", "tự xây"))
        md = np.median(v)
        a.axvline(md, color=col, lw=1.4, ls=(0, (4, 3)))
        a.text(md + 3, a.get_ylim()[1] * 0.97 if key == "baseline" else a.get_ylim()[1] * 0.62,
               f"trung vị\n{md:.0f} ms", color=INK, fontsize=9, va="top")
    a.set_xlabel("latency mỗi khung (ms)")
    a.set_ylabel("số khung")
    a.legend(loc="upper right", handlelength=1.4)
    a.set_title("Phân bố latency mỗi khung (đường đứt = trung vị)")
    a = axs[1]
    names = [("baseline", "Haar + CNN"), ("ours", "YOLO + EffNet-B2")]
    det = [res[k]["detect_ms_mean"] for k, _ in names]
    cls_ = [np.mean([float(r["classify_ms_total"]) for r in fr if r["pipeline"] == k]) for k, _ in names]
    yy = np.array([1, 0])
    a.barh(yy, det, height=0.42, color="#8fb8ea", lw=0, label="phát hiện mặt")
    a.barh(yy, cls_, left=np.array(det) + 2, height=0.42, color=OURS, lw=0, label="phân lớp (mọi mặt)")
    for y_, d_, c_, (k, _) in zip(yy, det, cls_, names):
        a.text(d_ + c_ + 8, y_, f"{res[k]['latency_ms']['mean']:.0f} ms · {vn(res[k]['fps'], 1)} fps", va="center", fontsize=9.5)
    a.set_yticks(yy, [n for _, n in names])
    a.set_xlim(0, max(d + c for d, c in zip(det, cls_)) * 1.55)
    a.grid(axis="y", visible=False)
    a.set_xlabel("ms trung bình mỗi khung")
    a.legend(loc="upper right", ncol=1)
    a.set_title("Thời gian trung bình theo từng tầng")
    env = R["environment"]
    suptitle(fig, "Tốc độ xử lý trên cùng video (RAVDESS, 1.620 khung 1280×720), chỉ CPU",
             f"{env['cpu']} · {env['logical_threads']} luồng · ONNX Runtime {env['onnxruntime']} CPUExecutionProvider · "
             "xử lý tuần tự mọi khung, batch 1, không bỏ khung · CPU ở chế độ powersave", y=0.93)
    save(fig, os.path.join(out, "fig15_realtime_speed"))

    # dong thoi gian nhan
    fig, a = plt.subplots(figsize=(16, 3.6))
    rows_ = [("Nhãn thật (theo đoạn)", None), ("Haar + CNN tự xây", "baseline"), ("YOLOv8n + EfficientNet-B2", "ours")]
    for ri, (lab, key) in enumerate(rows_):
        y0 = len(rows_) - 1 - ri
        if key is None:
            for s in segs:
                a.add_patch(Rectangle((int(s["start_frame"]) / fps_v, y0 - 0.32), (int(s["end_frame"]) - int(s["start_frame"]) + 1) / fps_v,
                                      0.64, color=EMO_COLOR[s["label"]], lw=0))
        else:
            for r in fr:
                if r["pipeline"] != key:
                    continue
                c = EMO_COLOR.get(r["predicted_label"], "#ffffff") if r["predicted_label"] else "#ffffff"
                a.add_patch(Rectangle((int(r["frame"]) / fps_v, y0 - 0.32), 1 / fps_v, 0.64, color=c, lw=0))
        a.text(-0.4, y0, lab, ha="right", va="center", fontsize=9.5, color=INK)
    for s in segs:
        a.axvline(int(s["start_frame"]) / fps_v, color="white", lw=1.2)
    a.set_xlim(0, (int(segs[-1]["end_frame"]) + 1) / fps_v)
    a.set_ylim(-0.6, 2.6)
    a.set_yticks([])
    a.grid(False)
    a.spines["left"].set_visible(False)
    cut = next(int(s["start_frame"]) for s in segs if s["actor"] != segs[0]["actor"]) / fps_v
    a.set_xlabel(f"thời gian trong video (giây) · 0–{vn(cut, 1)} s: diễn viên {segs[0]['actor']}, "
                 f"{vn(cut, 1)} s trở đi: diễn viên {segs[-1]['actor']}")
    lab_ok = {k: res[k].get("labeled_frames", {}).get("accuracy") for k in ("baseline", "ours")}
    a.legend(handles=[Patch(color=EMO_COLOR[e], label=e) for e in EMOTIONS] + [Patch(fc="white", ec=AXIS, label="không thấy mặt")],
             loc="upper center", ncol=8, bbox_to_anchor=(0.5, -0.27))
    suptitle(fig, "Nhãn dự đoán từng khung trên video RAVDESS (14 đoạn, mỗi đoạn giữ nguyên một biểu cảm)",
             f"Accuracy theo khung: Haar + CNN {vn(lab_ok['baseline'])} · YOLO + EffNet-B2 {vn(lab_ok['ours'])} · "
             f"đổi nhãn/giây trong đoạn: {vn(res['baseline']['label_changes_per_video_sec'], 2)} và {vn(res['ours']['label_changes_per_video_sec'], 2)} · "
             "màu theo bảng màu cảm xúc của ứng dụng", y=0.92)
    save(fig, os.path.join(out, "fig16_realtime_label_timeline"))
    return res


# ---------------- 6. tong hop so sanh hai pipeline ----------------
BASE_NAME, OURS_NAME = "Haar + CNN tự xây", "YOLOv8n + EfficientNet-B2"


def _macro_f1(t, p, k=len(EMOTIONS)):
    """Macro-F1 tren du 7 nhan (= sklearn f1_score(labels=0..6, average='macro', zero_division=0))."""
    cm = np.bincount(t * k + p, minlength=k * k).reshape(k, k)
    den = cm.sum(0) + cm.sum(1)
    return float(np.mean(np.where(den > 0, 2 * np.diag(cm) / np.maximum(den, 1), 0.0)))


def _boot(stat, n, B=2000, seed=0):
    """KTC 95% (percentile bootstrap) cua stat(idx), idx = n don vi lay lai co hoan lai."""
    rng = np.random.default_rng(seed)
    v = np.array([stat(rng.integers(0, n, n)) for _ in range(B)])
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))


def _cls_paired(root, dataset):
    """Du doan tung anh cua cnn_aug_w (baseline) va effnet_B (de xuat), ghep theo image_id."""
    P = {}
    for m in ("cnn_aug_w", "effnet_B"):
        for r in read_csv(os.path.join(root, "04_results", "predictions", f"{m}.csv")):
            if r["dataset"] == dataset:
                P.setdefault(r["image_id"], {})[m] = (EMOTIONS.index(r["true_label"]), EMOTIONS.index(r["predicted_label"]))
    keys = sorted(k for k, v in P.items() if len(v) == 2)
    t = np.array([P[k]["effnet_B"][0] for k in keys])
    assert (t == np.array([P[k]["cnn_aug_w"][0] for k in keys])).all()
    return t, np.array([P[k]["cnn_aug_w"][1] for k in keys]), np.array([P[k]["effnet_B"][1] for k in keys])


def _rt_segments(root):
    """Tung doan video -> thong ke tung pipeline, tinh dung nhu benchmark_realtime.run()."""
    fps = json.load(open(os.path.join(root, "05_realtime", "realtime_results.json")))["environment"]["input_fps"]
    S = {}
    for r in read_csv(os.path.join(root, "05_realtime", "realtime_frames.csv")):
        if r["segment"] != "":
            S.setdefault(int(r["segment"]), {}).setdefault(r["pipeline"], []).append(r)
    segs = []
    for s in sorted(S):
        d = {}
        for pipe, F in S[s].items():
            t = [EMOTIONS.index(r["true_label"]) for r in F if r["predicted_label"]]
            p = [EMOTIONS.index(r["predicted_label"]) for r in F if r["predicted_label"]]
            flips = sum(a != b for a, b in zip(p, p[1:]))  # chi tren khung co mat, khong qua ranh gioi doan
            maj = int(np.bincount(p, minlength=len(EMOTIONS)).argmax()) if p else -1
            d[pipe] = dict(n=len(F), t=np.array(t, int), p=np.array(p, int), flips=flips,
                           seg_ok=int(bool(p) and maj == EMOTIONS.index(F[0]["true_label"])))
        segs.append(d)
    return segs, fps


def _rt_stats(segs, fps, pipe, idx):
    G = [segs[i][pipe] for i in idx]
    t, p = np.concatenate([g["t"] for g in G]), np.concatenate([g["p"] for g in G])
    n = sum(g["n"] for g in G)
    return {"accuracy": float((t == p).mean()), "macro_f1": _macro_f1(t, p),
            "seg_ok": sum(g["seg_ok"] for g in G), "flips_per_s": sum(g["flips"] for g in G) / (n / fps),
            "found": len(t) / n}


def comparison_section(root):
    out = os.path.join(root, "06_pipeline_comparison")
    det = {r["detector"]: r for r in read_csv(os.path.join(root, "04_results", "detection_summary.csv"))}
    hd, yd = det["Haar Cascade"], det["YOLOv8n"]
    bench = {r["pipeline"]: r for r in read_csv(os.path.join(root, "05_realtime", "realtime_benchmark.csv"))}
    ob, bb = bench["YOLOv8n + EfficientNet-B2"], next(v for k, v in bench.items() if k.startswith("Haar"))
    ram = {r["pipeline"]: r for r in read_csv(os.path.join(root, "05_realtime", "realtime_ram_isolated.csv"))}
    oram, bram = ram["YOLOv8n + EfficientNet-B2"], next(v for k, v in ram.items() if k.startswith("Haar"))
    segs, fps = _rt_segments(root)
    nseg = len(segs)

    rows = []

    def add(group, metric, base, ours, higher, fmt, cond, src, ci=None, ci_method="", in_fig=True, note=""):
        ratio = (ours / base if higher else base / ours) if base and ours else None
        if ci is not None:
            winner = "tie" if ci[0] <= 0 <= ci[1] else ("ours" if ratio > 1 else "base")
        elif ratio is None:
            winner = "n/a"
        else:
            winner = "tie" if abs(ratio - 1) < 0.10 else ("ours" if ratio > 1 else "base")
        rows.append(dict(group=group, metric=metric, base=base, ours=ours, higher=higher, fmt=fmt, cond=cond, src=src,
                         ratio=ratio, ci=ci, ci_method=ci_method, winner=winner, in_fig=in_fig, note=note))

    G1 = "Phát hiện mặt · WIDER FACE val (3.226 ảnh, 39.112 mặt)"
    c1, s1 = "WIDER FACE val chính thức, IoU ≥ 0,5, ngưỡng chạy thật", "04_results/detection_summary.csv"
    nc = "Không có KTC: chỉ lưu số tổng, chưa lưu kết quả từng ảnh"
    add(G1, "AP@0,5", float(hd["AP50"]), float(yd["AP50"]), True, 3, c1, s1, note=nc)
    for k, nm in (("small_lt32", "nhỏ (< 32 px)"), ("medium_32_96", "vừa (32–96 px)"), ("large_ge96", "lớn (≥ 96 px)")):
        add(G1, f"Recall mặt {nm}", float(hd[f"recall_{k}"]), float(yd[f"recall_{k}"]), True, 3, c1, s1, note=nc)
    add(G1, "Thời gian / ảnh (ms, Kaggle CPU)", float(hd["ms_per_image"]), float(yd["ms_per_image"]), False, 0, c1, s1,
        in_fig=False, note=hd.get("timing_note") or "")
    if hd.get("timing_comparable") == "không":
        rows[-1]["winner"] = "không so sánh"

    G2 = "Phân lớp cảm xúc · ảnh mặt cắt sẵn (cnn_aug_w và effnet_B)"
    for ds, dname, src_n in (("fer_test", "FER2013 test", "7.178 ảnh, trong miền"),
                             ("raf_gray", "RAF-DB xám", "3.068 ảnh, ngoài miền")):
        t, pb, po = _cls_paired(root, ds)
        n = len(t)
        cm = f"bootstrap ghép cặp theo ảnh, {n} ảnh, 2.000 lần lấy lại"
        cond = f"{dname} ({src_n}), cùng danh sách ảnh cho hai mô hình"
        src = "04_results/predictions/cnn_aug_w.csv + effnet_B.csv"
        add(G2, f"{dname} · Accuracy", float((pb == t).mean()), float((po == t).mean()), True, 3, cond, src,
            ci=_boot(lambda i: (po[i] == t[i]).mean() - (pb[i] == t[i]).mean(), n), ci_method=cm)
        add(G2, f"{dname} · Macro-F1", _macro_f1(t, pb), _macro_f1(t, po), True, 3, cond, src,
            ci=_boot(lambda i: _macro_f1(t[i], po[i]) - _macro_f1(t[i], pb[i]), n), ci_method=cm)

    G3 = "Toàn pipeline realtime · video RAVDESS 1.617 khung 1280×720 · i7-1255U, chỉ CPU"
    c3, s3 = "cùng video đã lưu, không bỏ khung, batch 1, OpenCV 12 luồng", "05_realtime/realtime_benchmark.csv"
    one = "Một lần đo, không có KTC: coi là ngang nhau khi chênh dưới 10%"
    add(G3, "FPS xử lý", float(bb["fps"]), float(ob["fps"]), True, 1, c3, s3, note=one)
    add(G3, "Latency trung bình (ms)", float(bb["latency_mean_ms"]), float(ob["latency_mean_ms"]), False, 0, c3, s3,
        in_fig=False, note="Trùng thông tin với FPS (FPS = 1000 / latency trung bình)")
    add(G3, "Latency p95 (ms)", float(bb["latency_p95_ms"]), float(ob["latency_p95_ms"]), False, 0, c3, s3, note=one)
    add(G3, "Phát hiện mặt / khung (ms)", float(bb["detect_ms_per_frame"]), float(ob["detect_ms_per_frame"]), False, 0,
        c3, s3, note=one)
    add(G3, "Phân lớp / mặt (ms)", float(bb["classify_ms_per_face"]), float(ob["classify_ms_per_face"]), False, 0,
        c3, s3, note=one)
    allidx = np.arange(nseg)
    rb, ro = _rt_stats(segs, fps, "baseline", allidx), _rt_stats(segs, fps, "ours", allidx)
    assert abs(rb["accuracy"] - float(bb["labeled_frames_accuracy"])) < 1e-9, "tinh lai khong khop benchmark"
    assert abs(ro["flips_per_s"] - float(ob["label_changes_per_video_sec"])) < 1e-9, "tinh lai khong khop benchmark"
    cm3 = f"bootstrap theo đoạn video ({nseg} đoạn, ghép cặp hai pipeline, 2.000 lần); chỉ 2 diễn viên nên KTC còn lạc quan"
    s3f = "05_realtime/realtime_frames.csv"
    for key, metric, higher, fmt in (("found", "Khung tìm thấy mặt", True, "pct"),
                                     ("flips_per_s", "Đổi nhãn / giây", False, 2),
                                     ("accuracy", "Accuracy theo khung", True, 3),
                                     ("macro_f1", "Macro-F1 theo khung", True, 3),
                                     ("seg_ok", f"Đoạn đúng (bỏ phiếu đa số, /{nseg})", True, "seg")):
        sgn = 1 if higher else -1
        ci = _boot(lambda i: sgn * (_rt_stats(segs, fps, "ours", i)[key] - _rt_stats(segs, fps, "baseline", i)[key]), nseg)
        add(G3, metric, rb[key], ro[key], higher, fmt, c3, s3f, ci=ci, ci_method=cm3)
    add(G3, "RAM đỉnh (MB, tiến trình riêng)", float(bram["rss_peak_mb"]), float(oram["rss_peak_mb"]), False, 0, c3,
        "05_realtime/realtime_ram_isolated.csv", note=one)
    add(G3, "CPU trung bình (% của 1 luồng)", float(bb["cpu_avg_percent_of_one_thread"]),
        float(ob["cpu_avg_percent_of_one_thread"]), False, 0, c3, s3, note=one)

    def fmtv(v, f):
        if f == "pct":
            return f"{v * 100:.1f}%".replace(".", ",").replace(",0%", "%")
        if f == "seg":
            return f"{int(round(v))}/{nseg}"
        if f == 0:
            return f"{v:,.0f}".replace(",", ".")
        return vn(v, f)

    WIN = {"ours": OURS_NAME, "base": BASE_NAME, "tie": "chưa phân biệt được", "n/a": "", "không so sánh": "không so sánh"}
    write_csv(os.path.join(out, "pipeline_comparison.csv"), [{
        "group": r["group"], "metric": r["metric"], "better_when": "cao hơn" if r["higher"] else "thấp hơn",
        "haar_cnn": round(r["base"], 4), "yolo_effnet": round(r["ours"], 4),
        "ratio_in_better_direction": round(r["ratio"], 3) if r["ratio"] else "",
        "diff_better_direction": round((r["ours"] - r["base"]) * (1 if r["higher"] else -1), 4),
        "ci95_low": round(r["ci"][0], 4) if r["ci"] else "", "ci95_high": round(r["ci"][1], 4) if r["ci"] else "",
        "ci_method": r["ci_method"], "winner": WIN[r["winner"]], "condition": r["cond"], "source": r["src"],
        "in_figure": "có" if r["in_fig"] else "không", "note": r["note"]} for r in rows])

    # ---- hinh: bang diem + thanh ti so (thang log2) ----
    R = [r for r in rows if r["in_fig"]]
    groups = list(dict.fromkeys(r["group"] for r in R))
    ys, y, heads = [], 0.0, []
    for gi, g in enumerate(groups):
        y -= 1.0 if gi == 0 else 1.55
        heads.append((g, y))
        for r in R:
            if r["group"] == g:
                y -= 1.0
                ys.append((r, y))
    H = 0.31 * (len(ys) + 1.55 * len(groups) + 1.2) + 1.3
    fig = plt.figure(figsize=(13.2, H))
    ax = fig.add_axes([0.475, 0.11, 0.505, 0.83])
    blend = matplotlib.transforms.blended_transform_factory(fig.transFigure, ax.transData)
    XL = 3.6
    ax.set_xlim(-XL, XL)
    ax.set_ylim(ys[-1][1] - 0.75, 1.2)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ticks = [-3, -2, -1, 0, 1, 2, 3]
    ax.set_xticks(ticks, [f"{2 ** abs(k)}×" for k in ticks])
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_xlabel("tỉ số giữa hai pipeline, theo hướng tốt hơn (thang log)", labelpad=8)
    ax.axvline(0, color=AXIS, lw=1.2, zorder=1)
    XB, XO, XM = 0.345, 0.44, 0.0  # cot gia tri baseline / de xuat (can phai), cot ten chi so
    HY = -0.22  # day cua hang tieu de cot (ngay tren duong ke dau tien)
    for x, txt in ((XM, "Chỉ số"), (XB, "Haar\n+ CNN"), (XO, "YOLOv8n +\nEffNet-B2")):
        ax.text(x, HY, txt, transform=blend, ha="left" if x == XM else "right", va="bottom",
                fontsize=9, fontweight="bold", color=INK2, linespacing=1.15)
    ax.text(-0.15, HY, "◀  Haar + CNN tốt hơn", ha="right", va="bottom", fontsize=9, fontweight="bold", color=INK2)
    ax.text(0.15, HY, "YOLOv8n + EffNet-B2 tốt hơn  ▶", ha="left", va="bottom", fontsize=9, fontweight="bold",
            color=INK2)
    for g, gy in heads:
        ax.plot([0.0, 0.98], [gy + 0.62] * 2, transform=blend, color=AXIS, lw=0.8, clip_on=False)
        ax.text(XM, gy, g, transform=blend, ha="left", va="center", fontsize=10, fontweight="bold", color=INK)
    for idx, (r, ry) in enumerate(ys):
        if sum(rr["group"] == r["group"] for rr, _ in ys[:idx]) % 2 == 0:  # nen xen ke, bat dau lai moi nhom
            ax.add_patch(Rectangle((0.0, ry - 0.5), 0.98, 1.0, transform=blend, color="#f5f5f5", lw=0, zorder=0,
                                   clip_on=False))
        arrow = "↑" if r["higher"] else "↓"
        ax.text(XM + 0.008, ry, f"{r['metric']}  {arrow}", transform=blend, ha="left", va="center", fontsize=9.5)
        wb, wo = (r["winner"] == "base"), (r["winner"] == "ours")
        ax.text(XB, ry, fmtv(r["base"], r["fmt"]), transform=blend, ha="right", va="center", fontsize=9.5,
                fontweight="bold" if wb else "normal", color=INK if wb else INK2)
        ax.text(XO, ry, fmtv(r["ours"], r["fmt"]), transform=blend, ha="right", va="center", fontsize=9.5,
                fontweight="bold" if wo else "normal", color=INK if wo else INK2)
        if not r["ratio"]:  # mot ben bang 0 -> khong co ti so
            ax.text(0.08, ry, "không có tỉ số", ha="left", va="center", fontsize=9, color=INK2)
            continue
        w = float(np.clip(np.log2(r["ratio"]), -XL + 0.3, XL - 0.3))
        col = {"ours": OURS, "base": BASE}.get(r["winner"], MUTED)
        ax.barh(ry, w, height=0.56, color=col, lw=0, zorder=2)
        m = max(r["ratio"], 1 / r["ratio"])  # muc hon cua ben tot hon, cung thang voi truc
        lab = (vn(m, 2) if m < 10 else vn(m, 1)) + "×"
        if r["winner"] == "tie":
            lab += "  ≈"
        ax.text(w + (0.08 if w >= 0 else -0.08), ry, lab, ha="left" if w >= 0 else "right", va="center",
                fontsize=9, color=INK, zorder=3)
    fig.legend(handles=[Patch(color=BASE, label=f"{BASE_NAME} tốt hơn"),
                        Patch(color=OURS, label=f"{OURS_NAME} tốt hơn"),
                        Patch(color=MUTED, label="Chưa phân biệt được (≈)")],
               loc="lower left", bbox_to_anchor=(0.0, -0.005), ncol=3, handlelength=1.4, columnspacing=1.6)
    suptitle(fig, "So sánh hai pipeline: Haar + CNN tự xây và YOLOv8n + EfficientNet-B2",
             "Thanh = tỉ số giữa hai pipeline theo hướng tốt hơn (↑ cao là tốt, ↓ thấp là tốt); số đậm là bên tốt hơn.\n"
             "≈: KTC 95% của chênh lệch chứa 0 (bootstrap theo ảnh cho phân lớp, theo đoạn video cho realtime), "
             "hoặc chênh dưới 10% ở số đo chỉ chạy một lần.")
    save(fig, os.path.join(out, "fig18_pipeline_comparison"))
    return {r["metric"]: {"winner": r["winner"], "ci": r["ci"]} for r in rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, "report_assets"))
    ap.add_argument("--fer", help="FER2013 (train/, test/); can cho pipeline/data/results")
    ap.add_argument("--raf", help="thu muc chua test/1..7; can cho pipeline/data")
    ap.add_argument("--eval", help="output cua report_eval.py; can cho pipeline/models/data/results")
    ap.add_argument("--rt")
    ap.add_argument("--rt-before", help="ket qua benchmark truoc khi doi cach cat ROI")
    ap.add_argument("--rt-ram", help="thu muc ours.json/baseline.json do RAM trong tien trinh rieng")
    ap.add_argument("--video")
    ap.add_argument("--segments")
    ap.add_argument("--pipeline-frame", type=int, default=-1, help="chi so khung video dung cho Hinh 2")
    ap.add_argument("--wider-img")
    ap.add_argument("--wider-gt")
    ap.add_argument("--wider-pick", help="ten file anh WIDER dung cho hinh 10 (mac dinh: tu chon)")
    ap.add_argument("--only", nargs="*", default=[])
    a = ap.parse_args()
    if (set(a.only) or {"pipeline"}) & {"pipeline", "models", "data", "results"} and not (a.fer and a.raf and a.eval):
        ap.error("--fer, --raf, --eval bat buoc, tru khi chi chay --only realtime/compare")
    results_dir = os.path.join(HERE, "results")
    ev = {"dir": a.eval, "metrics": json.load(open(os.path.join(a.eval, "metrics.json"))),
          "params": json.load(open(os.path.join(a.eval, "params.json")))} if a.eval else None
    O = {k: os.path.join(a.out, k) for k in ("01_pipeline", "02_models", "03_data_training", "04_results", "05_realtime")}
    for d in O.values():
        os.makedirs(d, exist_ok=True)
    fpath = os.path.join(a.out, "_facts.json")
    facts = json.load(open(fpath)) if a.only and os.path.exists(fpath) else {}  # --only: giu facts cua phan khong chay
    run = lambda k: not a.only or k in a.only  # noqa: E731
    if run("pipeline"):
        print("[1] pipeline")
        fig_pipeline_overview(O["01_pipeline"])
        pipeline_config(O["01_pipeline"])
        facts["raf_color_gray"] = raf_color_gray(O["01_pipeline"], ev, a.raf)
        if a.video and a.pipeline_frame >= 0:
            cap = cv2.VideoCapture(a.video)
            cap.set(cv2.CAP_PROP_POS_FRAMES, a.pipeline_frame)
            ok, frame = cap.read()
            facts["pipeline_frame"] = fig_pipeline_steps(
                O["01_pipeline"], frame, f"Khung số {a.pipeline_frame} của video benchmark (RAVDESS, Livingstone & Russo 2018, "
                "CC BY-NC-SA 4.0) · mô hình ONNX đang chạy trong ứng dụng")
    if run("models"):
        print("[2] models")
        models_section(O["02_models"], ev, results_dir)
    if run("data"):
        print("[3] data & training")
        facts["data"] = data_section(O["03_data_training"], a.fer, a.raf, results_dir)
        fig_class_weight(O["03_data_training"], ev)
    if run("results"):
        print("[4] results")
        facts["detection_example"] = detection_section(O["04_results"], results_dir, a.wider_img, a.wider_gt, a.wider_pick)
        facts["top_confusions"] = classification_section(O["04_results"], ev, a.fer)
    if run("realtime") and a.rt:
        print("[5] realtime")
        realtime_section(O["05_realtime"], a.rt, a.segments, a.rt_before, a.rt_ram)
    if run("compare"):
        print("[6] so sanh hai pipeline")
        facts["comparison"] = comparison_section(a.out)
    with open(fpath, "w") as f:
        json.dump(facts, f, indent=2, ensure_ascii=False, default=str)


if __name__ == "__main__":
    main()
