import { useState } from 'react';
import { Target, Activity, Zap } from 'lucide-react';
import { VideoUpload } from './components/VideoUpload';
import { AnalysisResults } from './components/AnalysisResults';
import { AnalysisResponse } from './types/analysis';

type AppState = 'upload' | 'analyzing' | 'results';

function App() {
  const [state, setState] = useState<AppState>('upload');
  const [results, setResults] = useState<AnalysisResponse | null>(null);
  const [progress, setProgress] = useState(0);

  const handleUpload = async (file: File) => {
    setState('analyzing');
    setProgress(0);

    const formData = new FormData();
    formData.append('video', file);

    // Simulate progress (actual progress would require SSE or WebSocket)
    // Slower progression: ~5% every 800ms, caps at 85% to leave room for completion
    const progressInterval = setInterval(() => {
      setProgress((prev) => Math.min(prev + Math.random() * 5 + 2, 85));
    }, 800);

    try {
      const response = await fetch('/api/analyze', {
        method: 'POST',
        body: formData,
      });

      clearInterval(progressInterval);
      setProgress(100);

      const data: AnalysisResponse = await response.json();

      if (data.success) {
        setResults(data);
        setState('results');
      } else {
        throw new Error(data.error || 'Analysis failed');
      }
    } catch (error) {
      clearInterval(progressInterval);
      console.error('Upload failed:', error);
      setState('upload');
      alert('Analysis failed. Please try again.');
    }
  };

  const handleReset = () => {
    setState('upload');
    setResults(null);
    setProgress(0);
  };

  return (
    <div className="min-h-screen bg-dark-950">
      {/* Background gradient */}
      <div className="fixed inset-0 bg-gradient-to-br from-dark-950 via-dark-900 to-dark-950" />
      <div className="fixed inset-0 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-primary-900/20 via-transparent to-transparent" />
      
      {/* Content */}
      <div className="relative z-10">
        {/* Header */}
        <header className="border-b border-dark-800/50 backdrop-blur-xl bg-dark-950/50">
          <div className="max-w-7xl mx-auto px-6 py-4">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-gradient-to-br from-primary-500 to-primary-600 shadow-lg shadow-primary-500/25">
                <Target className="w-6 h-6 text-white" />
              </div>
              <div>
                <h1 className="text-xl font-semibold text-white">Archer Pushup Analyzer</h1>
                <p className="text-sm text-dark-400">Powered by Roboflow Pose Estimation</p>
              </div>
            </div>
          </div>
        </header>

        {/* Main content */}
        <main className="max-w-7xl mx-auto px-6 py-12">
          {state === 'upload' && (
            <div className="max-w-2xl mx-auto">
              {/* Hero section */}
              <div className="text-center mb-12">
                <h2 className="font-display text-5xl text-white mb-4 italic">
                  Perfect Your <span className="gradient-text">Archer Pushup</span>
                </h2>
                <p className="text-lg text-dark-300 max-w-xl mx-auto">
                  Upload your workout video and get instant AI-powered analysis of your form, 
                  rep count, and elbow angles.
                </p>
              </div>

              {/* Features */}
              <div className="grid grid-cols-3 gap-4 mb-12">
                <div className="glass rounded-2xl p-4 text-center">
                  <div className="w-10 h-10 rounded-xl bg-primary-500/10 flex items-center justify-center mx-auto mb-3">
                    <Activity className="w-5 h-5 text-primary-400" />
                  </div>
                  <p className="text-sm font-medium text-white">Rep Counting</p>
                  <p className="text-xs text-dark-400 mt-1">Automatic detection</p>
                </div>
                <div className="glass rounded-2xl p-4 text-center">
                  <div className="w-10 h-10 rounded-xl bg-primary-500/10 flex items-center justify-center mx-auto mb-3">
                    <Target className="w-5 h-5 text-primary-400" />
                  </div>
                  <p className="text-sm font-medium text-white">Form Analysis</p>
                  <p className="text-xs text-dark-400 mt-1">Elbow angle tracking</p>
                </div>
                <div className="glass rounded-2xl p-4 text-center">
                  <div className="w-10 h-10 rounded-xl bg-primary-500/10 flex items-center justify-center mx-auto mb-3">
                    <Zap className="w-5 h-5 text-primary-400" />
                  </div>
                  <p className="text-sm font-medium text-white">Phase Detection</p>
                  <p className="text-xs text-dark-400 mt-1">Left / Right / Center</p>
                </div>
              </div>

              {/* Upload component */}
              <VideoUpload onUpload={handleUpload} />
            </div>
          )}

          {state === 'analyzing' && (
            <div className="max-w-md mx-auto text-center">
              <div className="glass rounded-3xl p-12 glow">
                {/* Animated icon */}
                <div className="relative w-24 h-24 mx-auto mb-8">
                  <div className="absolute inset-0 rounded-full bg-primary-500/20 animate-ping" />
                  <div className="absolute inset-2 rounded-full bg-primary-500/30 animate-pulse" />
                  <div className="absolute inset-4 rounded-full bg-gradient-to-br from-primary-400 to-primary-600 flex items-center justify-center">
                    <Activity className="w-8 h-8 text-white animate-pulse" />
                  </div>
                </div>

                <h3 className="text-2xl font-semibold text-white mb-2">
                  Analyzing Your Video
                </h3>
                <p className="text-dark-400 mb-8">
                  Running pose estimation and form analysis...
                </p>

                {/* Progress bar */}
                <div className="w-full h-2 bg-dark-800 rounded-full overflow-hidden">
                  <div 
                    className="h-full bg-gradient-to-r from-primary-500 to-primary-400 transition-all duration-300 ease-out"
                    style={{ width: `${progress}%` }}
                  />
                </div>
                <p className="text-sm text-dark-500 mt-3">{Math.round(progress)}% complete</p>
              </div>
            </div>
          )}

          {state === 'results' && results && (
            <AnalysisResults results={results.results} onReset={handleReset} />
          )}
        </main>

        {/* Footer */}
        <footer className="border-t border-dark-800/50 mt-auto">
          <div className="max-w-7xl mx-auto px-6 py-6 text-center">
            <p className="text-sm text-dark-500">
              Built with Roboflow Inference • YOLOv8 Pose Estimation
            </p>
          </div>
        </footer>
      </div>
    </div>
  );
}

export default App;
