import sys, hashlib, math
import numpy as np
rng = np.random.default_rng(777)
for _ in range(6): rng.normal(size=10)  # same stream position is not needed; regenerate deterministic input below
rng = np.random.default_rng(2026)
N = 180; t = np.arange(N) / 60.0
v = np.abs(np.sin(2 * np.pi * 0.7 * t) + 0.3 * rng.normal(size=N)) + 0.05
nfft = 65536
h = lambda a: hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()[:10]
steps = {}
raw = np.fft.rfft(v, n=nfft); steps["rfft"] = h(raw.view(float))
spec = np.abs(raw); steps["abs"] = h(spec)
vh_op = spec / spec[0]; steps["div_operator"] = h(vh_op)
vh_fn = np.divide(spec, spec[0]); steps["np.divide"] = h(vh_fn)
fs = (len(t) - 1) / (t[-1] - t[0])
omega = 2 * math.pi * np.arange(len(spec)) * fs / nfft; steps["omega"] = h(omega)
above = np.nonzero(vh_fn >= 0.05)[0]; wc = min(10.0 * 2 * math.pi, float(omega[above[-1]]))
sel = omega <= wc; x = omega[sel] / wc; y = vh_fn[sel]
steps["x"] = h(x); steps["y"] = h(y)
dx, dy = np.diff(x), np.diff(y); steps["diff_x"] = h(dx); steps["diff_y"] = h(dy)
hy = np.hypot(dx, dy); steps["hypot"] = h(hy)
steps["sum"] = h(np.array([np.sum(hy)]))
steps["sum_math.fsum"] = h(np.array([math.fsum(hy.tolist())]))
print(sys.version.split()[0], np.__version__, "| n sel =", int(sel.sum()), "| spec bytes =", spec.nbytes)
print(" ".join(f"{k}={v_}" for k, v_ in steps.items()))
