"""
Do hieu nang & do on dinh khi chay realtime, so sanh 2 pipeline tren CUNG may, CUNG nguon hinh:
  ours      YOLOv8n (ONNX) + EfficientNet-B2 (ONNX)   -- dung chinh EmotionPipeline cua app
  baseline  Haar Cascade (OpenCV) + CNN tu xay (ONNX, anh xam 48x48)

Nguon hinh (--inputs, co the nhieu muc, moi muc dang  duong_dan[:nhan]):
  - file video (.mp4/.avi/...), moi khung la 1 lan xu ly (KHONG bo qua khung nao)
  - so (vd 0) = webcam
  - thu muc anh (lap lai --repeat lan, gia lap luong hinh)
  Gan :nhan (vd happy.mp4:happy) hoac --segments (1 video nhieu doan co nhan)
  -> tinh them accuracy / macro-F1 tren khuon mat LON NHAT moi khung.

Dinh nghia phep do:
  latency/khung  bat dau NGAY SAU khi khung da giai ma xong (anh BGR trong RAM), ket thuc khi da
                 phan lop xong MOI khuon mat trong khung. Khong tinh giai ma video, ve, gui mang.
                 Bo qua `--warmup` khung dau (nap model, cap phat bo nho).
  FPS xu ly      1000 / latency trung binh.
  ti le tim mat  so khung co >= 1 mat / tong so khung do.
  doi nhan/giay  so lan nhan cua mat lon nhat doi giua 2 khung lien tiep, CHI dem trong cung 1 doan
                 giu nguyen bieu cam (--segments), chia cho thoi luong video cua cac doan do.
  RAM            RSS dinh cua tien trinh (MB). CPU: % trung binh cua tien trinh, don vi = % cua 1 luong
                 logic (100% = 1 luong chay day; may 12 luong -> toi da 1200%).

Vi du (video RAVDESS ghep 14 doan, xem report_assets/05_realtime):
  python benchmark_realtime.py --cnn-pth checkpoints/cnn_aug_w.pth \
      --inputs ravdess_benchmark.mp4 --segments segments.csv \
      --out realtime_results.json --csv-out realtime_benchmark.csv --frames-out realtime_frames.csv
"""
import argparse
import csv
import glob
import json
import os
import platform
import sys
import time

import cv2
import numpy as np
import onnxruntime as ort
import psutil

HERE = os.path.dirname(os.path.abspath(__file__))
# Ultralytics goi cv2.setNumThreads(0) khi import -> Haar bi ep chay 1 luong. Ghi lai mac dinh de khoi phuc.
CV2_DEFAULT_THREADS = cv2.getNumThreads()
sys.path.insert(0, os.path.dirname(HERE))  # ai-service/

# realtime_emotion keo theo ultralytics + torch -> chi import trong Ours, de tien trinh chi chay baseline
# (--only baseline) khong phai nap torch va RAM do duoc la RAM that cua baseline.
EMOTIONS = ["angry", "disgust", "fear", "happy", "neutral", "sad", "surprise"]  # = realtime_emotion.EMOTIONS


def softmax(x):
    e = np.exp(x - np.max(x))
    return e / e.sum()


MODELS = os.path.join(os.path.dirname(HERE), "models")
HAAR_PARAMS = dict(scaleFactor=1.1, minNeighbors=5, minSize=(24, 24))


# ----------------------------------------------------------------------------- pipeline
class Ours:
    key, name = "ours", "YOLOv8n + EfficientNet-B2"

    def __init__(self):
        import realtime_emotion as re_
        assert re_.EMOTIONS == EMOTIONS
        self._pre, self._square = re_.preprocess_face, re_.square_crop
        self.p = re_.EmotionPipeline(os.path.join(MODELS, "face_yolo.onnx"), os.path.join(MODELS, "emotion_effnet.onnx"))

    def detect(self, frame):
        boxes = self.p.detector(frame, conf=self.p.conf, verbose=False)[0].boxes.xyxy.cpu().numpy().astype(int)
        return [tuple(b) for b in boxes]

    def crop(self, frame, box):
        return self._square(frame, box)  # giong het EmotionPipeline.predict

    def classify(self, face):
        return softmax(self.p.classifier.run(None, {self.p.in_name: self._pre(face)})[0][0])


class Baseline:
    key, name = "baseline", "Haar Cascade + CNN tu xay"

    def __init__(self, cnn_onnx):
        self.cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        self.sess = ort.InferenceSession(cnn_onnx, providers=["CPUExecutionProvider"])
        self.in_name = self.sess.get_inputs()[0].name

    def detect(self, frame):
        gray = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
        rects = self.cascade.detectMultiScale(gray, **HAAR_PARAMS)
        return [(x, y, x + w, y + h) for x, y, w, h in rects]

    def crop(self, frame, box):
        x1, y1, x2, y2 = box  # box Haar von da vuong
        return frame[max(0, y1):y2, max(0, x1):x2]

    def classify(self, face):
        g = cv2.resize(cv2.cvtColor(face, cv2.COLOR_BGR2GRAY), (48, 48)).astype(np.float32) / 255.0
        x = ((g - 0.5) / 0.5)[None, None]
        return softmax(self.sess.run(None, {self.in_name: x})[0][0])


def export_cnn(pth, out_path):
    """best.pth (CNN tu xay) -> ONNX, de chay cung ONNX Runtime nhu pipeline cua minh."""
    import torch
    from train_classifier import EmotionCNN

    m = EmotionCNN(len(EMOTIONS))
    m.load_state_dict(torch.load(pth, map_location="cpu"))
    m.eval()
    torch.onnx.export(m, torch.randn(1, 1, 48, 48), out_path, input_names=["input"], output_names=["logits"],
                      dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}}, opset_version=13)
    return out_path


# ----------------------------------------------------------------------------- nguon hinh
def frames_from(src, repeat):
    if src.isdigit() or os.path.isfile(src):
        cap = cv2.VideoCapture(int(src) if src.isdigit() else src)
        while True:
            ok, f = cap.read()
            if not ok:
                break
            yield f
        cap.release()
    else:
        imgs = [cv2.imread(p) for p in sorted(glob.glob(os.path.join(src, "*")))
                if p.lower().endswith((".jpg", ".jpeg", ".png"))]
        for _ in range(repeat):
            yield from imgs


def load_segments(path):
    """segments.csv: segment,label,start_frame,end_frame (khung tinh tu 0, gom ca 2 dau)."""
    if not path:
        return None
    with open(path) as f:
        return [dict(r, start_frame=int(r["start_frame"]), end_frame=int(r["end_frame"])) for r in csv.DictReader(f)]


def segment_of(segments, k):
    for s in segments:
        if s["start_frame"] <= k <= s["end_frame"]:
            return s
    return None


# ----------------------------------------------------------------------------- do
def run(pipe, inputs, repeat, segments=None, warmup=3, frame_log=None, max_frames=0):
    proc = psutil.Process()
    proc.cpu_percent(None)
    rss_start = proc.memory_info().rss  # sau khi nap model, truoc khung dau tien
    lat, det_ms, cls_ms, found, rss = [], [], [], [], []
    y_true, y_pred, seg_votes = [], [], {}
    flips, seg_frames, video_fps = 0, 0, None
    for spec in inputs:
        src, label = spec, ""
        if ":" in spec and spec.rsplit(":", 1)[1] in EMOTIONS:
            src, label = spec.rsplit(":", 1)
        if os.path.isfile(src):
            video_fps = cv2.VideoCapture(src).get(cv2.CAP_PROP_FPS) or None
        prev, prev_seg = None, None
        for k, frame in enumerate(frames_from(src, repeat)):
            if max_frames and k >= max_frames:
                break
            t0 = time.perf_counter()
            boxes = pipe.detect(frame)
            t1 = time.perf_counter()
            preds, face_ms = [], []
            for x1, y1, x2, y2 in boxes:
                face = pipe.crop(frame, (x1, y1, x2, y2))
                if face.size:
                    t = time.perf_counter()
                    preds.append(((x2 - x1) * (y2 - y1), pipe.classify(face)))
                    face_ms.append((time.perf_counter() - t) * 1000)
            t2 = time.perf_counter()
            if k < warmup:
                continue  # khung khoi dong: khong tinh vao bat ky chi so nao
            cls_ms.extend(face_ms)
            c_ms = sum(face_ms)
            seg = segment_of(segments, k) if segments else None
            true = seg["label"] if seg else label
            lat.append((t2 - t0) * 1000)
            det_ms.append((t1 - t0) * 1000)
            found.append(bool(preds))
            rss.append(proc.memory_info().rss)
            main, conf = None, None
            if seg is not None and (prev_seg is None or seg["segment"] != prev_seg):
                prev = None  # doan moi -> khong dem doi nhan qua ranh gioi doan
            if seg is not None:
                seg_frames += 1
                prev_seg = seg["segment"]
            if preds:
                probs = max(preds, key=lambda p: p[0])[1]  # mat lon nhat
                main, conf = int(np.argmax(probs)), float(probs.max())
                if prev is not None and main != prev:
                    flips += 1
                prev = main
                if true:
                    y_true.append(EMOTIONS.index(true))
                    y_pred.append(main)
                    if seg is not None:
                        seg_votes.setdefault(seg["segment"], (true, []))[1].append(main)
            if frame_log is not None:
                frame_log.append({"pipeline": pipe.key, "frame": k, "segment": seg["segment"] if seg else "",
                                  "true_label": true, "n_faces": len(preds),
                                  "latency_ms": round((t2 - t0) * 1000, 2), "detect_ms": round((t1 - t0) * 1000, 2),
                                  "classify_ms_total": round(c_ms, 2),
                                  "predicted_label": EMOTIONS[main] if main is not None else "",
                                  "confidence": round(conf, 4) if conf is not None else ""})
    lat = np.array(lat)
    seg_seconds = seg_frames / video_fps if (segments and video_fps) else None
    res = {
        "pipeline": pipe.name, "key": pipe.key, "frames": int(len(lat)), "warmup_frames_skipped": warmup,
        "latency_ms": {"mean": float(lat.mean()), "p50": float(np.percentile(lat, 50)),
                       "p95": float(np.percentile(lat, 95))},
        "fps": float(1000 / lat.mean()),
        "detect_ms_mean": float(np.mean(det_ms)),
        "classify_ms_per_face": float(np.mean(cls_ms)) if cls_ms else None,
        "face_found_rate": float(np.mean(found)),
        "label_changes": int(flips),
        "label_changes_per_video_sec": float(flips / seg_seconds) if seg_seconds else None,
        "label_changes_per_100_frames": float(flips / max(len(lat), 1) * 100),
        "rss_mb_peak": float(max(rss) / 2**20),
        "rss_mb_after_model_load": float(rss_start / 2**20),
        "cpu_percent_avg": float(proc.cpu_percent(None)),
    }
    if y_true:
        from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
        labels = list(range(len(EMOTIONS)))
        res["labeled_frames"] = {
            "n": len(y_true), "accuracy": float(accuracy_score(y_true, y_pred)),
            "macro_f1": float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)),
            "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
        }
        if seg_votes:  # moi doan -> nhan chiem da so trong cac khung cua doan
            st = [EMOTIONS.index(t) for t, _ in seg_votes.values()]
            sp = [int(np.bincount(v, minlength=len(EMOTIONS)).argmax()) for _, v in seg_votes.values()]
            res["labeled_segments_majority"] = {
                "n": len(st), "accuracy": float(accuracy_score(st, sp)),
                "macro_f1": float(f1_score(st, sp, labels=labels, average="macro", zero_division=0)),
                "per_segment": [{"segment": s, "true": t, "predicted": EMOTIONS[p]}
                                for (s, (t, _)), p in zip(seg_votes.items(), sp)],
            }
    return res


def environment(threads, inputs):
    cpu = platform.processor()
    try:
        cpu = next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name"))
    except (OSError, StopIteration):
        pass
    src = inputs[0].rsplit(":", 1)[0] if inputs else ""
    cap = cv2.VideoCapture(src) if os.path.isfile(src) else None
    return {
        "cpu": cpu, "logical_threads": psutil.cpu_count(), "physical_cores": psutil.cpu_count(logical=False),
        "ram_gb": round(psutil.virtual_memory().total / 2**30, 1), "os": platform.platform(),
        "device": "CPU (khong GPU)", "onnxruntime": ort.__version__, "providers": ["CPUExecutionProvider"],
        "opencv": cv2.__version__, "opencv_threads": cv2.getNumThreads(),
        "threads_setting": f"OpenCV {cv2.getNumThreads()} luong; ONNX Runtime mac dinh (intra-op = so loi vat ly)",
        "input_resolution": [int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))] if cap else None,
        "input_fps": cap.get(cv2.CAP_PROP_FPS) if cap else None,
        "frame_skip": "khong (xu ly moi khung, tuan tu, batch 1)",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", nargs="+", required=True, help="video | so webcam | thu muc anh, kem :nhan neu co")
    ap.add_argument("--segments", help="CSV cac doan co nhan cua 1 video (segment,label,start_frame,end_frame)")
    ap.add_argument("--cnn-pth", help="best.pth cua CNN tu xay (se tu xuat ONNX)")
    ap.add_argument("--cnn-onnx", help="hoac duong dan ONNX cua CNN da xuat san")
    ap.add_argument("--repeat", type=int, default=10, help="so lan lap khi nguon la thu muc anh")
    ap.add_argument("--threads", type=int, default=0, help="so luong OpenCV (0 = mac dinh cua may)")
    ap.add_argument("--warmup", type=int, default=3)
    ap.add_argument("--out", default="realtime_results.json")
    ap.add_argument("--csv-out", help="bang tong hop, moi pipeline 1 dong")
    ap.add_argument("--frames-out", help="log tung khung cua ca 2 pipeline")
    ap.add_argument("--only", choices=["ours", "baseline"],
                    help="chi nap va do 1 pipeline (tien trinh rieng) -> RAM dinh khong bi pipeline kia cong vao")
    ap.add_argument("--max-frames", type=int, default=0, help="chi xu ly N khung dau moi nguon (0 = het)")
    a = ap.parse_args()
    pipes = [Ours()] if a.only != "baseline" else []
    cv2.setNumThreads(a.threads or CV2_DEFAULT_THREADS)  # ca 2 pipeline dung cung so luong OpenCV
    cnn_onnx = a.cnn_onnx or (export_cnn(a.cnn_pth, os.path.splitext(a.cnn_pth)[0] + ".onnx") if a.cnn_pth else None)
    if cnn_onnx and a.only != "ours":
        pipes.append(Baseline(cnn_onnx))

    segments = load_segments(a.segments)
    frame_log = [] if a.frames_out else None
    results = [run(p, a.inputs, a.repeat, segments, a.warmup, frame_log, a.max_frames) for p in pipes]
    for r in results:
        print(f"{r['pipeline']:28s} {r['frames']:5d} khung | latency TB {r['latency_ms']['mean']:6.1f} ms "
              f"(p95 {r['latency_ms']['p95']:6.1f}) | {r['fps']:5.1f} fps | detect {r['detect_ms_mean']:6.1f} ms "
              f"| phan lop {r['classify_ms_per_face'] or 0:5.1f} ms/mat | tim thay mat {r['face_found_rate'] * 100:5.1f}% "
              f"| RAM {r['rss_mb_peak']:.0f} MB"
              + (f" | acc {r['labeled_frames']['accuracy']:.3f}" if "labeled_frames" in r else ""), flush=True)
    with open(a.out, "w") as f:
        json.dump({"environment": environment(a.threads, a.inputs), "results": results}, f, indent=2, ensure_ascii=False)
    if a.csv_out:
        rows = []
        for r in results:
            row = {"pipeline": r["pipeline"], "frames": r["frames"],
                   "latency_mean_ms": r["latency_ms"]["mean"], "latency_p50_ms": r["latency_ms"]["p50"],
                   "latency_p95_ms": r["latency_ms"]["p95"], "fps": r["fps"], "detect_ms_per_frame": r["detect_ms_mean"],
                   "classify_ms_per_face": r["classify_ms_per_face"], "face_found_rate": r["face_found_rate"],
                   "label_changes_per_video_sec": r["label_changes_per_video_sec"],
                   "label_changes_per_100_frames": r["label_changes_per_100_frames"],
                   "ram_peak_mb": r["rss_mb_peak"], "cpu_avg_percent_of_one_thread": r["cpu_percent_avg"]}
            for k in ("labeled_frames", "labeled_segments_majority"):
                if k in r:
                    row[f"{k}_accuracy"], row[f"{k}_macro_f1"] = r[k]["accuracy"], r[k]["macro_f1"]
            rows.append(row)
        with open(a.csv_out, "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            wr.writeheader()
            wr.writerows(rows)
    if a.frames_out and frame_log:
        with open(a.frames_out, "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=list(frame_log[0].keys()))
            wr.writeheader()
            wr.writerows(frame_log)


if __name__ == "__main__":
    main()
