# Script da dung de tao crop_study.csv (chay: python crop_study_script.py <video> <segments.csv> <buoc>)
"""Chan doan 3: cach cat (raw / vuong s) x do phan giai (truc tiep 260 / qua 48x48 nhu luc train)."""
import csv, sys, numpy as np, cv2
sys.path.insert(0, "/home/khanhnq/emotion-classification/ai-service"); sys.path.insert(0, "/home/khanhnq/emotion-classification/ai-service/experiments")
from benchmark_realtime import Ours, Baseline, EMOTIONS
from realtime_emotion import MEAN, STD, softmax
from sklearn.metrics import accuracy_score, f1_score
video, segf, step = sys.argv[1], sys.argv[2], int(sys.argv[3])
segs = [dict(r, s=int(r["start_frame"]), e=int(r["end_frame"])) for r in csv.DictReader(open(segf))]
lab = lambda k: next(s["label"] for s in segs if s["s"] <= k <= s["e"])
ours, base = Ours(), Baseline("/home/khanhnq/emotion-classification/ai-service/experiments/checkpoints/cnn_aug_w.onnx")
cv2.setNumThreads(12)
def eff(roi, down48):
    g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    if down48: g = cv2.resize(g, (48, 48), interpolation=cv2.INTER_AREA)
    g = cv2.resize(g, (260, 260), interpolation=cv2.INTER_LINEAR)
    x = (cv2.cvtColor(g, cv2.COLOR_GRAY2RGB).astype(np.float32) / 255 - MEAN) / STD
    return int(np.argmax(ours.p.classifier.run(None, {ours.p.in_name: np.transpose(x, (2, 0, 1))[None].astype(np.float32)})[0][0]))
def cut(f, b, s):
    if s is None: return f[max(0, b[1]):b[3], max(0, b[0]):b[2]]
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2; side = max(b[2] - b[0], b[3] - b[1]) * s; H, W = f.shape[:2]
    return f[max(0, int(cy - side / 2)):min(H, int(cy + side / 2)), max(0, int(cx - side / 2)):min(W, int(cx + side / 2))]
big = lambda bs: max(bs, key=lambda b: (b[2]-b[0])*(b[3]-b[1])) if bs else None
cap = cv2.VideoCapture(video); k = -1; R = {}
while True:
    ok, f = cap.read(); k += 1
    if not ok: break
    if k % step: continue
    yb, hb = big(ours.detect(f)), big(base.detect(f)); t = EMOTIONS.index(lab(k))
    out = {}
    if yb is not None:
        for s in (None, 1.0, 1.1, 1.2):
            roi = cut(f, yb, s)
            for d in (False, True):
                out[f"effnet|yolo|{'raw' if s is None else 'sq' + str(s)}|{'48->260' if d else '260'}"] = eff(roi, d)
        out["cnn|yolo|sq1.0"] = int(np.argmax(base.classify(cut(f, yb, 1.0))))
    if hb is not None:
        out["effnet|haar|raw|260"] = eff(cut(f, hb, None), False)
        out["effnet|haar|raw|48->260"] = eff(cut(f, hb, None), True)
        out["cnn|haar|raw (baseline)"] = int(np.argmax(base.classify(cut(f, hb, None))))
    for n, p in out.items():
        R.setdefault(n, ([], [])); R[n][0].append(t); R[n][1].append(p)
print(video.split("/")[-1])
for n, (t, p) in sorted(R.items()):
    print(f"  {n:28s} n={len(t):4d} acc {accuracy_score(t, p):.3f} macroF1 {f1_score(t, p, labels=range(7), average='macro', zero_division=0):.3f}")
