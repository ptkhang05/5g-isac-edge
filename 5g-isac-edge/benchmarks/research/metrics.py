"""Independent scoring. GOSPA: https://arxiv.org/abs/1601.05585

Assignment API: https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linear_sum_assignment.html
"""
import numpy as np
from scipy.optimize import linear_sum_assignment


def match_detections(truth, estimates, scales=(3.0, 1.0)):
    """One-to-one matching inside an elliptical gate; GOSPA p=2, alpha=2, c=1.

    GOSPA uses normalized range/velocity coordinates and is dimensionless.
    RMSE is conditional on valid matches; empty matches produce None, not zero.
    """
    truth = np.asarray(truth, dtype=float).reshape(-1, 2)
    estimates = np.asarray(estimates, dtype=float).reshape(-1, 2)
    scales = np.asarray(scales, dtype=float)
    if scales.shape != (2,) or np.any(scales <= 0):
        raise ValueError('Two positive scales required')
    if not np.isfinite(truth).all() or not np.isfinite(estimates).all():
        raise ValueError('Non-finite detection')
    n, m = len(truth), len(estimates)
    pairs = []
    gospa2 = (n + m) / 2
    if n and m:
        distance2 = np.sum(((truth[:, None] - estimates[None, :]) / scales) ** 2, axis=2)
        # Large cost gives maximum-cardinality gated matching before distance.
        rows, cols = linear_sum_assignment(np.where(distance2 < 1, distance2, 1e9))
        pairs = [(int(i), int(j)) for i, j in zip(rows, cols) if distance2[i, j] < 1]
        rows, cols = linear_sum_assignment(np.minimum(distance2, 1))
        gospa2 = float(np.minimum(distance2[rows, cols], 1).sum() + abs(n - m) / 2)
    error = np.array([truth[i] - estimates[j] for i, j in pairs]).reshape(-1, 2)
    rmse = np.sqrt(np.mean(error ** 2, axis=0)) if pairs else (None, None)
    return dict(tp=len(pairs), fp=m-len(pairs), fn=n-len(pairs), pairs=pairs,
                range_rmse_m=None if rmse[0] is None else float(rmse[0]),
                velocity_rmse_mps=None if rmse[1] is None else float(rmse[1]),
                gospa_scaled=float(np.sqrt(gospa2)))


def detection_metrics(truth, estimates, scales=(3.0, 1.0)):
    result = match_detections(truth, estimates, scales)
    result.pop('pairs')
    result['recall'] = result['tp'] / len(truth) if len(truth) else None
    result['precision'] = result['tp'] / len(estimates) if len(estimates) else None
    return result
