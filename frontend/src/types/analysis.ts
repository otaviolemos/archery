export interface AnalysisFrame {
  frameIndex: number;
  timestampSec: number;
  phase: 'LEFT' | 'RIGHT' | 'CENTER';
  repCount: number;
  leftElbowDeg: number | null;
  rightElbowDeg: number | null;
  isGoodForm: boolean;
  formFeedback: string;
}

export interface VideoProperties {
  fps: number;
  width: number;
  height: number;
  totalFrames: number;
  durationSec: number;
}

export interface AnalysisResults {
  totalReps: number;
  formScorePercent: number;
  videoUrl: string;
  jsonUrl: string;
  videoProperties: VideoProperties;
  frames: AnalysisFrame[];
}

export interface AnalysisResponse {
  success: boolean;
  jobId: string;
  results: AnalysisResults;
  error?: string;
}
