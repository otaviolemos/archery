/**
 * Archery Pushup Analysis Backend
 * 
 * This Express server wraps the Python pose analysis pipeline:
 * 1. Receives video uploads from frontend
 * 2. Calls Python analysis script
 * 3. Returns annotated video + JSON metrics
 */

import express from 'express';
import cors from 'cors';
import path from 'path';
import { analyzeRouter } from './routes/analyze';

const app = express();
const PORT = process.env.PORT || 3001;

// Middleware
app.use(cors());
app.use(express.json());

// Serve static files (for downloading results)
app.use('/results', express.static(path.join(__dirname, '../../output')));

// Routes
app.use('/api/analyze', analyzeRouter);

// Health check
app.get('/health', (req, res) => {
  res.json({ status: 'ok', service: 'archery-backend' });
});

// Start server
app.listen(PORT, () => {
  console.log(`🏹 Archery Analysis Backend running on http://localhost:${PORT}`);
  console.log(`   POST /api/analyze - Upload video for analysis`);
  console.log(`   GET /health - Health check`);
});
