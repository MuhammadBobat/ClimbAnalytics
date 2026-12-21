"""
Step 0.5.5 stage 3 (STAGE3_PROTOCOL.md section 3; STAGE3_DECISION_DRAFT.md D-039 draft): the two pre-fixed rule
families. Pure NumPy, no data access. All settings are assistant choices with no literature source
(engineering heuristic, validate empirically); see the protocol. Positive class = volume (1).

Family A: volume if S <= t; t = midpoint of the tied-best candidates by balanced accuracy.
Family B: logistic regression on (S/255, V/255): minimise 0.5*||w||^2 + C * sum_i c_i * log(1 + exp(-y_i z_i)),
C = 1.0, intercept unpenalised, c = n / (2 n_class); Newton-Raphson from zero; volume if z >= 0.
"""
from __future__ import annotations

import numpy as np

C_REG = 1.0
NEWTON_TOL = 1e-10
NEWTON_MAX_ITER = 100


def balanced_accuracy(pred: np.ndarray, y: np.ndarray) -> float:
    pred, y = np.asarray(pred, bool), np.asarray(y, bool)
    return 0.5 * (float(pred[y].mean()) + float((~pred[~y]).mean()))


def fit_threshold(s: np.ndarray, y: np.ndarray) -> dict:
    """Family A. Candidates = midpoints of consecutive distinct S values. Returns t, the tied candidates and the score."""
    s, y = np.asarray(s, float), np.asarray(y, bool)
    v = np.unique(s)
    if len(v) < 2 or y.all() or (~y).all():
        raise ValueError("need two classes and at least two distinct S values")
    cands = (v[:-1] + v[1:]) / 2.0
    scores = np.array([balanced_accuracy(s <= t, y) for t in cands])
    best = scores.max()
    tied = cands[np.isclose(scores, best, rtol=0, atol=1e-12)]
    return dict(t=float((tied.min() + tied.max()) / 2.0), best_balanced_accuracy=float(best),
                n_candidates=len(cands), n_tied=len(tied), tied_min=float(tied.min()), tied_max=float(tied.max()))


def predict_threshold(s, t: float) -> np.ndarray:
    return np.asarray(s, float) <= t


def _objective(theta, X, ypm, cw, C):
    w, b = theta[:-1], theta[-1]
    z = X @ w + b
    return 0.5 * float(w @ w) + C * float((cw * np.logaddexp(0.0, -ypm * z)).sum())


def fit_logistic(X: np.ndarray, y: np.ndarray, C: float = C_REG) -> dict:
    """Family B. X (n, d) as given (the caller passes S/255, V/255), y bool (volume = True)."""
    X, y = np.asarray(X, float), np.asarray(y, bool)
    n, d = X.shape
    n1, n0 = int(y.sum()), int((~y).sum())
    if n1 == 0 or n0 == 0:
        raise ValueError("need two classes")
    cw = np.where(y, n / (2.0 * n1), n / (2.0 * n0))
    ypm = np.where(y, 1.0, -1.0)
    theta = np.zeros(d + 1)
    reg = np.diag([1.0] * d + [0.0])
    Xb = np.hstack([X, np.ones((n, 1))])
    converged, it = False, 0
    for it in range(1, NEWTON_MAX_ITER + 1):
        z = Xb @ theta
        p = 1.0 / (1.0 + np.exp(np.clip(ypm * z, -700, 700)))  # sigma(-y z)
        grad = reg @ theta - C * (Xb.T @ (cw * ypm * p))
        wgt = C * cw * p * (1.0 - p)
        hess = reg + (Xb * wgt[:, None]).T @ Xb
        step = np.linalg.solve(hess + 1e-12 * np.eye(d + 1), grad)
        theta = theta - step
        if np.abs(step).max() < NEWTON_TOL:
            converged = True
            break
    return dict(w=theta[:-1].tolist(), b=float(theta[-1]), converged=converged, iterations=it,
                objective=_objective(theta, X, ypm, cw, C),
                C=C, n_volume=n1, n_not_volume=n0)


def decision(X, w, b) -> np.ndarray:
    return np.asarray(X, float) @ np.asarray(w, float) + b


def predict_logistic(X, w, b) -> np.ndarray:
    return decision(X, w, b) >= 0.0
