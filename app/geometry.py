"""
Geometry utilities for pose analysis.

This module provides:
1. Angle calculation between three keypoints (e.g., shoulder-elbow-wrist)
2. Exponential Moving Average (EMA) smoothing to reduce flicker in angles

Key Concepts:
- We calculate the elbow angle as the angle at the "vertex" point (elbow)
  formed by the shoulder-elbow-wrist line segments.
- EMA smoothing: new_value = alpha * current + (1 - alpha) * previous
  Higher alpha = more responsive but noisier
  Lower alpha = smoother but more lag
"""

import math
from dataclasses import dataclass
from typing import Optional


@dataclass
class Point:
    """
    A 2D point representing a keypoint position.
    
    Attributes:
        x: Horizontal position (pixels from left)
        y: Vertical position (pixels from top)
        confidence: Model's confidence in this detection (0.0 to 1.0)
    """
    x: float
    y: float
    confidence: float = 1.0


def calculate_angle(p1: Point, vertex: Point, p2: Point) -> float:
    """
    Calculate the angle at the vertex point formed by p1-vertex-p2.
    
    This uses the dot product formula:
    cos(angle) = (v1 · v2) / (|v1| * |v2|)
    
    Where v1 = p1 - vertex and v2 = p2 - vertex
    
    Args:
        p1: First point (e.g., shoulder)
        vertex: Middle point where angle is measured (e.g., elbow)
        p2: Third point (e.g., wrist)
    
    Returns:
        Angle in degrees (0-180). A straight arm ≈ 180°, bent arm < 180°
    
    Example:
        >>> shoulder = Point(100, 100, 0.9)
        >>> elbow = Point(150, 150, 0.9)
        >>> wrist = Point(200, 150, 0.9)
        >>> angle = calculate_angle(shoulder, elbow, wrist)
        >>> # Returns angle at elbow joint
    """
    # Vector from vertex to p1
    v1_x = p1.x - vertex.x
    v1_y = p1.y - vertex.y
    
    # Vector from vertex to p2
    v2_x = p2.x - vertex.x
    v2_y = p2.y - vertex.y
    
    # Dot product: v1 · v2 = v1_x*v2_x + v1_y*v2_y
    dot_product = v1_x * v2_x + v1_y * v2_y
    
    # Magnitudes: |v| = sqrt(x² + y²)
    magnitude_v1 = math.sqrt(v1_x ** 2 + v1_y ** 2)
    magnitude_v2 = math.sqrt(v2_x ** 2 + v2_y ** 2)
    
    # Avoid division by zero (if points overlap)
    if magnitude_v1 < 1e-6 or magnitude_v2 < 1e-6:
        return 0.0
    
    # cos(angle) = dot / (|v1| * |v2|)
    # Clamp to [-1, 1] to handle floating point errors
    cos_angle = dot_product / (magnitude_v1 * magnitude_v2)
    cos_angle = max(-1.0, min(1.0, cos_angle))
    
    # Convert from radians to degrees
    angle_radians = math.acos(cos_angle)
    angle_degrees = math.degrees(angle_radians)
    
    return angle_degrees


class AngleSmoother:
    """
    Exponential Moving Average (EMA) smoother for angle values.
    
    EMA Formula: smoothed = alpha * current + (1 - alpha) * previous
    
    This reduces frame-to-frame jitter in angle measurements while
    remaining responsive to actual movement.
    
    Attributes:
        alpha: Smoothing factor (0.0-1.0). Higher = more responsive.
        _value: Current smoothed value (None if no data yet)
    """
    
    def __init__(self, alpha: float = 0.8):
        """
        Initialize the smoother.
        
        Args:
            alpha: Smoothing factor. 0.8 means 80% current value, 20% history.
                   - 1.0 = no smoothing (always use current value)
                   - 0.5 = equal weight to current and history
                   - 0.1 = very smooth but laggy
        """
        self.alpha = alpha
        self._value: Optional[float] = None
    
    def update(self, value: float) -> float:
        """
        Add a new measurement and return the smoothed value.
        
        Args:
            value: The new angle measurement in degrees
            
        Returns:
            The smoothed angle value
        """
        if self._value is None:
            # First value: just use it directly
            self._value = value
        else:
            # EMA: new_smoothed = alpha * current + (1 - alpha) * previous
            self._value = self.alpha * value + (1 - self.alpha) * self._value
        
        return self._value
    
    def reset(self) -> None:
        """Reset the smoother to initial state."""
        self._value = None
    
    @property
    def value(self) -> Optional[float]:
        """Get the current smoothed value (None if no data)."""
        return self._value


def min_confidence(points: list[Point]) -> float:
    """
    Get the minimum confidence among a list of points.
    
    Useful for determining if all keypoints in a chain (e.g., arm)
    meet the confidence threshold.
    
    Args:
        points: List of Point objects
        
    Returns:
        The minimum confidence value, or 0.0 if list is empty
    """
    if not points:
        return 0.0
    return min(p.confidence for p in points)
