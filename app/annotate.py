"""
Main CLI Entry Point for Archer Pushup Annotation Pipeline.

This module:
1. Provides the command-line interface
2. Orchestrates the video processing pipeline
3. Handles video I/O with OpenCV
4. Produces both annotated video and JSON sidecar

Pipeline Flow:
--------------
1. Open input video with cv2.VideoCapture
2. Create output video writer with cv2.VideoWriter
3. For each frame:
   a. Run pose estimation (Roboflow)
   b. Calculate elbow angles (geometry)
   c. Smooth angles with EMA
   d. Detect phase with debounce
   e. Draw overlay
   f. Write annotated frame
   g. Record metrics for JSON
4. Save JSON sidecar file

Usage:
------
    python -m app.annotate --input ./inputs/video.mp4 --output ./output/annotated.mp4

    Optional flags:
    --required-conf     Keypoint confidence threshold (default: 0.30)
    --phase-threshold   Phase detection threshold (default: 0.10)
    --debounce-frames   Frames to debounce phase (default: 6)
    --ema-alpha         EMA smoothing factor (default: 0.8)
    --model-id          Roboflow model ID (default: yolov8n-pose-640)
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Optional

import cv2
import numpy as np
from dotenv import load_dotenv

from .geometry import AngleSmoother, Point, calculate_angle
from .overlay import draw_overlay
from .phase import Phase, PhaseDetector, RepCounter, FormEvaluator
from .pose import PoseEstimator, PoseKeypoints


# Load environment variables from .env file (if present)
load_dotenv()


class KeypointSmoother:
    """
    Smooths keypoint positions over time using EMA + outlier rejection.
    
    This helps stabilize jittery keypoint detections, especially when
    the body is in unusual positions (like close to the ground).
    
    Features:
    - EMA smoothing of x,y positions
    - Outlier rejection: ignores keypoints that jump too far between frames
    - Temporal persistence: uses previous frame when detection fails
    """
    
    def __init__(self, alpha: float = 0.7, max_jump_pixels: float = 100.0):
        """
        Args:
            alpha: Smoothing factor. Higher = more responsive, lower = smoother.
            max_jump_pixels: Maximum allowed movement between frames.
                            Keypoints that jump more than this are considered outliers.
                            Typical value: 50-150 pixels depending on video resolution.
        """
        self.alpha = alpha
        self.max_jump_pixels = max_jump_pixels
        self._prev_keypoints: Optional[PoseKeypoints] = None
        self._frames_since_valid: int = 0  # Track how long we've been using fallbacks
    
    def _distance(self, p1: Point, p2: Point) -> float:
        """Calculate Euclidean distance between two points."""
        import math
        return math.sqrt((p1.x - p2.x)**2 + (p1.y - p2.y)**2)
    
    def _is_outlier(self, curr_pt: Point, prev_pt: Point) -> bool:
        """
        Check if current keypoint is an outlier (jumped too far).
        
        This catches momentary detection errors where a keypoint
        suddenly appears in the wrong location.
        """
        distance = self._distance(curr_pt, prev_pt)
        return distance > self.max_jump_pixels
    
    def smooth(self, keypoints: Optional[PoseKeypoints]) -> Optional[PoseKeypoints]:
        """
        Apply EMA smoothing + outlier rejection to keypoint positions.
        
        Args:
            keypoints: Current frame's keypoints (or None if not detected)
            
        Returns:
            Smoothed keypoints, or previous frame's keypoints as fallback
        """
        if keypoints is None:
            # No detection: return previous keypoints (temporal persistence)
            self._frames_since_valid += 1
            
            # After too many frames without valid detection, give up on previous
            if self._frames_since_valid > 10:
                return None
            
            return self._prev_keypoints
        
        if self._prev_keypoints is None:
            # First frame: just use current
            self._prev_keypoints = keypoints
            self._frames_since_valid = 0
            return keypoints
        
        # Reset the counter since we got a detection
        self._frames_since_valid = 0
        
        # Smooth each keypoint's position
        smoothed = PoseKeypoints()
        
        for attr in ['left_shoulder', 'right_shoulder', 'left_elbow', 'right_elbow',
                     'left_wrist', 'right_wrist', 'left_hip', 'right_hip']:
            curr_pt = getattr(keypoints, attr)
            prev_pt = getattr(self._prev_keypoints, attr)
            
            if curr_pt is not None and prev_pt is not None:
                # Check for outlier (keypoint jumped too far)
                if self._is_outlier(curr_pt, prev_pt):
                    # Outlier detected: use previous position with decayed confidence
                    smoothed_pt = Point(
                        x=prev_pt.x,
                        y=prev_pt.y,
                        confidence=prev_pt.confidence * 0.9  # Slight decay
                    )
                else:
                    # Normal case: EMA smooth the position
                    smoothed_pt = Point(
                        x=self.alpha * curr_pt.x + (1 - self.alpha) * prev_pt.x,
                        y=self.alpha * curr_pt.y + (1 - self.alpha) * prev_pt.y,
                        confidence=curr_pt.confidence
                    )
                setattr(smoothed, attr, smoothed_pt)
            elif curr_pt is not None:
                # No previous: use current
                setattr(smoothed, attr, curr_pt)
            elif prev_pt is not None:
                # No current: use previous with reduced confidence
                fallback_pt = Point(
                    x=prev_pt.x,
                    y=prev_pt.y,
                    confidence=prev_pt.confidence * 0.8  # Decay confidence
                )
                setattr(smoothed, attr, fallback_pt)
        
        self._prev_keypoints = smoothed
        return smoothed


def parse_args() -> argparse.Namespace:
    """
    Parse command-line arguments.
    
    Returns:
        Namespace with all argument values
    """
    parser = argparse.ArgumentParser(
        description="Annotate archer pushup videos with pose wireframes and elbow angles",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="Path to input video file (e.g., ./inputs/video.mp4)"
    )
    
    parser.add_argument(
        "--output", "-o",
        required=True,
        help="Path to output annotated video (e.g., ./output/annotated.mp4)"
    )
    
    parser.add_argument(
        "--required-conf",
        type=float,
        default=0.30,
        help="Minimum keypoint confidence threshold (0.0-1.0)"
    )
    
    parser.add_argument(
        "--phase-threshold",
        type=float,
        default=0.10,
        help="Phase detection threshold (normalized shift score)"
    )
    
    parser.add_argument(
        "--debounce-frames",
        type=int,
        default=6,
        help="Number of consecutive frames to debounce phase changes"
    )
    
    parser.add_argument(
        "--ema-alpha",
        type=float,
        default=0.8,
        help="EMA smoothing factor (0.0-1.0, higher = less smoothing)"
    )
    
    parser.add_argument(
        "--model-id",
        type=str,
        default=None,
        help="Roboflow model ID (default: yolov8n-pose-640 or ROBOFLOW_MODEL_ID env var)"
    )
    
    parser.add_argument(
        "--max-jump",
        type=float,
        default=80.0,
        help="Max keypoint jump in pixels before considered outlier (default: 80)"
    )
    
    parser.add_argument(
        "--straight-threshold",
        type=float,
        default=160.0,
        help="Minimum elbow angle (degrees) to consider arm 'straight' for form eval (default: 160)"
    )
    
    return parser.parse_args()


def validate_inputs(args: argparse.Namespace) -> None:
    """
    Validate command-line arguments and file paths.
    
    Raises:
        SystemExit: If validation fails
    """
    # Check input file exists
    if not os.path.isfile(args.input):
        print(f"Error: Input file not found: {args.input}")
        sys.exit(1)
    
    # Check output directory exists (create if needed)
    output_dir = os.path.dirname(args.output)
    if output_dir and not os.path.exists(output_dir):
        print(f"Creating output directory: {output_dir}")
        os.makedirs(output_dir, exist_ok=True)
    
    # Validate numeric parameters
    if not 0.0 <= args.required_conf <= 1.0:
        print(f"Error: --required-conf must be between 0.0 and 1.0")
        sys.exit(1)
    
    if not 0.0 <= args.ema_alpha <= 1.0:
        print(f"Error: --ema-alpha must be between 0.0 and 1.0")
        sys.exit(1)
    
    if args.debounce_frames < 1:
        print(f"Error: --debounce-frames must be at least 1")
        sys.exit(1)


def get_video_writer(
    output_path: str,
    fps: float,
    width: int,
    height: int
) -> cv2.VideoWriter:
    """
    Create a video writer for the output file.
    
    OpenCV Video Writing:
    - VideoWriter needs a fourcc codec code
    - 'mp4v' is widely compatible for .mp4 files
    - 'avc1' (H.264) is better quality but may not be available
    
    Args:
        output_path: Path to output file
        fps: Frames per second
        width: Frame width in pixels
        height: Frame height in pixels
    
    Returns:
        Configured VideoWriter object
    """
    # Try codecs in order of preference
    codecs = [
        ('avc1', 'H.264'),  # Best quality, may not be available
        ('mp4v', 'MPEG-4'),  # Widely compatible
        ('XVID', 'XVID'),   # Fallback
    ]
    
    for codec, name in codecs:
        fourcc = cv2.VideoWriter_fourcc(*codec)
        writer = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        
        if writer.isOpened():
            print(f"Using codec: {name} ({codec})")
            return writer
        
        writer.release()
    
    # Last resort: let OpenCV choose
    print("Warning: Using default codec")
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    return cv2.VideoWriter(output_path, fourcc, fps, (width, height))


def compute_arm_angle(
    kp: PoseKeypoints,
    side: str,
    min_conf: float
) -> tuple[float | None, bool]:
    """
    Compute the elbow angle for one arm.
    
    Args:
        kp: Pose keypoints
        side: "left" or "right"
        min_conf: Minimum confidence threshold
    
    Returns:
        Tuple of (angle in degrees or None, confidence_ok flag)
    """
    if side == "left":
        shoulder = kp.left_shoulder
        elbow = kp.left_elbow
        wrist = kp.left_wrist
    else:
        shoulder = kp.right_shoulder
        elbow = kp.right_elbow
        wrist = kp.right_wrist
    
    # Check all points exist and meet confidence
    if shoulder is None or elbow is None or wrist is None:
        return None, False
    
    points = [shoulder, elbow, wrist]
    conf_ok = all(p.confidence >= min_conf for p in points)
    
    if not conf_ok:
        return None, False
    
    # Calculate angle at elbow
    angle = calculate_angle(shoulder, elbow, wrist)
    return angle, True


def process_video(args: argparse.Namespace) -> None:
    """
    Main video processing pipeline.
    
    This function:
    1. Opens the input video
    2. Initializes all processing components
    3. Processes each frame through the pipeline
    4. Writes the annotated output
    5. Saves the JSON sidecar
    """
    print(f"Processing: {args.input}")
    print(f"Output: {args.output}")
    print(f"Settings: conf={args.required_conf}, phase_t={args.phase_threshold}, "
          f"debounce={args.debounce_frames}, ema_alpha={args.ema_alpha}, max_jump={args.max_jump}")
    
    # Open input video
    cap = cv2.VideoCapture(args.input)
    
    if not cap.isOpened():
        print(f"Error: Could not open video: {args.input}")
        sys.exit(1)
    
    # Get video properties
    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    print(f"Video: {width}x{height} @ {fps:.2f} fps, {total_frames} frames")
    
    # Initialize video writer
    writer = get_video_writer(args.output, fps, width, height)
    
    if not writer.isOpened():
        print(f"Error: Could not create output video writer")
        cap.release()
        sys.exit(1)
    
    # Initialize processing components
    pose_estimator = PoseEstimator(model_id=args.model_id)
    phase_detector = PhaseDetector(
        threshold=args.phase_threshold,
        debounce_frames=args.debounce_frames,
        min_confidence=args.required_conf
    )
    
    # Smoothers for each arm (angle smoothing)
    left_smoother = AngleSmoother(alpha=args.ema_alpha)
    right_smoother = AngleSmoother(alpha=args.ema_alpha)
    
    # Keypoint position smoother (reduces jitter when body is close to ground)
    # Also rejects outliers that jump more than max_jump pixels between frames
    keypoint_smoother = KeypointSmoother(alpha=args.ema_alpha, max_jump_pixels=args.max_jump)
    
    # Rep counter (counts LEFT↔RIGHT transitions)
    rep_counter = RepCounter()
    
    # Form evaluator (checks if extended arm is straight)
    form_evaluator = FormEvaluator(straight_threshold=args.straight_threshold)
    
    # Metrics storage for JSON sidecar
    frame_metrics: list[dict[str, Any]] = []
    
    # Process frames
    frame_idx = 0
    
    try:
        while True:
            # Read next frame
            ret, frame = cap.read()
            
            if not ret:
                # End of video or read error
                break
            
            # Calculate timestamp
            timestamp_sec = frame_idx / fps if fps > 0 else 0.0
            
            # --- POSE ESTIMATION ---
            # Run Roboflow inference to get keypoints
            raw_keypoints = pose_estimator.predict(frame)
            
            # --- KEYPOINT SMOOTHING ---
            # Apply temporal smoothing to reduce jitter (especially when close to ground)
            keypoints = keypoint_smoother.smooth(raw_keypoints)
            
            # --- ANGLE CALCULATION ---
            left_angle_raw: float | None = None
            right_angle_raw: float | None = None
            left_conf_ok = False
            right_conf_ok = False
            left_angle_smoothed: float | None = None
            right_angle_smoothed: float | None = None
            
            if keypoints is not None:
                # Validate arm geometry (reject anatomically impossible poses)
                left_geometry_ok = keypoints.validate_arm_geometry("left")
                right_geometry_ok = keypoints.validate_arm_geometry("right")
                
                # Compute raw angles (only if geometry is valid)
                if left_geometry_ok:
                    left_angle_raw, left_conf_ok = compute_arm_angle(
                        keypoints, "left", args.required_conf
                    )
                else:
                    left_conf_ok = False
                    
                if right_geometry_ok:
                    right_angle_raw, right_conf_ok = compute_arm_angle(
                        keypoints, "right", args.required_conf
                    )
                else:
                    right_conf_ok = False
                
                # Apply EMA smoothing to angles
                if left_angle_raw is not None:
                    left_angle_smoothed = left_smoother.update(left_angle_raw)
                
                if right_angle_raw is not None:
                    right_angle_smoothed = right_smoother.update(right_angle_raw)
            
            # --- PHASE DETECTION ---
            phase = phase_detector.update(keypoints)
            
            # --- REP COUNTING ---
            # Count reps based on phase transitions (LEFT↔RIGHT = 1 rep)
            rep_count = rep_counter.update(phase)
            
            # --- FORM EVALUATION ---
            # Check if the extended arm is straight enough
            form_result = form_evaluator.evaluate(phase, left_angle_smoothed, right_angle_smoothed)
            
            # --- OVERLAY ---
            annotated_frame = draw_overlay(
                frame=frame,
                keypoints=keypoints,
                phase=phase,
                left_angle=left_angle_smoothed,
                right_angle=right_angle_smoothed,
                left_conf_ok=left_conf_ok,
                right_conf_ok=right_conf_ok,
                min_confidence=args.required_conf,
                rep_count=rep_count,
                form_feedback=form_result["feedback"],
                is_good_form=form_result["is_good_form"]
            )
            
            # --- WRITE FRAME ---
            writer.write(annotated_frame)
            
            # --- RECORD METRICS ---
            frame_metrics.append({
                "frameIndex": frame_idx,
                "timestampSec": round(timestamp_sec, 4),
                "phase": phase.value,
                "repCount": rep_count,
                "leftElbowDeg": round(left_angle_smoothed, 1) if left_angle_smoothed else None,
                "rightElbowDeg": round(right_angle_smoothed, 1) if right_angle_smoothed else None,
                "leftConfOk": left_conf_ok,
                "rightConfOk": right_conf_ok,
                "isGoodForm": form_result["is_good_form"],
                "formFeedback": form_result["feedback"],
                "targetArm": form_result["target_arm"],
                "angleDeficit": round(form_result["angle_deficit"], 1),
            })
            
            # Progress update
            frame_idx += 1
            if frame_idx % 30 == 0 or frame_idx == total_frames:
                progress = (frame_idx / total_frames * 100) if total_frames > 0 else 0
                print(f"Progress: {frame_idx}/{total_frames} ({progress:.1f}%)")
    
    finally:
        # Clean up
        cap.release()
        writer.release()
    
    print(f"Processed {frame_idx} frames")
    print(f"Total reps counted: {rep_counter.count}")
    print(f"Form score: {form_evaluator.form_score:.1f}%")
    
    # --- SAVE JSON SIDECAR ---
    json_path = Path(args.output).with_suffix('.json')
    
    json_output = {
        "sourceVideo": args.input,
        "outputVideo": args.output,
        "settings": {
            "requiredConfidence": args.required_conf,
            "phaseThreshold": args.phase_threshold,
            "debounceFrames": args.debounce_frames,
            "emaAlpha": args.ema_alpha,
            "modelId": pose_estimator.model_id,
        },
        "videoProperties": {
            "fps": fps,
            "width": width,
            "height": height,
            "totalFrames": frame_idx,
            "durationSec": round(frame_idx / fps, 2) if fps > 0 else 0,
        },
        "summary": {
            "totalReps": rep_counter.count,
            "formScorePercent": round(form_evaluator.form_score, 1),
        },
        "frames": frame_metrics,
    }
    
    with open(json_path, 'w') as f:
        json.dump(json_output, f, indent=2)
    
    print(f"JSON metrics saved to: {json_path}")
    print("Done!")


def main() -> None:
    """Main entry point."""
    args = parse_args()
    validate_inputs(args)
    process_video(args)


if __name__ == "__main__":
    main()
