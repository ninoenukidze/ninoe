# Oral defence preparation: 10 likely questions

## 1. Why did you choose cubic spline interpolation?
A cubic spline uses piecewise cubic polynomials and joins them with continuous first and second derivatives. It gives a smooth reconstruction without forcing one high-degree polynomial through all observations.

## 2. What does the natural boundary condition mean?
It sets the second derivative at the first and last knots to zero. This is a modelling assumption about endpoint curvature, not a universal physical law.

## 3. How does the spline calculate the missing values?
It first solves a tridiagonal linear system for the second derivatives at observed knots. It then evaluates the cubic polynomial on the interval containing each missing time point.

## 4. Why use the Thomas algorithm?
The spline system is tridiagonal. Thomas elimination solves this structure in linear time and uses less work than a general dense matrix solver.

## 5. What is the difference between L2 and L-infinity error?
L2 RMSE summarizes typical error while penalizing larger deviations quadratically. L-infinity is the single largest absolute error. A method can have a good RMSE but still have one bad reconstruction, which L-infinity reveals.

## 6. Why does a long missing gap produce larger error?
The spline has fewer nearby observed knots to constrain its shape. The curve can deviate more from the hidden reference inside a long gap.

## 7. Why is error not perfectly increasing as the random missing fraction rises?
The number of missing values is not the only factor. The random locations matter. A larger random holdout can happen to remove easy points, while a smaller one may remove points near a sharp pollution episode.

## 8. Why compare float32 and float64?
Floating-point precision can affect the solution of the spline system. In this experiment the two reconstructions differ by only about 1e-6 µg/m³, much less than interpolation error, so precision is not the main error source here.

## 9. What does K-means do, and what are its limitations?
K-means assigns daily feature vectors to the nearest of three centroids by minimizing within-cluster squared Euclidean distance. It is sensitive to scaling and initialization, and it assumes roughly compact clusters. Its three groups are exploratory, not official pollution-health categories.

## 10. Can you conclude that Kutaisi had these pollution levels?
No. The experiment uses generated values, not actual monitoring records. It tests the numerical workflow. To make empirical claims, I would obtain quality-controlled hourly station data, record station and date metadata, rerun the same masking experiments, and report the new results.
