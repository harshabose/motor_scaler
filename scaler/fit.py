from dataclasses import dataclass
from typing import List

@dataclass
class Statistics:
    slope: float
    intercept: float
    r_square: float

@dataclass
class LinearExtrapolation:
    data_x: List[float]
    data_y: List[float]
    statistics: Statistics
    min_r_square: float = 0.99

    def __init__(self, x: List[float], y: List[float], min_r_square: float = 0.99):
        self.data_x = x
        self.data_y = y
        self.min_r_square = min_r_square

        self.statistics = self.calc_r_square(x=self.data_x, y=self.data_y)

        if self.statistics.r_square < self.min_r_square:
            raise ValueError(
                f"r_square ({self.statistics.r_square:.4f}) is below minimum required ({self.min_r_square})")

    def y(self, x: float) -> float:
        return self.statistics.slope * x + self.statistics.intercept

    def x(self, y: float) -> float:
        """inverse of y(): the x that gives this y"""
        if self.statistics.slope == 0:
            raise ValueError("slope is zero; fit cannot be inverted")
        return (y - self.statistics.intercept) / self.statistics.slope

    @staticmethod
    def calc_r_square(x: List[float], y: List[float]) -> Statistics:
        n = len(x)
        if n < 2 or len(y) != n:
            raise ValueError("x and y must contain at least 2 points and be of equal length")

        mean_x = sum(x) / n
        mean_y = sum(y) / n

        ss_xx = sum((xi - mean_x) ** 2 for xi in x)
        ss_yy = sum((yi - mean_y) ** 2 for yi in y)
        ss_xy = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))

        if ss_xx == 0:
            raise ValueError("variance of x is zero (all x values are identical)")

        slope: float = ss_xy / ss_xx
        intercept: float = mean_y - (slope * mean_x)

        if ss_yy == 0:
            return Statistics(slope, intercept, 1.0)
        else:
            return Statistics(slope, intercept, (ss_xy * ss_xy) / (ss_xx * ss_yy))