# Supplementary technical notes

## Natural cubic spline equations
For knots $(x_i,y_i)$, let $M_i=S''(x_i)$ and $h_i=x_{i+1}-x_i$. Internal second derivatives satisfy
\[
h_{i-1}M_{i-1}+2(h_{i-1}+h_i)M_i+h_iM_{i+1}
=6\left(\frac{y_{i+1}-y_i}{h_i}-\frac{y_i-y_{i-1}}{h_{i-1}}\right).
\]
Natural boundary conditions are $M_0=M_{n-1}=0$. The system is tridiagonal and is solved by forward elimination and back substitution (Thomas algorithm).

## K-means objective
For standardized daily feature vectors $z_i$, K-means minimizes
\[
\sum_{j=1}^{k}\sum_{z_i\in C_j}\|z_i-\mu_j\|_2^2.
\]
The Euclidean norm makes large feature deviations contribute quadratically. Standardization prevents the numerical scale of daily maximum values from dominating solely because of units or range.

## Interpreting the experiments
Random holdout errors can fluctuate with missing fraction because a random set of 30% gaps can be easier than a particular 20% realization; averaging 10 masks per fraction reduces this. Contiguous-gap tests are more directly informative about the loss of local information. Precision comparison tests the arithmetic in the spline solver, not the uncertainty of the measurements.

## About the data
The NEA values are provisional and most likely 24-hour running means (stated for PM10 on the portal; PM2.5 behaves the same way, with lag-1 autocorrelation 0.998). A running mean is smooth, which is the best case for spline interpolation. In the noise experiment, Gaussian noise is added to a copy of the retained values only.
