# Archer Pushup Pose Analyzer

An end-to-end prototype that annotates front-facing archer pushup videos with arm wireframes, elbow angles, and exercise phase detection using **Roboflow pose estimation**.

## Why This Project

This project was built to explore the full path from **Roboflow pose models to a user-facing product feature**.

Rather than focusing on model training, the goal was to understand:
- how pose estimation behaves in real video inputs,
- how noisy predictions affect UX,
- and how to design a simple, debounced, explainable system that could plausibly ship as part of a real application.

The focus was intentionally on **system design, data flow, and user feedback**, not model architecture.


## Features

- **Arm Wireframes**: Draws shoulder → elbow → wrist connections for both arms
- **Elbow Angles**: Displays the angle at each elbow joint (smoothed with EMA)
- **Phase Detection**: Identifies LEFT / RIGHT / CENTER phases with debounce
- **Smart Highlighting**: Highlights the arm that should be extended based on phase
- **Low Confidence Handling**: Grays out arms when keypoint confidence is below threshold
- **JSON Metrics**: Outputs per-frame data for debugging and future analysis

## Design Tradeoffs & Limitations

This is intentionally a simple prototype, with several known limitations:

- **Single-person assumption**: The pipeline assumes one visible subject; a production system would need identity tracking.
- **Heuristic phase detection**: Phase logic is rule-based for transparency; a learned approach could be explored later.
- **Offline processing**: This runs on recorded video; a real-time version would require different latency and buffering strategies.
- **Minimal testing**: Core geometry and phase logic are deterministic and testable, but tests were omitted to keep the MVP small.

These constraints were chosen to prioritize clarity and iteration speed over completeness.


## Installation

### Prerequisites

**Python 3.12 or lower is required** (Roboflow Inference SDK doesn't support Python 3.13 yet).

```bash
# Check your Python version
python3 --version

# If you have Python 3.13, install Python 3.12 via Homebrew (macOS):
brew install python@3.12
```

### 1. Create a virtual environment with Python 3.12

```bash
# macOS with Homebrew Python 3.12:
/opt/homebrew/bin/python3.12 -m venv venv
source venv/bin/activate

# Or if python3.12 is in your PATH:
python3.12 -m venv venv
source venv/bin/activate

# Windows:
py -3.12 -m venv venv
venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Set up Roboflow API Key (if needed)

For public pre-trained models like `yolov8n-pose-640`, no API key is required.

For custom or private models, set your API key:

```bash
export ROBOFLOW_API_KEY="your_api_key_here"
```

Or create a `.env` file:

```env
ROBOFLOW_API_KEY=your_api_key_here
ROBOFLOW_MODEL_ID=yolov8n-pose-640
```

## Usage

### Basic Usage

```bash
python -m app.annotate --input ./inputs/archer-1.mp4 --output ./output/annotated.mp4
```

### With Custom Parameters

```bash
python -m app.annotate \
    --input ./inputs/archer-1.mp4 \
    --output ./output/annotated.mp4 \
    --required-conf 0.30 \
    --phase-threshold 0.10 \
    --debounce-frames 6 \
    --ema-alpha 0.8
```

### CLI Arguments

| Argument | Default | Description |
|----------|---------|-------------|
| `--input`, `-i` | (required) | Path to input video file |
| `--output`, `-o` | (required) | Path to output annotated video |
| `--required-conf` | 0.30 | Minimum keypoint confidence threshold (0.0-1.0) |
| `--phase-threshold` | 0.10 | Normalized threshold for phase detection |
| `--debounce-frames` | 6 | Consecutive frames required to change phase |
| `--ema-alpha` | 0.8 | EMA smoothing factor (higher = less smoothing) |
| `--model-id` | yolov8n-pose-640 | Roboflow model identifier |

## Output

### Annotated Video (`output/annotated.mp4`)

- Green wireframe: Highlighted arm (should be extended)
- Yellow wireframe: Non-highlighted arm
- Gray wireframe: Low confidence detection
- Phase label at top: LEFT / RIGHT / CENTER
- Angle labels near each elbow: "L: 145°", "R: 92°"

### JSON Sidecar (`output/annotated.json`)

```json
{
  "sourceVideo": "./inputs/archer-1.mp4",
  "outputVideo": "./output/annotated.mp4",
  "settings": {
    "requiredConfidence": 0.30,
    "phaseThreshold": 0.10,
    "debounceFrames": 6,
    "emaAlpha": 0.8,
    "modelId": "yolov8n-pose-640"
  },
  "videoProperties": {
    "fps": 30.0,
    "width": 1920,
    "height": 1080,
    "totalFrames": 450,
    "durationSec": 15.0
  },
  "frames": [
    {
      "frameIndex": 0,
      "timestampSec": 0.0,
      "phase": "CENTER",
      "leftElbowDeg": 145.3,
      "rightElbowDeg": 142.8,
      "leftConfOk": true,
      "rightConfOk": true
    }
  ]
}
```

## Project Structure

```
archery/
├── app/
│   ├── __init__.py      # Package init
│   ├── annotate.py      # CLI entry point & main pipeline
│   ├── pose.py          # Roboflow inference wrapper
│   ├── geometry.py      # Angle calculation & EMA smoothing
│   ├── phase.py         # Phase detection with debounce
│   └── overlay.py       # OpenCV drawing functions
├── inputs/              # Input videos
│   └── archer-1.mp4
├── output/              # Generated outputs
├── requirements.txt     # Python dependencies
└── README.md           # This file
```

## How It Works

### 1. Pose Estimation (Roboflow)

Uses `yolov8n-pose-640` (or custom model) to detect 17 COCO keypoints per person:
- We extract: shoulders, elbows, wrists, hips
- Each keypoint has (x, y, confidence)

### 2. Angle Calculation

Computes the angle at each elbow using vector math (dot product):
```
angle = arccos((v1 · v2) / (|v1| × |v2|))
```
Where v1 = shoulder→elbow and v2 = wrist→elbow

### 3. EMA Smoothing

Reduces frame-to-frame jitter in angles:
```
smoothed = α × current + (1-α) × previous
```
Default α=0.8 means 80% current value, 20% history.

### 4. Phase Detection

Determines exercise phase based on hand position relative to torso:
```
shift_score = (torsoX - handsX) / shoulderWidth
```
- shift_score < -0.10 → LEFT phase
- shift_score > +0.10 → RIGHT phase
- else → CENTER

Debounced to require 6 consecutive frames before changing.

### 5. Overlay

Draws wireframes and text using OpenCV:
- Phase LEFT: Highlight RIGHT arm (green, thick lines)
- Phase RIGHT: Highlight LEFT arm (green, thick lines)
- Center: Both arms yellow
- Low confidence: Gray wireframe, "low conf" label

## Customization

### Using a Custom Roboflow Model

If you've trained a custom pose model on Roboflow:

```bash
# Via command line
python -m app.annotate --input ... --output ... --model-id "your-workspace/your-model/1"

# Or via environment variable
export ROBOFLOW_MODEL_ID="your-workspace/your-model/1"
python -m app.annotate --input ... --output ...
```

### Adjusting Detection Sensitivity

- **More stable phases**: Increase `--debounce-frames` (e.g., 10)
- **Faster phase response**: Decrease `--debounce-frames` (e.g., 3)
- **Smoother angles**: Decrease `--ema-alpha` (e.g., 0.5)
- **More responsive angles**: Increase `--ema-alpha` (e.g., 0.95)
- **Stricter confidence**: Increase `--required-conf` (e.g., 0.5)

## Troubleshooting

### "No person detected"
- Ensure the person is visible and well-lit
- Try a lower `--required-conf` value
- Check that the video file is readable

### Flickering phase detection
- Increase `--debounce-frames` to 8-10
- Adjust `--phase-threshold` if phases never change

### Jittery angle display
- Decrease `--ema-alpha` to 0.5-0.7 for more smoothing

### Model download issues
- Set `ROBOFLOW_API_KEY` if using private models
- Check your internet connection for initial model download
- Models are cached locally after first download

## License

MIT License
