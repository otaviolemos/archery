"""
Overlay Drawing Module.

This module handles all visual rendering using OpenCV (cv2):
- Arm wireframes (shoulder → elbow → wrist)
- Joint circles at keypoints
- Elbow angle text
- Phase label display

Color Scheme:
- Highlighted arm (the one that should be straight): GREEN
- Non-highlighted arm: YELLOW  
- Low confidence arm: GRAY
- Text: WHITE with BLACK outline for readability

OpenCV Drawing Basics:
---------------------
- Colors are BGR (Blue, Green, Red), not RGB!
- cv2.line(image, pt1, pt2, color, thickness)
- cv2.circle(image, center, radius, color, thickness)
- cv2.putText(image, text, origin, font, scale, color, thickness)
- All drawing modifies the image in-place
"""

from typing import Optional, Tuple

import cv2
import numpy as np

from .geometry import Point
from .phase import Phase
from .pose import PoseKeypoints


# Colors in BGR format (OpenCV uses BGR, not RGB!)
class Colors:
    """Color constants for overlay drawing (BGR format)."""
    GREEN = (0, 255, 0)       # Highlighted/active arm
    YELLOW = (0, 255, 255)    # Non-highlighted arm
    GRAY = (128, 128, 128)    # Low confidence
    WHITE = (255, 255, 255)   # Text foreground
    BLACK = (0, 0, 0)         # Text outline
    RED = (0, 0, 255)         # Error/warning


# Line/circle sizes
class Sizes:
    """Size constants for drawing."""
    LINE_THICK = 4      # Highlighted arm line thickness
    LINE_THIN = 2       # Normal arm line thickness
    JOINT_RADIUS = 6    # Circle radius at joints
    FONT_SCALE = 0.7    # Text size multiplier
    FONT_THICKNESS = 2  # Text stroke thickness


def draw_arm_wireframe(
    frame: np.ndarray,
    shoulder: Point,
    elbow: Point,
    wrist: Point,
    color: Tuple[int, int, int],
    thickness: int
) -> None:
    """
    Draw an arm wireframe: shoulder → elbow → wrist.
    
    This draws:
    1. Line from shoulder to elbow
    2. Line from elbow to wrist
    3. Circles at each joint
    
    Args:
        frame: Image to draw on (modified in-place)
        shoulder: Shoulder keypoint
        elbow: Elbow keypoint
        wrist: Wrist keypoint
        color: BGR color tuple
        thickness: Line thickness in pixels
    """
    # Convert Points to integer tuples for OpenCV
    pt_shoulder = (int(shoulder.x), int(shoulder.y))
    pt_elbow = (int(elbow.x), int(elbow.y))
    pt_wrist = (int(wrist.x), int(wrist.y))
    
    # Draw arm segments
    # shoulder → elbow
    cv2.line(frame, pt_shoulder, pt_elbow, color, thickness, cv2.LINE_AA)
    # elbow → wrist  
    cv2.line(frame, pt_elbow, pt_wrist, color, thickness, cv2.LINE_AA)
    
    # Draw joint circles
    # LINE_AA = antialiased (smoother edges)
    # -1 thickness = filled circle
    cv2.circle(frame, pt_shoulder, Sizes.JOINT_RADIUS, color, -1, cv2.LINE_AA)
    cv2.circle(frame, pt_elbow, Sizes.JOINT_RADIUS, color, -1, cv2.LINE_AA)
    cv2.circle(frame, pt_wrist, Sizes.JOINT_RADIUS, color, -1, cv2.LINE_AA)


def draw_text_with_outline(
    frame: np.ndarray,
    text: str,
    position: Tuple[int, int],
    font_scale: float = Sizes.FONT_SCALE,
    color: Tuple[int, int, int] = Colors.WHITE,
    outline_color: Tuple[int, int, int] = Colors.BLACK
) -> None:
    """
    Draw text with a black outline for readability.
    
    The outline is drawn by rendering the text multiple times:
    first in black (offset in 4 directions), then in the foreground color.
    
    Args:
        frame: Image to draw on
        text: Text string to display
        position: (x, y) position of text baseline
        font_scale: Font size multiplier
        color: Foreground color (BGR)
        outline_color: Outline color (BGR)
    """
    font = cv2.FONT_HERSHEY_SIMPLEX
    thickness = Sizes.FONT_THICKNESS
    
    # Draw outline (text shifted in 4 directions)
    for dx, dy in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
        pos = (position[0] + dx, position[1] + dy)
        cv2.putText(frame, text, pos, font, font_scale, outline_color, thickness + 1, cv2.LINE_AA)
    
    # Draw foreground text
    cv2.putText(frame, text, position, font, font_scale, color, thickness, cv2.LINE_AA)


def draw_angle_label(
    frame: np.ndarray,
    elbow: Point,
    angle: Optional[float],
    is_low_conf: bool,
    side: str  # "L" or "R"
) -> None:
    """
    Draw the elbow angle label near the elbow joint.
    
    Args:
        frame: Image to draw on
        elbow: Elbow keypoint (for positioning)
        angle: Angle in degrees, or None if not computed
        is_low_conf: If True, show "low conf" instead of angle
        side: "L" for left arm, "R" for right arm
    """
    # Position text slightly offset from elbow
    # Left arm: text to the left, Right arm: text to the right
    offset_x = -80 if side == "L" else 20
    offset_y = -20
    
    pos = (int(elbow.x) + offset_x, int(elbow.y) + offset_y)
    
    if is_low_conf:
        text = f"{side}: low conf"
        color = Colors.GRAY
    elif angle is not None:
        text = f"{side}: {angle:.0f}°"
        color = Colors.WHITE
    else:
        text = f"{side}: --"
        color = Colors.GRAY
    
    draw_text_with_outline(frame, text, pos, color=color)


def draw_phase_label(
    frame: np.ndarray,
    phase: Phase,
    frame_width: int
) -> None:
    """
    Draw the current phase label at the top of the frame.
    
    Args:
        frame: Image to draw on
        phase: Current exercise phase
        frame_width: Width of the frame (for centering)
    """
    text = f"Phase: {phase.value}"
    
    # Get text size for centering
    font = cv2.FONT_HERSHEY_SIMPLEX
    (text_width, text_height), _ = cv2.getTextSize(
        text, font, Sizes.FONT_SCALE * 1.2, Sizes.FONT_THICKNESS
    )
    
    # Center horizontally, place near top
    x = (frame_width - text_width) // 2
    y = 40
    
    # Color based on phase
    if phase == Phase.LEFT:
        color = Colors.GREEN
    elif phase == Phase.RIGHT:
        color = Colors.GREEN
    else:
        color = Colors.YELLOW
    
    draw_text_with_outline(frame, text, (x, y), font_scale=Sizes.FONT_SCALE * 1.2, color=color)


def draw_rep_count(
    frame: np.ndarray,
    rep_count: int,
    frame_width: int
) -> None:
    """
    Draw the rep count in the top-right corner of the frame.
    
    Args:
        frame: Image to draw on
        rep_count: Current number of completed reps
        frame_width: Width of the frame (for positioning)
    """
    text = f"Reps: {rep_count}"
    
    # Position in top-right corner
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = Sizes.FONT_SCALE * 1.5  # Larger for visibility
    (text_width, _), _ = cv2.getTextSize(text, font, font_scale, Sizes.FONT_THICKNESS)
    
    x = frame_width - text_width - 20  # 20px padding from right edge
    y = 50
    
    # Use cyan color for rep count to stand out
    color = (255, 255, 0)  # Cyan in BGR
    
    draw_text_with_outline(frame, text, (x, y), font_scale=font_scale, color=color)


def draw_form_feedback(
    frame: np.ndarray,
    feedback: str,
    is_good_form: bool,
    frame_width: int,
    frame_height: int
) -> None:
    """
    Draw form feedback at the bottom of the frame.
    
    Args:
        frame: Image to draw on
        feedback: Feedback text (e.g., "Good form!" or "Extend right arm more!")
        is_good_form: Whether form is currently good (affects color)
        frame_width: Width of the frame (for centering)
        frame_height: Height of the frame (for positioning)
    """
    if not feedback:
        return
    
    # Get text size for centering
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = Sizes.FONT_SCALE * 1.0
    (text_width, text_height), _ = cv2.getTextSize(
        feedback, font, font_scale, Sizes.FONT_THICKNESS
    )
    
    # Center horizontally, place near bottom
    x = (frame_width - text_width) // 2
    y = frame_height - 30
    
    # Color based on form quality
    if is_good_form:
        color = Colors.GREEN
    else:
        color = (0, 165, 255)  # Orange in BGR - warning color
    
    draw_text_with_outline(frame, feedback, (x, y), font_scale=font_scale, color=color)


def draw_overlay(
    frame: np.ndarray,
    keypoints: Optional[PoseKeypoints],
    phase: Phase,
    left_angle: Optional[float],
    right_angle: Optional[float],
    left_conf_ok: bool,
    right_conf_ok: bool,
    min_confidence: float = 0.30,
    rep_count: int = 0,
    form_feedback: str = "",
    is_good_form: bool = True
) -> np.ndarray:
    """
    Draw the complete overlay on a frame.
    
    This is the main entry point that combines all drawing operations.
    
    Args:
        frame: Input frame (will be copied, not modified)
        keypoints: Detected pose keypoints (or None)
        phase: Current exercise phase
        left_angle: Smoothed left elbow angle (degrees)
        right_angle: Smoothed right elbow angle (degrees)
        left_conf_ok: Whether left arm keypoints meet confidence threshold
        right_conf_ok: Whether right arm keypoints meet confidence threshold
        min_confidence: Confidence threshold (for determining what to draw)
        rep_count: Current number of completed reps
        form_feedback: Form evaluation feedback text
        is_good_form: Whether current form is good (affects feedback color)
    
    Returns:
        Annotated frame (copy of input with overlays)
    
    Arm Highlighting Logic:
    - Phase LEFT (going left): highlight RIGHT arm (it should be straight)
    - Phase RIGHT (going right): highlight LEFT arm (it should be straight)
    - Phase CENTER: both neutral (yellow)
    """
    # Work on a copy to avoid modifying the original
    annotated = frame.copy()
    frame_height, frame_width = annotated.shape[:2]
    
    # Draw phase label at top
    draw_phase_label(annotated, phase, frame_width)
    
    # Draw rep count in top-right corner
    draw_rep_count(annotated, rep_count, frame_width)
    
    # Draw form feedback at bottom
    draw_form_feedback(annotated, form_feedback, is_good_form, frame_width, frame_height)
    
    # If no keypoints detected, just return with phase label
    if keypoints is None:
        draw_text_with_outline(
            annotated, 
            "No person detected", 
            (frame_width // 2 - 100, frame_height // 2),
            color=Colors.GRAY
        )
        return annotated
    
    # Determine which arm is highlighted based on phase
    # When phase is LEFT, the RIGHT arm should be extended (highlighted)
    # When phase is RIGHT, the LEFT arm should be extended (highlighted)
    left_highlighted = (phase == Phase.RIGHT)
    right_highlighted = (phase == Phase.LEFT)
    
    # Draw LEFT arm
    if keypoints.left_shoulder and keypoints.left_elbow and keypoints.left_wrist:
        if left_conf_ok:
            # Good confidence: draw in color
            color = Colors.GREEN if left_highlighted else Colors.YELLOW
            thickness = Sizes.LINE_THICK if left_highlighted else Sizes.LINE_THIN
        else:
            # Low confidence: gray
            color = Colors.GRAY
            thickness = Sizes.LINE_THIN
        
        draw_arm_wireframe(
            annotated,
            keypoints.left_shoulder,
            keypoints.left_elbow,
            keypoints.left_wrist,
            color,
            thickness
        )
        
        # Draw angle label
        draw_angle_label(
            annotated,
            keypoints.left_elbow,
            left_angle,
            is_low_conf=not left_conf_ok,
            side="L"
        )
    
    # Draw RIGHT arm
    if keypoints.right_shoulder and keypoints.right_elbow and keypoints.right_wrist:
        if right_conf_ok:
            # Good confidence: draw in color
            color = Colors.GREEN if right_highlighted else Colors.YELLOW
            thickness = Sizes.LINE_THICK if right_highlighted else Sizes.LINE_THIN
        else:
            # Low confidence: gray
            color = Colors.GRAY
            thickness = Sizes.LINE_THIN
        
        draw_arm_wireframe(
            annotated,
            keypoints.right_shoulder,
            keypoints.right_elbow,
            keypoints.right_wrist,
            color,
            thickness
        )
        
        # Draw angle label
        draw_angle_label(
            annotated,
            keypoints.right_elbow,
            right_angle,
            is_low_conf=not right_conf_ok,
            side="R"
        )
    
    return annotated
