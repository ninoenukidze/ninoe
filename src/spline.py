"""Natural cubic spline interpolation implemented from scratch.

The spline is written in terms of the second derivatives M_i at the knots.
For knots x_0 < ... < x_n with h_i = x_{i+1} - x_i, the interior conditions

    h_{i-1} M_{i-1} + 2 (h_{i-1} + h_i) M_i + h_i M_{i+1}
        = 6 [ (y_{i+1} - y_i) / h_i - (y_i - y_{i-1}) / h_{i-1} ],   i = 1..n-1

with natural end conditions M_0 = M_n = 0 form a strictly diagonally dominant
symmetric tridiagonal system, solved with the Thomas algorithm in O(n).
All arithmetic is carried out in the requested floating-point type so that
float32 and float64 can be compared.
"""
import numpy as np


def thomas(a, b, c, d):
    """Solve a tridiagonal system. a: sub-diagonal (len m-1), b: diagonal (len m),
    c: super-diagonal (len m-1), d: right-hand side (len m). Dtype of b is used."""
    dt = b.dtype
    m = len(b)
    cp = np.empty(m, dtype=dt)
    dp = np.empty(m, dtype=dt)
    cp[0] = c[0] / b[0] if m > 1 else 0
    dp[0] = d[0] / b[0]
    for i in range(1, m):
        denom = b[i] - a[i - 1] * cp[i - 1]
        if i < m - 1:
            cp[i] = c[i] / denom
        dp[i] = (d[i] - a[i - 1] * dp[i - 1]) / denom
    x = np.empty(m, dtype=dt)
    x[-1] = dp[-1]
    for i in range(m - 2, -1, -1):
        x[i] = dp[i] - cp[i] * x[i + 1]
    return x


class NaturalCubicSpline:
    def __init__(self, x, y, dtype=np.float64):
        x = np.asarray(x, dtype=dtype)
        y = np.asarray(y, dtype=dtype)
        if np.any(np.diff(x) <= 0):
            raise ValueError("knots must be strictly increasing")
        self.dtype = np.dtype(dtype)
        self.x, self.y = x, y
        n = len(x) - 1
        h = np.diff(x)
        self.h = h
        M = np.zeros(n + 1, dtype=dtype)
        if n >= 2:
            slope = np.diff(y) / h
            rhs = dtype(6) * np.diff(slope)
            diag = dtype(2) * (h[:-1] + h[1:])
            off = h[1:-1]
            M[1:-1] = thomas(off, diag, off, rhs)
        self.M = M

    def _locate(self, xe):
        i = np.searchsorted(self.x, xe, side="right") - 1
        return np.clip(i, 0, len(self.x) - 2)

    def __call__(self, xe, deriv=0):
        dt = self.dtype.type
        xe = np.asarray(xe, dtype=self.dtype)
        i = self._locate(xe)
        x0, x1 = self.x[i], self.x[i + 1]
        y0, y1 = self.y[i], self.y[i + 1]
        M0, M1 = self.M[i], self.M[i + 1]
        h = self.h[i]
        A, B = x1 - xe, xe - x0
        six = dt(6)
        if deriv == 0:
            return (M0 * A**3 + M1 * B**3) / (six * h) + (y0 / h - M0 * h / six) * A + (y1 / h - M1 * h / six) * B
        if deriv == 1:
            two = dt(2)
            return (-M0 * A**2 + M1 * B**2) / (two * h) - (y0 / h - M0 * h / six) + (y1 / h - M1 * h / six)
        if deriv == 2:
            return (M0 * A + M1 * B) / h
        raise ValueError("deriv must be 0, 1 or 2")

    def system_matrix(self):
        """Dense interior matrix (float64) — used only for condition numbers."""
        h = self.h.astype(np.float64)
        m = len(h) - 1
        T = np.diag(2 * (h[:-1] + h[1:]))
        T += np.diag(h[1:-1], 1) + np.diag(h[1:-1], -1)
        return T
