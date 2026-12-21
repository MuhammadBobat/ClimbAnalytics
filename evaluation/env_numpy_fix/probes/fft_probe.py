import numpy as np, hashlib, sys
rng = np.random.default_rng(12345)
out = []
for N in (70, 91, 120, 150):               # window lengths like the 1-3 s windows
    v = np.abs(rng.normal(size=N)) + 0.1
    for pad in (0, 2, 4, 6, 8):
        nfft = 2 ** (int(np.ceil(np.log2(N))) + pad)
        s = np.abs(np.fft.rfft(v, n=nfft))   # only an FFT and np.abs: no binary operator on a local array
        out.append(hashlib.sha256(s.tobytes()).hexdigest()[:12])
print(sys.version.split()[0], "numpy", np.__version__, " ".join(out))
