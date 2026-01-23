"""
Unit tests for phase.py - form evaluation and rep counting logic.
"""

import pytest
from app.phase import Phase, FormEvaluator, RepCounter


class TestFormEvaluator:
    """Tests for the FormEvaluator class."""
    
    def test_center_phase_always_good_form(self):
        """CENTER phase should always return good form (transitioning)."""
        evaluator = FormEvaluator(straight_threshold=150.0)
        
        result = evaluator.evaluate(Phase.CENTER, left_angle=90.0, right_angle=90.0)
        
        assert result["is_good_form"] is True
        assert result["feedback"] == "Transitioning..."
        assert result["target_arm"] is None
    
    def test_left_phase_checks_right_arm(self):
        """LEFT phase should evaluate the RIGHT arm."""
        evaluator = FormEvaluator(straight_threshold=150.0)
        
        result = evaluator.evaluate(Phase.LEFT, left_angle=90.0, right_angle=160.0)
        
        assert result["target_arm"] == "right"
        assert result["target_angle"] == 160.0
    
    def test_right_phase_checks_left_arm(self):
        """RIGHT phase should evaluate the LEFT arm."""
        evaluator = FormEvaluator(straight_threshold=150.0)
        
        result = evaluator.evaluate(Phase.RIGHT, left_angle=160.0, right_angle=90.0)
        
        assert result["target_arm"] == "left"
        assert result["target_angle"] == 160.0
    
    def test_good_form_when_angle_above_threshold(self):
        """Angle >= threshold should be good form."""
        evaluator = FormEvaluator(straight_threshold=150.0)
        
        # RIGHT phase, LEFT arm at 160° (above 150° threshold)
        result = evaluator.evaluate(Phase.RIGHT, left_angle=160.0, right_angle=90.0)
        
        assert result["is_good_form"] is True
        assert result["angle_deficit"] == 0.0
        assert "Good form" in result["feedback"]
    
    def test_good_form_when_angle_equals_threshold(self):
        """Angle exactly at threshold should be good form."""
        evaluator = FormEvaluator(straight_threshold=150.0)
        
        result = evaluator.evaluate(Phase.RIGHT, left_angle=150.0, right_angle=90.0)
        
        assert result["is_good_form"] is True
    
    def test_bad_form_when_angle_below_threshold(self):
        """Angle < threshold should be bad form."""
        evaluator = FormEvaluator(straight_threshold=150.0)
        
        # RIGHT phase, LEFT arm at 140° (below 150° threshold)
        result = evaluator.evaluate(Phase.RIGHT, left_angle=140.0, right_angle=90.0)
        
        assert result["is_good_form"] is False
        assert result["angle_deficit"] == 10.0  # 150 - 140
        assert "Extend" in result["feedback"]
    
    def test_missing_angle_returns_bad_form(self):
        """If target angle is None, should return bad form with message."""
        evaluator = FormEvaluator(straight_threshold=150.0)
        
        # RIGHT phase but left_angle is None
        result = evaluator.evaluate(Phase.RIGHT, left_angle=None, right_angle=90.0)
        
        assert result["is_good_form"] is False
        assert "Can't see" in result["feedback"]
    
    def test_custom_threshold(self):
        """Custom threshold should be respected."""
        # Strict threshold
        evaluator = FormEvaluator(straight_threshold=170.0)
        
        # 160° is good for 150 threshold but bad for 170 threshold
        result = evaluator.evaluate(Phase.RIGHT, left_angle=160.0, right_angle=90.0)
        
        assert result["is_good_form"] is False
        assert result["angle_deficit"] == 10.0
    
    def test_form_score_tracking(self):
        """Form score should track good/bad frames correctly."""
        evaluator = FormEvaluator(straight_threshold=150.0)
        
        # 2 good frames
        evaluator.evaluate(Phase.RIGHT, left_angle=160.0, right_angle=90.0)
        evaluator.evaluate(Phase.LEFT, left_angle=90.0, right_angle=170.0)
        
        # 1 bad frame
        evaluator.evaluate(Phase.RIGHT, left_angle=120.0, right_angle=90.0)
        
        # CENTER frames don't count
        evaluator.evaluate(Phase.CENTER, left_angle=90.0, right_angle=90.0)
        
        # 2/3 = 66.67%
        assert abs(evaluator.form_score - 66.67) < 0.1
    
    def test_form_score_no_frames(self):
        """Form score with no evaluated frames should be 0."""
        evaluator = FormEvaluator(straight_threshold=150.0)
        
        # Only CENTER phase (not counted)
        evaluator.evaluate(Phase.CENTER, left_angle=90.0, right_angle=90.0)
        
        assert evaluator.form_score == 0.0
    
    def test_reset_clears_tracking(self):
        """Reset should clear form tracking."""
        evaluator = FormEvaluator(straight_threshold=150.0)
        
        evaluator.evaluate(Phase.RIGHT, left_angle=160.0, right_angle=90.0)
        assert evaluator.form_score > 0
        
        evaluator.reset()
        assert evaluator.form_score == 0.0


class TestRepCounter:
    """Tests for the RepCounter class."""
    
    def test_initial_count_is_zero(self):
        """Initial rep count should be 0."""
        counter = RepCounter()
        assert counter.count == 0
    
    def test_center_phase_ignored(self):
        """CENTER phases should not affect count."""
        counter = RepCounter()
        
        counter.update(Phase.CENTER)
        counter.update(Phase.CENTER)
        counter.update(Phase.CENTER)
        
        assert counter.count == 0
    
    def test_first_non_center_sets_starting_side(self):
        """First LEFT or RIGHT phase becomes the starting side."""
        counter = RepCounter()
        
        count = counter.update(Phase.LEFT)
        
        assert count == 0  # No rep yet
        assert counter._starting_side == Phase.LEFT
    
    def test_complete_rep_left_right_left(self):
        """LEFT → RIGHT → LEFT should count as 1 rep."""
        counter = RepCounter()
        
        counter.update(Phase.LEFT)   # Start
        counter.update(Phase.RIGHT)  # Visit other side
        count = counter.update(Phase.LEFT)   # Return = 1 rep!
        
        assert count == 1
    
    def test_complete_rep_right_left_right(self):
        """RIGHT → LEFT → RIGHT should count as 1 rep."""
        counter = RepCounter()
        
        counter.update(Phase.RIGHT)  # Start
        counter.update(Phase.LEFT)   # Visit other side
        count = counter.update(Phase.RIGHT)  # Return = 1 rep!
        
        assert count == 1
    
    def test_center_between_phases_doesnt_affect_count(self):
        """CENTER phases between LEFT/RIGHT shouldn't affect counting."""
        counter = RepCounter()
        
        counter.update(Phase.LEFT)
        counter.update(Phase.CENTER)  # Transition
        counter.update(Phase.CENTER)  # Still transitioning
        counter.update(Phase.RIGHT)
        counter.update(Phase.CENTER)  # Transition
        count = counter.update(Phase.LEFT)
        
        assert count == 1
    
    def test_staying_on_same_side_no_rep(self):
        """Staying on same side (LEFT → LEFT → LEFT) should not count."""
        counter = RepCounter()
        
        counter.update(Phase.LEFT)
        counter.update(Phase.LEFT)
        count = counter.update(Phase.LEFT)
        
        assert count == 0
    
    def test_multiple_reps(self):
        """Multiple complete cycles should count correctly."""
        counter = RepCounter()
        
        # Rep 1: LEFT → RIGHT → LEFT
        counter.update(Phase.LEFT)
        counter.update(Phase.RIGHT)
        counter.update(Phase.LEFT)
        
        # Rep 2: LEFT → RIGHT → LEFT
        counter.update(Phase.RIGHT)
        count = counter.update(Phase.LEFT)
        
        assert count == 2
    
    def test_incomplete_rep_not_counted(self):
        """Incomplete cycle (LEFT → RIGHT) should not count."""
        counter = RepCounter()
        
        counter.update(Phase.LEFT)
        count = counter.update(Phase.RIGHT)
        
        assert count == 0
    
    def test_realistic_workout_sequence(self):
        """Test a realistic sequence with CENTER transitions."""
        counter = RepCounter()
        
        # Realistic: CENTER → LEFT → CENTER → RIGHT → CENTER → LEFT → CENTER → RIGHT → CENTER → LEFT
        phases = [
            Phase.CENTER,  # Starting position
            Phase.LEFT,    # First side
            Phase.CENTER,  # Transition
            Phase.RIGHT,   # Other side
            Phase.CENTER,  # Transition
            Phase.LEFT,    # Return = Rep 1!
            Phase.CENTER,  # Transition
            Phase.RIGHT,   # Other side
            Phase.CENTER,  # Transition
            Phase.LEFT,    # Return = Rep 2!
        ]
        
        for phase in phases:
            count = counter.update(phase)
        
        assert count == 2
    
    def test_reset_clears_everything(self):
        """Reset should clear count and internal state."""
        counter = RepCounter()
        
        counter.update(Phase.LEFT)
        counter.update(Phase.RIGHT)
        counter.update(Phase.LEFT)
        
        assert counter.count == 1
        
        counter.reset()
        
        assert counter.count == 0
        assert counter._starting_side is None
        assert counter._visited_other_side is False
    
    def test_count_property(self):
        """Count property should return current count."""
        counter = RepCounter()
        
        assert counter.count == 0
        
        counter.update(Phase.LEFT)
        counter.update(Phase.RIGHT)
        counter.update(Phase.LEFT)
        
        assert counter.count == 1
