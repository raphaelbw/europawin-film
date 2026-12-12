"""Find where to repeat a phrase of the score so it lasts longer: two beat-aligned points A < B, (B - A) a whole number
of 4-beat bars, where the music just before B sounds like the music just before A (spectral and loudness match).
Usage: python3 -I score_loop.py <ffmpeg> <score> <beats.json> <min extra seconds>"""
import json, subprocess, sys
import numpy as np
FF, src, bj, need = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
sr = 22050
x = np.frombuffer(subprocess.run([FF, "-loglevel", "error", "-i", src, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True).stdout, dtype=np.float32)
B = json.load(open(bj)); beats = B["beats"]; per = B["period"]
def feat(t, span=4):  # log-spectrum and rms over the `span` beats before t, plus the 2 beats after
    a, b = int((t - span * per) * sr), int((t + 2 * per) * sr)
    if a < 0 or b > len(x): return None
    seg = x[a:b]; n = 4096; fr = np.lib.stride_tricks.sliding_window_view(seg, n)[::1024] * np.hanning(n)
    s = np.log1p(np.abs(np.fft.rfft(fr, axis=1))[:, :800]).mean(axis=0)
    return s / (np.linalg.norm(s) + 1e-9), float(np.sqrt((seg ** 2).mean()))
F = [feat(t) for t in beats]
best = []
for i in range(0, len(beats), 4):
    for j in range(i + 16, len(beats), 4):
        ext = beats[j] - beats[i]
        if ext < need or beats[i] < 20 or beats[j] > beats[-1] - 12: continue
        if F[i] is None or F[j] is None: continue
        sim = float(F[i][0] @ F[j][0]); lr = min(F[i][1], F[j][1]) / max(F[i][1], F[j][1])
        best.append((sim * lr, beats[i], beats[j], round(ext, 2), round(sim, 4), round(lr, 3)))
best.sort(reverse=True)
for b in best[:8]: print(b)
