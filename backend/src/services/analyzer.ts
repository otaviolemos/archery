/**
 * Python Analyzer Service
 * 
 * Wraps the Python pose analysis script, executing it as a subprocess
 * and parsing the results.
 */

import { spawn } from 'child_process';
import path from 'path';
import fs from 'fs/promises';

export interface AnalysisOptions {
  modelId?: string;
  requiredConf?: number;
  emaAlpha?: number;
  maxJump?: number;
  straightThreshold?: number;
  phaseThreshold?: number;
  debounceFrames?: number;
}

export interface AnalysisResult {
  sourceVideo: string;
  outputVideo: string;
  settings: Record<string, unknown>;
  videoProperties: {
    fps: number;
    width: number;
    height: number;
    totalFrames: number;
    durationSec: number;
  };
  summary: {
    totalReps: number;
    formScorePercent: number;
  };
  frames: Array<{
    frameIndex: number;
    timestampSec: number;
    phase: string;
    repCount: number;
    leftElbowDeg: number | null;
    rightElbowDeg: number | null;
    isGoodForm: boolean;
    formFeedback: string;
  }>;
}

export class PythonAnalyzer {
  private pythonPath: string;
  private projectRoot: string;

  constructor() {
    // Path to the Python executable in the virtual environment
    this.projectRoot = path.join(__dirname, '../../..');
    
    // Try venv Python first, fall back to system Python 3.12
    this.pythonPath = path.join(this.projectRoot, 'venv/bin/python');
  }

  /**
   * Run the Python analysis script on a video file.
   * 
   * @param inputPath - Path to the input video file
   * @param outputPath - Path where the annotated video will be saved
   * @param options - Analysis configuration options
   * @returns Promise<AnalysisResult> - The analysis results from the JSON sidecar
   */
  async analyze(
    inputPath: string,
    outputPath: string,
    options: AnalysisOptions = {}
  ): Promise<AnalysisResult> {
    // Build command arguments
    const args = [
      '-m', 'app.annotate',
      '--input', inputPath,
      '--output', outputPath,
    ];

    // Add optional arguments
    if (options.modelId) {
      args.push('--model-id', options.modelId);
    }
    if (options.requiredConf !== undefined) {
      args.push('--required-conf', options.requiredConf.toString());
    }
    if (options.emaAlpha !== undefined) {
      args.push('--ema-alpha', options.emaAlpha.toString());
    }
    if (options.maxJump !== undefined) {
      args.push('--max-jump', options.maxJump.toString());
    }
    if (options.straightThreshold !== undefined) {
      args.push('--straight-threshold', options.straightThreshold.toString());
    }
    if (options.phaseThreshold !== undefined) {
      args.push('--phase-threshold', options.phaseThreshold.toString());
    }
    if (options.debounceFrames !== undefined) {
      args.push('--debounce-frames', options.debounceFrames.toString());
    }

    console.log(`🐍 Running: ${this.pythonPath} ${args.join(' ')}`);

    // Run the Python script
    await this.runPython(args);

    // Read and parse the JSON sidecar
    const jsonPath = outputPath.replace(/\.mp4$/, '.json');
    const jsonContent = await fs.readFile(jsonPath, 'utf-8');
    const result: AnalysisResult = JSON.parse(jsonContent);

    return result;
  }

  /**
   * Execute Python script as a subprocess.
   */
  private runPython(args: string[]): Promise<void> {
    return new Promise((resolve, reject) => {
      const process = spawn(this.pythonPath, args, {
        cwd: this.projectRoot,
        env: {
          ...globalThis.process.env,
          // Ensure Python can find the app module
          PYTHONPATH: this.projectRoot,
        }
      });

      let stdout = '';
      let stderr = '';

      process.stdout.on('data', (data) => {
        const text = data.toString();
        stdout += text;
        // Log progress updates
        if (text.includes('Progress:') || text.includes('Loading') || text.includes('Processed')) {
          console.log(`   ${text.trim()}`);
        }
      });

      process.stderr.on('data', (data) => {
        const text = data.toString();
        stderr += text;
        // Filter out warnings (they're noisy but not errors)
        if (!text.includes('Warning') && !text.includes('Deprecated') && !text.includes('ModelDependencyMissing')) {
          console.error(`   ⚠️ ${text.trim()}`);
        }
      });

      process.on('close', (code) => {
        if (code === 0) {
          resolve();
        } else {
          reject(new Error(`Python process exited with code ${code}: ${stderr}`));
        }
      });

      process.on('error', (err) => {
        reject(new Error(`Failed to start Python process: ${err.message}`));
      });
    });
  }
}
