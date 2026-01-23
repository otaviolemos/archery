# Archer Pushup Pose Analyzer

A full-stack application that analyzes front-facing archer pushup videos with arm wireframes, elbow angles, rep counting, and form evaluation using **Roboflow pose estimation**.

## Why This Project

This project was built to explore the full path from **Roboflow pose models to a user-facing product feature**.

Rather than focusing on model training, the goal was to understand:
- how pose estimation behaves in real video inputs,
- how noisy predictions affect UX,
- and how to design a simple, debounced, explainable system that could plausibly ship as part of a real application.

The focus was intentionally on **system design, data flow, and user feedback**, not model architecture.

## Architecture

```
┌─────────────────┐      ┌──────────────────┐      ┌─────────────────┐
│  React Frontend │ ───▶ │  Node.js Backend │ ───▶ │  Python Engine  │
│  (Vite + TS)    │      │  (Express + TS)  │      │  (Roboflow)     │
└─────────────────┘      └──────────────────┘      └─────────────────┘
     Port 5173               Port 3001              CLI / Child Process
```

## Features

- **Arm Wireframes**: Draws shoulder → elbow → wrist connections for both arms
- **Elbow Angles**: Displays the angle at each elbow joint (smoothed with EMA)
- **Phase Detection**: Identifies LEFT / RIGHT / CENTER phases with debounce
- **Rep Counting**: Automatically counts complete repetitions (LEFT → RIGHT → LEFT = 1 rep)
- **Form Evaluation**: Checks if the extended arm is straight (≥150°) and provides feedback
- **Smart Highlighting**: Highlights the arm that should be extended based on phase
- **Low Confidence Handling**: Grays out arms when keypoint confidence is below threshold
- **JSON Metrics**: Outputs per-frame data for debugging and future analysis
- **Web Interface**: Upload videos via a beautiful React UI and view results instantly

## Design Tradeoffs & Limitations

This is intentionally a simple prototype, with several known limitations:

- **Single-person assumption**: The pipeline assumes one visible subject; a production system would need identity tracking.
- **Heuristic phase detection**: Phase logic is rule-based for transparency; a learned approach could be explored later.
- **Offline processing**: This runs on recorded video; a real-time version would require different latency and buffering strategies.
- **Minimal testing**: Core geometry and phase logic are deterministic and testable, but tests were omitted to keep the MVP small.

These constraints were chosen to prioritize clarity and iteration speed over completeness.

---

## Quick Start (Web App)

### Prerequisites

- **Python 3.12** (Roboflow Inference SDK doesn't support Python 3.13 yet)
- **Node.js 18+** and npm

### 1. Set up Python environment

```bash
# Install Python 3.12 if needed (macOS)
brew install python@3.12

# Create venv with Python 3.12 (macOS)
/opt/homebrew/bin/python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Windows alternative:
# py -3.12 -m venv venv
# venv\Scripts\activate
```

### 2. Start the backend

```bash
# Make sure the Python venv is activated first!
source venv/bin/activate

cd backend
npm install
npm run dev
# Server runs on http://localhost:3001
```

### 3. Start the frontend (new terminal)

```bash
cd frontend
npm install
npm run dev
# Opens http://localhost:5173
```

### 4. Use the app

1. Open http://localhost:5173 in your browser
2. Upload an archer pushup video (MP4, MOV, or AVI)
3. Wait for analysis to complete
4. View the annotated video with rep count, form score, and per-frame metrics

---

## CLI Usage (Without Web Interface)

If you prefer to run the Python analysis directly without the web interface:

### Basic Usage

```bash
# Activate venv first
source venv/bin/activate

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
| `--max-jump` | 50 | Max pixel jump before keypoint is rejected as outlier |
| `--straight-threshold` | 150.0 | Minimum angle (degrees) for "straight arm" form |
| `--model-id` | yolov8n-pose-640 | Roboflow model identifier |

## Output

### Annotated Video (`output/annotated.mp4`)

- Green wireframe: Highlighted arm (should be extended)
- Yellow wireframe: Non-highlighted arm
- Gray wireframe: Low confidence detection
- Phase label at top-left: LEFT / RIGHT / CENTER
- Rep count at top-right: "Reps: 5"
- Angle labels near each elbow: "L: 145°", "R: 92°"
- Form feedback at bottom: "Good form!" (green) or "Bend extended arm!" (red)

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
  "totalReps": 5,
  "formScorePercent": 87.3,
  "frames": [
    {
      "frameIndex": 0,
      "timestampSec": 0.0,
      "phase": "CENTER",
      "leftElbowDeg": 145.3,
      "rightElbowDeg": 142.8,
      "leftConfOk": true,
      "rightConfOk": true,
      "repCount": 0,
      "formFeedback": "Good form!",
      "isGoodForm": true
    }
  ]
}
```

---

## API Reference

### `POST /api/analyze`

Upload a video for analysis.

**Request:**
- Content-Type: `multipart/form-data`
- Body: `video` - Video file (MP4, MOV, or AVI, max 100MB)

**Response:**
```json
{
  "success": true,
  "results": {
    "videoUrl": "/api/outputs/annotated-1234567890.mp4",
    "totalReps": 5,
    "formScorePercent": 87.3,
    "videoProperties": {
      "fps": 30.0,
      "width": 1920,
      "height": 1080,
      "totalFrames": 450,
      "durationSec": 15.0
    },
    "frames": [...]
  }
}
```

### `GET /api/outputs/:filename`

Retrieve the annotated video file.

### `GET /api/health`

Health check endpoint.

## Project Structure

```
archery/
├── app/                      # Python analysis engine
│   ├── __init__.py           # Package init
│   ├── annotate.py           # CLI entry point & main pipeline
│   ├── pose.py               # Roboflow inference wrapper
│   ├── geometry.py           # Angle calculation & EMA smoothing
│   ├── phase.py              # Phase detection, rep counting, form evaluation
│   └── overlay.py            # OpenCV drawing functions
│
├── backend/                  # TypeScript API server
│   ├── src/
│   │   ├── index.ts          # Express server setup
│   │   ├── routes/
│   │   │   └── analyze.ts    # Video upload & analysis endpoint
│   │   └── services/
│   │       └── analyzer.ts   # Python script wrapper
│   ├── uploads/              # Temporary uploaded files
│   ├── outputs/              # Generated annotated videos
│   ├── package.json
│   └── tsconfig.json
│
├── frontend/                 # React web interface
│   ├── src/
│   │   ├── App.tsx           # Main application component
│   │   ├── components/
│   │   │   ├── VideoUpload.tsx
│   │   │   └── AnalysisResults.tsx
│   │   └── types/
│   │       └── analysis.ts   # TypeScript interfaces
│   ├── package.json
│   └── vite.config.ts
│
├── inputs/                   # Sample input videos
├── output/                   # CLI output directory
├── requirements.txt          # Python dependencies
└── README.md
```

## How It Works

### 1. Pose Estimation (Roboflow)

Uses a Roboflow-hosted `YOLOv8` pose model (`yolov8n-pose-640`) via the Roboflow Inference SDK:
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
- shift_score < -0.10 → RIGHT phase (going right, hands shifted right)
- shift_score > +0.10 → LEFT phase (going left, hands shifted left)
- else → CENTER

Debounced to require 6 consecutive frames before changing.

### 5. Rep Counting

Counts complete archer pushup repetitions:
- A rep is a full cycle: LEFT → RIGHT → LEFT (or RIGHT → LEFT → RIGHT)
- Tracks the starting side and only counts when returning to that side
- CENTER phases are ignored for rep counting

### 6. Form Evaluation

Evaluates if the extended arm is straight during each phase:
- During LEFT phase (going left): checks if RIGHT elbow angle ≥ 150°
- During RIGHT phase (going right): checks if LEFT elbow angle ≥ 150°
- Provides real-time feedback ("Good form!" or "Bend extended arm!")
- Calculates overall form score as percentage of frames with good form

### 7. Overlay

Draws wireframes and text using OpenCV:
- Phase LEFT (going left): Highlight RIGHT arm (green, thick lines)
- Phase RIGHT (going right): Highlight LEFT arm (green, thick lines)
- Center: Both arms yellow
- Low confidence: Gray wireframe, "low conf" label
- Rep count displayed in top-right corner
- Form feedback displayed at bottom of frame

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
