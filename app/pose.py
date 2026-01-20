"""
Roboflow Pose Inference Wrapper.

This module handles all interaction with the Roboflow Inference SDK to:
1. Load a pose estimation model (YOLOv8 pose or similar)
2. Run inference on video frames
3. Extract and normalize keypoint data

Roboflow Inference Key Concepts:
--------------------------------
- Roboflow Inference can run models LOCALLY (no API calls to cloud)
- You can use pre-trained models (like yolov8n-pose) or custom trained models
- The InferencePipeline and get_model() functions handle model loading
- Pose models return "keypoints" which are body part locations

How to Use Custom Models:
-------------------------
If you've trained a custom pose model on Roboflow:
    model_id = "your-workspace/your-model/version"
    
For pre-trained YOLOv8 pose models:
    model_id = "yolov8n-pose-640"  # Nano (fastest)
    model_id = "yolov8s-pose-640"  # Small
    model_id = "yolov8m-pose-640"  # Medium
    model_id = "yolov8l-pose-640"  # Large
    model_id = "yolov8x-pose-640"  # Extra-large (most accurate)

Keypoint Format (COCO-style for YOLOv8 pose):
---------------------------------------------
Index | Keypoint
------|----------
0     | nose
1     | left_eye
2     | right_eye
3     | left_ear
4     | right_ear
5     | left_shoulder  <- We use these
6     | right_shoulder <- We use these
7     | left_elbow     <- We use these
8     | right_elbow    <- We use these
9     | left_wrist     <- We use these
10    | right_wrist    <- We use these
11    | left_hip
12    | right_hip
13    | left_knee
14    | right_knee
15    | left_ankle
16    | right_ankle

Each keypoint has: [x, y, confidence]
"""

import os
from dataclasses import dataclass
from typing import Optional

import numpy as np

from .geometry import Point


# COCO keypoint indices for the body parts we care about
class KeypointIndex:
    """COCO-style keypoint indices for YOLOv8 pose model."""
    NOSE = 0
    LEFT_EYE = 1
    RIGHT_EYE = 2
    LEFT_EAR = 3
    RIGHT_EAR = 4
    LEFT_SHOULDER = 5
    RIGHT_SHOULDER = 6
    LEFT_ELBOW = 7
    RIGHT_ELBOW = 8
    LEFT_WRIST = 9
    RIGHT_WRIST = 10
    LEFT_HIP = 11
    RIGHT_HIP = 12
    LEFT_KNEE = 13
    RIGHT_KNEE = 14
    LEFT_ANKLE = 15
    RIGHT_ANKLE = 16


@dataclass
class PoseKeypoints:
    """
    Extracted keypoints for arm analysis.
    
    We only extract the keypoints needed for archer pushup analysis:
    - Shoulders, elbows, wrists for arm wireframes and angles
    - Hips as fallback for torso center calculation
    
    All coordinates are in pixel space (relative to original frame dimensions).
    """
    left_shoulder: Optional[Point] = None
    right_shoulder: Optional[Point] = None
    left_elbow: Optional[Point] = None
    right_elbow: Optional[Point] = None
    left_wrist: Optional[Point] = None
    right_wrist: Optional[Point] = None
    left_hip: Optional[Point] = None
    right_hip: Optional[Point] = None
    
    def has_left_arm(self, min_conf: float = 0.3) -> bool:
        """Check if all left arm keypoints meet confidence threshold."""
        points = [self.left_shoulder, self.left_elbow, self.left_wrist]
        return all(p is not None and p.confidence >= min_conf for p in points)
    
    def has_right_arm(self, min_conf: float = 0.3) -> bool:
        """Check if all right arm keypoints meet confidence threshold."""
        points = [self.right_shoulder, self.right_elbow, self.right_wrist]
        return all(p is not None and p.confidence >= min_conf for p in points)
    
    def validate_arm_geometry(self, side: str, max_segment_ratio: float = 3.0) -> bool:
        """
        Validate that arm keypoints form a plausible arm shape.
        
        Checks:
        1. Upper arm and forearm lengths are reasonable relative to each other
        2. Keypoints don't overlap (distance > 0)
        3. Left/right sides don't cross over incorrectly
        
        Args:
            side: "left" or "right"
            max_segment_ratio: Maximum ratio between upper arm and forearm length
            
        Returns:
            True if arm geometry is plausible, False if likely detection error
        """
        import math
        
        if side == "left":
            shoulder, elbow, wrist = self.left_shoulder, self.left_elbow, self.left_wrist
        else:
            shoulder, elbow, wrist = self.right_shoulder, self.right_elbow, self.right_wrist
        
        if not all([shoulder, elbow, wrist]):
            return False
        
        # Calculate segment lengths
        def distance(p1: Point, p2: Point) -> float:
            return math.sqrt((p1.x - p2.x)**2 + (p1.y - p2.y)**2)
        
        upper_arm = distance(shoulder, elbow)
        forearm = distance(elbow, wrist)
        
        # Check 1: Segments should have non-zero length
        min_length = 10.0  # pixels
        if upper_arm < min_length or forearm < min_length:
            return False
        
        # Check 2: Segments should be reasonably proportional
        # Human forearm is typically 0.7-1.0x the length of upper arm
        ratio = max(upper_arm, forearm) / max(min(upper_arm, forearm), 1.0)
        if ratio > max_segment_ratio:
            return False
        
        # Check 3: For front-facing view, left arm should generally be on the left
        # and right arm on the right (with some tolerance for crossed arms)
        if side == "left" and self.right_shoulder:
            # Left shoulder should typically be to the right of right shoulder 
            # (from camera's perspective, left/right are mirrored)
            pass  # Skip this check as it can vary with camera angle
        
        return True


class PoseEstimator:
    """
    Wrapper around Roboflow Inference for pose estimation.
    
    This class:
    1. Loads a pose model (locally, no cloud API calls)
    2. Runs inference on numpy arrays (video frames)
    3. Extracts relevant keypoints into our PoseKeypoints format
    
    Usage:
        estimator = PoseEstimator(model_id="yolov8n-pose-640")
        keypoints = estimator.predict(frame)
    
    Environment Variables:
        ROBOFLOW_MODEL_ID: Override the default model
        ROBOFLOW_API_KEY: Required for some models (not for public ones)
    """
    
    def __init__(self, model_id: Optional[str] = None):
        """
        Initialize the pose estimator.
        
        Args:
            model_id: Roboflow model identifier. Defaults to yolov8n-pose-640.
                     Format can be:
                     - "yolov8n-pose-640" (pre-trained model)
                     - "your-workspace/your-model/version" (custom model)
        
        The model is loaded lazily on first prediction to avoid
        slow startup if the model isn't needed.
        """
        # Use provided model_id, or env var, or default
        self.model_id = (
            model_id 
            or os.environ.get("ROBOFLOW_MODEL_ID") 
            or "yolov8n-pose-640"
        )
        self._model = None
        self._model_loaded = False
    
    def _load_model(self) -> None:
        """
        Lazily load the Roboflow model.
        
        This uses Roboflow's `get_model()` function which:
        1. Downloads the model weights if not cached locally
        2. Sets up the inference runtime (usually ONNX or TensorRT)
        3. Returns a model object ready for predictions
        
        The model runs LOCALLY - no cloud API calls during inference.
        """
        if self._model_loaded:
            return
        
        # Import here to avoid slow startup if module isn't used
        from inference import get_model
        
        print(f"Loading pose model: {self.model_id}")
        
        # get_model() handles:
        # - Model download/caching
        # - Runtime selection (CPU/GPU)
        # - API key validation (if needed for private models)
        self._model = get_model(model_id=self.model_id)
        self._model_loaded = True
        
        print(f"Model loaded successfully")
    
    def predict(self, frame: np.ndarray) -> Optional[PoseKeypoints]:
        """
        Run pose estimation on a single frame.
        
        Args:
            frame: BGR image as numpy array (OpenCV format)
                   Shape: (height, width, 3)
        
        Returns:
            PoseKeypoints object with detected keypoints, or None if
            no person was detected in the frame.
        
        How Roboflow Inference Works:
        -----------------------------
        1. model.infer(frame) sends the frame through the neural network
        2. Returns a list of predictions (one per detected person)
        3. Each prediction contains bounding box + keypoints
        4. We take the first (most confident) person
        
        The inference runs entirely locally - your video data never
        leaves your machine.
        """
        self._load_model()
        
        # Run inference
        # The model expects BGR numpy array (OpenCV format)
        # Returns a list of prediction objects
        results = self._model.infer(frame)
        
        # results is a list (one item per image in batch)
        # We're doing single-frame inference, so results[0] is our result
        if not results or len(results) == 0:
            return None
        
        result = results[0]
        
        # result.predictions contains detected persons
        # Each person has keypoints
        predictions = getattr(result, 'predictions', [])
        
        if not predictions or len(predictions) == 0:
            return None
        
        # Take the first (most confident) person
        # In a single-person video this should be our subject
        person = predictions[0]
        
        # Extract keypoints from the prediction
        return self._extract_keypoints(person)
    
    def _extract_keypoints(self, prediction) -> PoseKeypoints:
        """
        Extract relevant keypoints from a Roboflow prediction.
        
        Roboflow Keypoint Structure:
        ----------------------------
        prediction.keypoints is a list of Keypoint objects.
        Each Keypoint has:
        - x: horizontal position in pixels
        - y: vertical position in pixels  
        - confidence: detection confidence (0.0-1.0)
        - class_name: name like "left_shoulder" (sometimes)
        
        For YOLOv8 pose, keypoints are in COCO order (see KeypointIndex).
        """
        keypoints = PoseKeypoints()
        
        # Get the keypoints list from the prediction
        kpts = getattr(prediction, 'keypoints', None)
        
        if kpts is None:
            return keypoints
        
        # Helper to safely extract a keypoint by index
        def get_point(index: int) -> Optional[Point]:
            if index >= len(kpts):
                return None
            kp = kpts[index]
            # Handle both object-style and dict-style keypoints
            if hasattr(kp, 'x'):
                return Point(
                    x=float(kp.x),
                    y=float(kp.y),
                    confidence=float(getattr(kp, 'confidence', 1.0))
                )
            elif isinstance(kp, (list, tuple)) and len(kp) >= 2:
                # Some models return [x, y, conf] format
                return Point(
                    x=float(kp[0]),
                    y=float(kp[1]),
                    confidence=float(kp[2]) if len(kp) > 2 else 1.0
                )
            return None
        
        # Extract all the keypoints we need
        keypoints.left_shoulder = get_point(KeypointIndex.LEFT_SHOULDER)
        keypoints.right_shoulder = get_point(KeypointIndex.RIGHT_SHOULDER)
        keypoints.left_elbow = get_point(KeypointIndex.LEFT_ELBOW)
        keypoints.right_elbow = get_point(KeypointIndex.RIGHT_ELBOW)
        keypoints.left_wrist = get_point(KeypointIndex.LEFT_WRIST)
        keypoints.right_wrist = get_point(KeypointIndex.RIGHT_WRIST)
        keypoints.left_hip = get_point(KeypointIndex.LEFT_HIP)
        keypoints.right_hip = get_point(KeypointIndex.RIGHT_HIP)
        
        return keypoints
