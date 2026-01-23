/**
 * Analysis Routes
 * 
 * Handles video upload and analysis requests.
 */

import { Router, Request, Response } from 'express';
import multer from 'multer';
import path from 'path';
import { v4 as uuidv4 } from 'uuid';
import { PythonAnalyzer, AnalysisOptions } from '../services/analyzer';

const router = Router();

// Configure multer for video uploads
const storage = multer.diskStorage({
  destination: (req, file, cb) => {
    // Save uploads to the inputs folder
    cb(null, path.join(__dirname, '../../../inputs'));
  },
  filename: (req, file, cb) => {
    // Generate unique filename
    const ext = path.extname(file.originalname);
    const filename = `upload_${uuidv4()}${ext}`;
    cb(null, filename);
  }
});

const upload = multer({
  storage,
  fileFilter: (req, file, cb) => {
    // Accept video files by MIME type or extension
    const allowedTypes = ['video/mp4', 'video/quicktime', 'video/x-msvideo', 'video/mpeg'];
    const allowedExtensions = ['.mp4', '.mov', '.avi', '.mpeg'];
    const ext = path.extname(file.originalname).toLowerCase();
    
    if (allowedTypes.includes(file.mimetype) || allowedExtensions.includes(ext)) {
      cb(null, true);
    } else {
      cb(new Error(`Invalid file type: ${file.mimetype} / ${ext}. Only MP4, MOV, and AVI are allowed.`));
    }
  },
  limits: {
    fileSize: 100 * 1024 * 1024, // 100MB max
  }
});

// Initialize the Python analyzer
const analyzer = new PythonAnalyzer();

/**
 * POST /api/analyze
 * 
 * Upload a video and run pose analysis.
 * 
 * Request:
 *   - multipart/form-data with 'video' field
 *   - Optional query params: modelId, requiredConf, emaAlpha, maxJump, straightThreshold
 * 
 * Response:
 *   {
 *     success: boolean,
 *     jobId: string,
 *     results: {
 *       totalReps: number,
 *       formScorePercent: number,
 *       videoUrl: string,
 *       jsonUrl: string,
 *       frames: array
 *     }
 *   }
 */
router.post('/', upload.single('video'), async (req: Request, res: Response): Promise<void> => {
  try {
    // Check if file was uploaded
    if (!req.file) {
      res.status(400).json({ success: false, error: 'No video file uploaded' });
      return;
    }

    const jobId = uuidv4();
    const inputPath = req.file.path;
    const outputFilename = `analysis_${jobId}.mp4`;
    const outputPath = path.join(__dirname, '../../../output', outputFilename);

    console.log(`📹 Received video: ${req.file.originalname}`);
    console.log(`🔄 Starting analysis job: ${jobId}`);

    // Parse options from query params
    const options: AnalysisOptions = {
      modelId: (req.query.modelId as string) || 'yolov8m-pose-640',
      requiredConf: parseFloat(req.query.requiredConf as string) || 0.10,
      emaAlpha: parseFloat(req.query.emaAlpha as string) || 0.5,
      maxJump: parseFloat(req.query.maxJump as string) || 60,
      straightThreshold: parseFloat(req.query.straightThreshold as string) || 150,
      phaseThreshold: parseFloat(req.query.phaseThreshold as string) || 0.15,  // Less sensitive than 0.10
    };

    // Run the Python analysis
    const result = await analyzer.analyze(inputPath, outputPath, options);

    console.log(`✅ Analysis complete: ${result.summary.totalReps} reps, ${result.summary.formScorePercent}% form score`);

    // Return results
    res.json({
      success: true,
      jobId,
      results: {
        totalReps: result.summary.totalReps,
        formScorePercent: result.summary.formScorePercent,
        videoUrl: `/results/${outputFilename}`,
        jsonUrl: `/results/analysis_${jobId}.json`,
        videoProperties: result.videoProperties,
        frames: result.frames,
      }
    });

  } catch (error) {
    console.error('❌ Analysis failed:', error);
    res.status(500).json({
      success: false,
      error: error instanceof Error ? error.message : 'Analysis failed'
    });
  }
});

/**
 * GET /api/analyze/status/:jobId
 * 
 * Check the status of an analysis job (for future async implementation)
 */
router.get('/status/:jobId', (req: Request, res: Response) => {
  // For now, analysis is synchronous
  // In the future, this could check job status in a queue
  res.json({
    jobId: req.params.jobId,
    status: 'complete'
  });
});

export { router as analyzeRouter };
