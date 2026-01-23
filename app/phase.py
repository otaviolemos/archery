"""
Phase Detection for Archer Pushups.

This module determines which phase of the archer pushup the person is in:
- LEFT: Going down to the left (left arm bends, right arm extends)
- RIGHT: Going down to the right (right arm bends, left arm extends)
- CENTER: Neutral position (transitioning or standard pushup position)

Detection Logic:
----------------
In a FRONT-FACING camera view:
- When person goes DOWN-RIGHT, their hands shift RIGHT relative to torso
- When person goes DOWN-LEFT, their hands shift LEFT relative to torso

We compute:
    s = (torsoX - midHandsX) / shoulderWidth

Where:
- torsoX = midpoint of shoulders (or hips as fallback)
- midHandsX = midpoint of wrists
- shoulderWidth = distance between shoulders (for normalization)

If s < -threshold: hands are right of torso → person going RIGHT
If s > +threshold: hands are left of torso → person going LEFT
Else: CENTER

Debouncing:
-----------
To avoid rapid phase switching due to noise, we require N consecutive
frames with the same raw phase before changing the reported phase.
"""

from enum import Enum
from typing import Optional

from .pose import PoseKeypoints


class Phase(Enum):
    """
    Exercise phase enumeration.
    
    For archer pushups (named by direction person is going):
    - LEFT: Going down to the left, left arm bends, RIGHT arm should be extended
    - RIGHT: Going down to the right, right arm bends, LEFT arm should be extended
    - CENTER: Neutral/transitioning position
    """
    LEFT = "LEFT"
    RIGHT = "RIGHT"
    CENTER = "CENTER"


class PhaseDetector:
    """
    Detects and debounces the exercise phase from pose keypoints.
    
    The detector:
    1. Computes a "shift score" based on hand position vs torso
    2. Thresholds this score to get a raw phase
    3. Debounces the raw phase (requires N consecutive frames)
    
    Usage:
        detector = PhaseDetector(threshold=0.10, debounce_frames=6)
        phase = detector.update(keypoints)
    """
    
    def __init__(
        self, 
        threshold: float = 0.10, 
        debounce_frames: int = 6,
        min_confidence: float = 0.30
    ):
        """
        Initialize the phase detector.
        
        Args:
            threshold: The normalized shift score threshold.
                      Values between -threshold and +threshold are CENTER.
                      Default 0.10 means hands must shift 10% of shoulder
                      width to register as LEFT or RIGHT.
                      
            debounce_frames: Number of consecutive frames required to
                            change phase. Higher = more stable but slower
                            to respond. Default 6 at 30fps = 0.2 seconds.
                            
            min_confidence: Minimum keypoint confidence required.
                           If key points are below this, phase stays unchanged.
        """
        self.threshold = threshold
        self.debounce_frames = debounce_frames
        self.min_confidence = min_confidence
        
        # Current confirmed phase (what we report)
        self._current_phase: Phase = Phase.CENTER
        
        # Candidate phase (raw detection, might change)
        self._candidate_phase: Phase = Phase.CENTER
        
        # How many consecutive frames we've seen the candidate
        self._candidate_count: int = 0
    
    def update(self, keypoints: Optional[PoseKeypoints]) -> Phase:
        """
        Update phase detection with new keypoints.
        
        Args:
            keypoints: Detected pose keypoints, or None if detection failed
            
        Returns:
            The current (debounced) phase. Note this may not change
            immediately when the raw detection changes.
        """
        if keypoints is None:
            # No detection: keep current phase, don't reset debounce
            return self._current_phase
        
        # Compute raw (un-debounced) phase from keypoints
        raw_phase = self._compute_raw_phase(keypoints)
        
        if raw_phase is None:
            # Could not compute (missing keypoints): keep current
            return self._current_phase
        
        # Debounce logic
        if raw_phase == self._candidate_phase:
            # Same as candidate: increment counter
            self._candidate_count += 1
        else:
            # Different: reset to new candidate
            self._candidate_phase = raw_phase
            self._candidate_count = 1
        
        # If we've seen the candidate enough times, confirm it
        if self._candidate_count >= self.debounce_frames:
            self._current_phase = self._candidate_phase
        
        return self._current_phase
    
    def _compute_raw_phase(self, kp: PoseKeypoints) -> Optional[Phase]:
        """
        Compute the raw (un-debounced) phase from keypoints.
        
        Algorithm:
        1. Compute torsoX = midpoint of shoulders (or hips)
        2. Compute midHandsX = midpoint of wrists
        3. Compute shoulderWidth for normalization
        4. Compute shift score s = (torsoX - midHandsX) / shoulderWidth
        5. Threshold: s < -T → LEFT, s > +T → RIGHT, else CENTER
        
        Returns:
            Raw Phase, or None if cannot compute (missing keypoints)
        """
        # Get torso X position (prefer shoulders, fallback to hips)
        torso_x = self._get_torso_x(kp)
        if torso_x is None:
            return None
        
        # Get midpoint of hands
        hands_x = self._get_hands_midpoint_x(kp)
        if hands_x is None:
            return None
        
        # Get shoulder width for normalization
        shoulder_width = self._get_shoulder_width(kp)
        if shoulder_width is None or shoulder_width < 1e-6:
            # Fallback: use a reasonable default or skip normalization
            shoulder_width = 100.0  # Assume ~100 pixels
        
        # Compute normalized shift score
        # Positive when hands are LEFT of torso (from camera POV)
        # Negative when hands are RIGHT of torso
        eps = 1e-6
        shift_score = (torso_x - hands_x) / max(shoulder_width, eps)
        
        # Apply threshold
        # Phase is named by which DIRECTION the person is going (not which arm is working)
        if shift_score < -self.threshold:
            # Hands are right of torso → person going DOWN-RIGHT
            return Phase.RIGHT
        elif shift_score > self.threshold:
            # Hands are left of torso → person going DOWN-LEFT
            return Phase.LEFT
        else:
            return Phase.CENTER
    
    def _get_torso_x(self, kp: PoseKeypoints) -> Optional[float]:
        """Get X coordinate of torso center (shoulders preferred, hips fallback)."""
        # Try shoulders first
        ls = kp.left_shoulder
        rs = kp.right_shoulder
        
        if (ls is not None and ls.confidence >= self.min_confidence and
            rs is not None and rs.confidence >= self.min_confidence):
            return (ls.x + rs.x) / 2.0
        
        # Fallback to hips
        lh = kp.left_hip
        rh = kp.right_hip
        
        if (lh is not None and lh.confidence >= self.min_confidence and
            rh is not None and rh.confidence >= self.min_confidence):
            return (lh.x + rh.x) / 2.0
        
        return None
    
    def _get_hands_midpoint_x(self, kp: PoseKeypoints) -> Optional[float]:
        """Get X coordinate of hands midpoint."""
        lw = kp.left_wrist
        rw = kp.right_wrist
        
        if (lw is not None and lw.confidence >= self.min_confidence and
            rw is not None and rw.confidence >= self.min_confidence):
            return (lw.x + rw.x) / 2.0
        
        return None
    
    def _get_shoulder_width(self, kp: PoseKeypoints) -> Optional[float]:
        """Get distance between shoulders (for normalization)."""
        ls = kp.left_shoulder
        rs = kp.right_shoulder
        
        if (ls is not None and ls.confidence >= self.min_confidence and
            rs is not None and rs.confidence >= self.min_confidence):
            return abs(ls.x - rs.x)
        
        return None
    
    @property
    def current_phase(self) -> Phase:
        """Get the current confirmed phase."""
        return self._current_phase
    
    def reset(self) -> None:
        """Reset the detector to initial state."""
        self._current_phase = Phase.CENTER
        self._candidate_phase = Phase.CENTER
        self._candidate_count = 0


class FormEvaluator:
    """
    Evaluates form quality for archer pushups.
    
    Good Form Criteria:
    - When in LEFT phase (going left): RIGHT arm should be straight (extended)
    - When in RIGHT phase (going right): LEFT arm should be straight (extended)
    - "Straight" means elbow angle ≥ threshold (default 150°)
    
    A perfectly straight arm = 180°
    A bent arm < 150° (adjust threshold as needed)
    
    Usage:
        evaluator = FormEvaluator(straight_threshold=160)
        feedback = evaluator.evaluate(phase, left_angle, right_angle)
    """
    
    def __init__(self, straight_threshold: float = 150.0):
        """
        Initialize the form evaluator.
        
        Args:
            straight_threshold: Minimum angle (degrees) to consider arm "straight".
                               Default 150° allows for natural bend during the exercise.
                               180° = perfectly straight
                               90° = right angle (very bent)
        """
        self.straight_threshold = straight_threshold
        
        # Track form quality over time
        self._good_form_frames: int = 0
        self._total_scored_frames: int = 0
    
    def evaluate(
        self, 
        phase: Phase, 
        left_angle: Optional[float], 
        right_angle: Optional[float]
    ) -> dict:
        """
        Evaluate form for the current frame.
        
        Args:
            phase: Current exercise phase
            left_angle: Left elbow angle in degrees (or None)
            right_angle: Right elbow angle in degrees (or None)
        
        Returns:
            Dictionary with:
            - is_good_form: bool - whether form is correct
            - feedback: str - human-readable feedback
            - target_arm: str - which arm should be straight ("left", "right", or None)
            - target_angle: float - the angle of the arm being evaluated
            - angle_deficit: float - how many degrees short of threshold (0 if good)
        """
        result = {
            "is_good_form": True,
            "feedback": "",
            "target_arm": None,
            "target_angle": None,
            "angle_deficit": 0.0,
        }
        
        # CENTER phase: no specific arm should be extended
        if phase == Phase.CENTER:
            result["feedback"] = "Transitioning..."
            return result
        
        # Determine which arm should be straight
        # LEFT phase = going down-left, left arm bends, RIGHT arm should be extended
        # RIGHT phase = going down-right, right arm bends, LEFT arm should be extended
        if phase == Phase.LEFT:
            result["target_arm"] = "right"
            target_angle = right_angle
        else:  # Phase.RIGHT
            result["target_arm"] = "left"
            target_angle = left_angle
        
        result["target_angle"] = target_angle
        
        # Check if we can evaluate (need the angle)
        if target_angle is None:
            result["feedback"] = f"Can't see {result['target_arm']} arm"
            result["is_good_form"] = False
            return result
        
        # Evaluate straightness
        self._total_scored_frames += 1
        
        if target_angle >= self.straight_threshold:
            # Good form! Arm is straight enough
            result["is_good_form"] = True
            result["feedback"] = "Good form! 💪"
            result["angle_deficit"] = 0.0
            self._good_form_frames += 1
        else:
            # Arm is too bent
            result["is_good_form"] = False
            deficit = self.straight_threshold - target_angle
            result["angle_deficit"] = deficit
            result["feedback"] = f"Extend {result['target_arm']} arm more! ({target_angle:.0f}° < {self.straight_threshold:.0f}°)"
        
        return result
    
    @property
    def form_score(self) -> float:
        """
        Get overall form score as percentage (0-100).
        
        Returns:
            Percentage of frames with good form, or 0 if no frames scored.
        """
        if self._total_scored_frames == 0:
            return 0.0
        return (self._good_form_frames / self._total_scored_frames) * 100
    
    def reset(self) -> None:
        """Reset form tracking."""
        self._good_form_frames = 0
        self._total_scored_frames = 0


class RepCounter:
    """
    Counts repetitions based on phase transitions.
    
    A FULL repetition = going to one side, then the other, then BACK:
    - LEFT → RIGHT → LEFT = 1 rep (counted when returning to LEFT)
    - RIGHT → LEFT → RIGHT = 1 rep (counted when returning to RIGHT)
    
    The rep is counted when you RETURN to your starting side.
    
    CENTER phases are ignored (they're just transitions).
    
    Usage:
        counter = RepCounter()
        for frame in video:
            phase = phase_detector.update(keypoints)
            rep_count = counter.update(phase)
            print(f"Reps: {rep_count}")
    """
    
    def __init__(self):
        """Initialize the rep counter."""
        self._rep_count: int = 0
        self._starting_side: Optional[Phase] = None  # The side where the rep started
        self._visited_other_side: bool = False       # Have we gone to the opposite side?
    
    def update(self, phase: Phase) -> int:
        """
        Update the rep counter with the current phase.
        
        Args:
            phase: Current exercise phase (LEFT, RIGHT, or CENTER)
            
        Returns:
            Current rep count
        
        Logic:
        - Track the "starting side" of each rep
        - Track if we've visited the "other side"
        - Count a rep when we RETURN to the starting side after visiting the other
        
        Example sequence:
            CENTER → LEFT → CENTER → RIGHT → CENTER → LEFT
                     ↑ start=LEFT      ↑ visited_other   ↑ returned to LEFT = 1 rep!
        """
        # Ignore CENTER phases - they're transitions
        if phase == Phase.CENTER:
            return self._rep_count
        
        # First non-CENTER phase: this is our starting side
        if self._starting_side is None:
            self._starting_side = phase
            self._visited_other_side = False
            return self._rep_count
        
        # Check if we're on the OTHER side from where we started
        if phase != self._starting_side:
            self._visited_other_side = True
            return self._rep_count
        
        # We're back on the STARTING side
        # If we visited the other side, that's a complete rep!
        if self._visited_other_side:
            self._rep_count += 1
            # Reset for next rep (starting side stays the same)
            self._visited_other_side = False
        
        return self._rep_count
    
    @property
    def count(self) -> int:
        """Get the current rep count."""
        return self._rep_count
    
    def reset(self) -> None:
        """Reset the counter to zero."""
        self._rep_count = 0
        self._starting_side = None
        self._visited_other_side = False
