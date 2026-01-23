"""
Unit tests for geometry.py - angle calculations and smoothing.
"""

import pytest
import math
from app.geometry import Point, calculate_angle, AngleSmoother, min_confidence


class TestCalculateAngle:
    """Tests for the calculate_angle function."""
    
    def test_straight_line_180_degrees(self):
        """Three points in a straight line should give 180°."""
        # Horizontal line: shoulder - elbow - wrist
        p1 = Point(0, 0, 1.0)
        vertex = Point(100, 0, 1.0)
        p2 = Point(200, 0, 1.0)
        
        angle = calculate_angle(p1, vertex, p2)
        assert abs(angle - 180.0) < 0.01
    
    def test_right_angle_90_degrees(self):
        """Points forming an L shape should give 90°."""
        # L-shape: shoulder above, elbow at corner, wrist to the right
        p1 = Point(100, 0, 1.0)    # shoulder (above)
        vertex = Point(100, 100, 1.0)  # elbow (corner)
        p2 = Point(200, 100, 1.0)  # wrist (to the right)
        
        angle = calculate_angle(p1, vertex, p2)
        assert abs(angle - 90.0) < 0.01
    
    def test_45_degree_angle(self):
        """Points at 45° should give approximately 45°."""
        # Vertex at origin, p1 along positive x-axis, p2 at 45° from p1
        vertex = Point(0, 0, 1.0)
        p1 = Point(100, 0, 1.0)  # Along x-axis
        p2 = Point(70.71, 70.71, 1.0)  # 45° from x-axis (cos(45)≈0.707, sin(45)≈0.707)
        
        angle = calculate_angle(p1, vertex, p2)
        assert abs(angle - 45.0) < 0.5
    
    def test_obtuse_angle_135_degrees(self):
        """Test an obtuse angle of 135°."""
        p1 = Point(0, 0, 1.0)
        vertex = Point(100, 0, 1.0)
        # 135° means 45° from the opposite direction
        p2 = Point(100 + 70.71, -70.71, 1.0)  # roughly 45° above the line
        
        angle = calculate_angle(p1, vertex, p2)
        assert abs(angle - 135.0) < 1.0  # Allow small tolerance
    
    def test_zero_length_vector_returns_zero(self):
        """If vertex equals another point, should return 0 (avoid div by zero)."""
        p1 = Point(100, 100, 1.0)
        vertex = Point(100, 100, 1.0)  # Same as p1
        p2 = Point(200, 100, 1.0)
        
        angle = calculate_angle(p1, vertex, p2)
        assert angle == 0.0
    
    def test_all_points_same_returns_zero(self):
        """All points at same location should return 0."""
        p = Point(50, 50, 1.0)
        angle = calculate_angle(p, p, p)
        assert angle == 0.0
    
    def test_acute_angle_60_degrees(self):
        """Test a 60° angle."""
        # Vertex at origin, p1 along positive x-axis, p2 at 60° from p1
        vertex = Point(0, 0, 1.0)
        p1 = Point(100, 0, 1.0)  # Along x-axis
        p2 = Point(50, 86.6, 1.0)  # 60° from x-axis (cos(60)=0.5, sin(60)≈0.866)
        
        angle = calculate_angle(p1, vertex, p2)
        assert abs(angle - 60.0) < 1.0
    
    def test_typical_bent_arm_angle(self):
        """Test a typical bent arm angle (~90-120°)."""
        shoulder = Point(100, 100, 0.95)
        elbow = Point(150, 180, 0.90)
        wrist = Point(120, 250, 0.85)
        
        angle = calculate_angle(shoulder, elbow, wrist)
        # Should be some angle between 0 and 180
        assert 0 < angle < 180
    
    def test_typical_extended_arm_angle(self):
        """Extended arm should be close to 180°."""
        shoulder = Point(100, 100, 0.95)
        elbow = Point(200, 100, 0.90)
        wrist = Point(300, 100, 0.85)
        
        angle = calculate_angle(shoulder, elbow, wrist)
        assert angle > 170  # Nearly straight


class TestAngleSmoother:
    """Tests for the AngleSmoother EMA class."""
    
    def test_first_value_returned_unchanged(self):
        """First value should be returned without smoothing."""
        smoother = AngleSmoother(alpha=0.8)
        result = smoother.update(150.0)
        assert result == 150.0
    
    def test_ema_smoothing_formula(self):
        """Test the EMA formula: new = alpha * current + (1-alpha) * previous."""
        smoother = AngleSmoother(alpha=0.8)
        
        # First value
        smoother.update(100.0)
        
        # Second value: should be 0.8 * 120 + 0.2 * 100 = 96 + 20 = 116
        result = smoother.update(120.0)
        expected = 0.8 * 120.0 + 0.2 * 100.0
        assert abs(result - expected) < 0.001
    
    def test_alpha_1_no_smoothing(self):
        """Alpha=1.0 should always return the current value (no smoothing)."""
        smoother = AngleSmoother(alpha=1.0)
        smoother.update(100.0)
        result = smoother.update(150.0)
        assert result == 150.0
    
    def test_alpha_0_infinite_smoothing(self):
        """Alpha=0.0 should always keep the first value."""
        smoother = AngleSmoother(alpha=0.0)
        smoother.update(100.0)
        result = smoother.update(200.0)
        assert result == 100.0
    
    def test_convergence_to_stable_value(self):
        """Repeated same value should converge to that value."""
        smoother = AngleSmoother(alpha=0.5)
        smoother.update(100.0)
        
        # Feed 150 multiple times
        for _ in range(20):
            result = smoother.update(150.0)
        
        # Should converge to 150
        assert abs(result - 150.0) < 0.1
    
    def test_reset_clears_state(self):
        """Reset should clear the internal state."""
        smoother = AngleSmoother(alpha=0.8)
        smoother.update(100.0)
        smoother.update(120.0)
        
        smoother.reset()
        
        assert smoother.value is None
        # Next value should be returned unchanged
        result = smoother.update(180.0)
        assert result == 180.0
    
    def test_value_property(self):
        """Value property should return current smoothed value."""
        smoother = AngleSmoother(alpha=0.8)
        assert smoother.value is None
        
        smoother.update(100.0)
        assert smoother.value == 100.0


class TestMinConfidence:
    """Tests for the min_confidence function."""
    
    def test_empty_list_returns_zero(self):
        """Empty list should return 0.0."""
        result = min_confidence([])
        assert result == 0.0
    
    def test_single_point(self):
        """Single point should return its confidence."""
        points = [Point(0, 0, 0.75)]
        result = min_confidence(points)
        assert result == 0.75
    
    def test_multiple_points_returns_minimum(self):
        """Should return the minimum confidence."""
        points = [
            Point(0, 0, 0.9),
            Point(10, 10, 0.7),
            Point(20, 20, 0.85),
        ]
        result = min_confidence(points)
        assert result == 0.7
    
    def test_all_same_confidence(self):
        """All same confidence should return that value."""
        points = [
            Point(0, 0, 0.8),
            Point(10, 10, 0.8),
            Point(20, 20, 0.8),
        ]
        result = min_confidence(points)
        assert result == 0.8
