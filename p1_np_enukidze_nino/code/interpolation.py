"""Natural cubic spline interpolation implemented with a typed Thomas solver."""
import numpy as np

def natural_cubic_spline(x_obs, y_obs, x_query, dtype=np.float64):
    """Evaluate a natural cubic spline through strictly increasing observations.

    Natural boundary conditions set the second derivative to zero at both ends.
    The tridiagonal system is solved using the Thomas algorithm in the requested
    floating-point dtype, allowing a meaningful float32/float64 comparison.
    """
    dt = np.dtype(dtype).type
    x = np.asarray(x_obs, dtype=dt)
    y = np.asarray(y_obs, dtype=dt)
    q = np.asarray(x_query, dtype=dt)
    if x.ndim != 1 or y.ndim != 1 or len(x) != len(y) or len(x) < 3:
        raise ValueError("Need at least three paired one-dimensional observations.")
    if np.any(np.diff(x) <= 0):
        raise ValueError("x_obs must be strictly increasing.")
    h = np.diff(x)
    n = len(x)
    m = np.zeros(n, dtype=dt)  # second derivatives; natural endpoints = 0
    if n > 2:
        lower = h[1:-1].copy()
        diag = (2*(h[:-1] + h[1:])).astype(dt)
        upper = h[1:].copy()
        rhs = (6*((y[2:]-y[1:-1])/h[1:] -
                  (y[1:-1]-y[:-2])/h[:-1])).astype(dt)
        # Thomas forward elimination
        for i in range(1, len(diag)):
            w = lower[i-1] / diag[i-1]
            diag[i] = diag[i] - w*upper[i-1]
            rhs[i] = rhs[i] - w*rhs[i-1]
        sol = np.zeros_like(rhs)
        sol[-1] = rhs[-1] / diag[-1]
        for i in range(len(sol)-2, -1, -1):
            sol[i] = (rhs[i] - upper[i]*sol[i+1]) / diag[i]
        m[1:-1] = sol

    idx = np.searchsorted(x, q, side="right") - 1
    idx = np.clip(idx, 0, n-2)
    hi = h[idx]
    a = (x[idx+1] - q) / hi
    b = (q - x[idx]) / hi
    result = (a*y[idx] + b*y[idx+1] +
              ((a**3-a)*m[idx] + (b**3-b)*m[idx+1])*(hi**2)/6)
    # Linear endpoint extrapolation is deliberately avoided in the experiment.
    return np.asarray(result, dtype=dt)

def reconstruct_series(values, observed_mask, dtype=np.float64):
    values = np.asarray(values, dtype=dtype)
    idx = np.arange(len(values), dtype=dtype)
    known = np.flatnonzero(observed_mask)
    if len(known) < 3:
        raise ValueError("At least three observed points are required.")
    missing = np.flatnonzero(~observed_mask)
    out = values.copy()
    if len(missing):
        out[missing] = natural_cubic_spline(idx[known], values[known],
                                            idx[missing], dtype=dtype)
    return out
