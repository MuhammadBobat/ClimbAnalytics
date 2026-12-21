import sys, hashlib, struct
sys.path.insert(0, ".")
import numpy as np
import metrics
rng = np.random.default_rng(777)
res = []
# (1) np.sum alone on fixed arrays of many lengths
for n in (50, 129, 1000, 5000, 20000, 33000):
    a = np.abs(rng.normal(size=n)) * 1e-3
    res.append(("sum", n, struct.pack("<d", float(np.sum(a))).hex()))
# (2) compute_sparc on synthetic speed windows at the padding settings of 5.1a (n_fft = 2**(ceil(log2 N)+pad))
for N in (90, 180):
    t = np.arange(N) / 60.0
    v = np.abs(np.sin(2 * np.pi * 0.7 * t) + 0.3 * rng.normal(size=N)) + 0.05
    for pad in (0, 4, 8):
        nfft = 2 ** (int(np.ceil(np.log2(N))) + pad)
        r = metrics.compute_sparc(t, v, amp_threshold=0.05, omega_c_max=10.0 * 2 * np.pi, n_fft=nfft)
        res.append(("sparc", f"N={N} pad={pad}", struct.pack("<d", r).hex()))
print(sys.version.split()[0], "numpy", np.__version__)
for r in res: print("  ", *r)
