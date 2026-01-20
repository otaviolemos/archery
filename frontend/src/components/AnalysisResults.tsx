import { useState } from 'react';
import { 
  RotateCcw, 
  Download, 
  Play, 
  TrendingUp, 
  Target, 
  Activity,
  ChevronRight,
  CheckCircle2,
  AlertCircle
} from 'lucide-react';
import { AnalysisResults as AnalysisResultsType, AnalysisFrame } from '../types/analysis';

interface Props {
  results: AnalysisResultsType;
  onReset: () => void;
}

export function AnalysisResults({ results, onReset }: Props) {
  const [activeTab, setActiveTab] = useState<'overview' | 'frames'>('overview');

  const formScoreColor = results.formScorePercent >= 80 
    ? 'text-green-400' 
    : results.formScorePercent >= 50 
      ? 'text-yellow-400' 
      : 'text-red-400';

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-display italic text-white">Analysis Complete</h2>
          <p className="text-dark-400 mt-1">
            {results.videoProperties.durationSec.toFixed(1)}s video • {results.videoProperties.totalFrames} frames analyzed
          </p>
        </div>
        <div className="flex gap-3">
          <a
            href={results.videoUrl}
            download
            className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-dark-800 hover:bg-dark-700 
                       text-white transition-colors"
          >
            <Download className="w-4 h-4" />
            <span className="text-sm font-medium">Download Video</span>
          </a>
          <button
            onClick={onReset}
            className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-primary-500 hover:bg-primary-600 
                       text-white transition-colors"
          >
            <RotateCcw className="w-4 h-4" />
            <span className="text-sm font-medium">Analyze Another</span>
          </button>
        </div>
      </div>

      {/* Stats cards */}
      <div className="grid grid-cols-3 gap-6">
        <StatCard
          icon={<Activity className="w-6 h-6" />}
          label="Total Reps"
          value={results.totalReps.toString()}
          color="primary"
        />
        <StatCard
          icon={<Target className="w-6 h-6" />}
          label="Form Score"
          value={`${results.formScorePercent.toFixed(1)}%`}
          color={results.formScorePercent >= 50 ? 'green' : 'red'}
        />
        <StatCard
          icon={<TrendingUp className="w-6 h-6" />}
          label="Video FPS"
          value={results.videoProperties.fps.toFixed(0)}
          color="blue"
        />
      </div>

      {/* Main content */}
      <div className="grid grid-cols-2 gap-8">
        {/* Video player */}
        <div className="glass rounded-3xl overflow-hidden">
          <div className="aspect-video bg-dark-800 relative">
            <video
              src={results.videoUrl}
              controls
              className="w-full h-full object-contain"
            />
          </div>
          <div className="p-4 border-t border-dark-800/50">
            <div className="flex items-center gap-2 text-sm text-dark-400">
              <Play className="w-4 h-4" />
              <span>Annotated video with pose wireframes</span>
            </div>
          </div>
        </div>

        {/* Right panel */}
        <div className="glass rounded-3xl p-6">
          {/* Tabs */}
          <div className="flex gap-2 mb-6">
            <button
              onClick={() => setActiveTab('overview')}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors
                ${activeTab === 'overview' 
                  ? 'bg-primary-500 text-white' 
                  : 'bg-dark-800 text-dark-300 hover:bg-dark-700'
                }`}
            >
              Overview
            </button>
            <button
              onClick={() => setActiveTab('frames')}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors
                ${activeTab === 'frames' 
                  ? 'bg-primary-500 text-white' 
                  : 'bg-dark-800 text-dark-300 hover:bg-dark-700'
                }`}
            >
              Frame Data
            </button>
          </div>

          {activeTab === 'overview' ? (
            <OverviewTab results={results} />
          ) : (
            <FramesTab frames={results.frames} />
          )}
        </div>
      </div>
    </div>
  );
}

function StatCard({ icon, label, value, color }: { 
  icon: React.ReactNode; 
  label: string; 
  value: string; 
  color: 'primary' | 'green' | 'red' | 'blue';
}) {
  const colorClasses = {
    primary: 'from-primary-500/20 to-primary-600/10 text-primary-400',
    green: 'from-green-500/20 to-green-600/10 text-green-400',
    red: 'from-red-500/20 to-red-600/10 text-red-400',
    blue: 'from-blue-500/20 to-blue-600/10 text-blue-400',
  };

  return (
    <div className="glass rounded-2xl p-6">
      <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${colorClasses[color]} 
                       flex items-center justify-center mb-4`}>
        {icon}
      </div>
      <p className="text-sm text-dark-400 mb-1">{label}</p>
      <p className="text-3xl font-semibold text-white">{value}</p>
    </div>
  );
}

function OverviewTab({ results }: { results: AnalysisResultsType }) {
  // Find rep timestamps
  const repFrames = results.frames.filter((f, i) => 
    i > 0 && f.repCount > results.frames[i - 1].repCount
  );

  return (
    <div className="space-y-6">
      {/* Rep timeline */}
      <div>
        <h4 className="text-sm font-medium text-dark-300 mb-3">Rep Timeline</h4>
        <div className="space-y-2">
          {repFrames.length > 0 ? (
            repFrames.map((frame, idx) => (
              <div 
                key={frame.frameIndex}
                className="flex items-center gap-3 p-3 rounded-xl bg-dark-800/50"
              >
                <div className="w-8 h-8 rounded-lg bg-primary-500/20 flex items-center justify-center">
                  <span className="text-sm font-semibold text-primary-400">{idx + 1}</span>
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-white">Rep {idx + 1}</p>
                  <p className="text-xs text-dark-400">at {frame.timestampSec.toFixed(2)}s</p>
                </div>
                <ChevronRight className="w-4 h-4 text-dark-500" />
              </div>
            ))
          ) : (
            <p className="text-sm text-dark-500">No reps detected</p>
          )}
        </div>
      </div>

      {/* Form analysis summary */}
      <div>
        <h4 className="text-sm font-medium text-dark-300 mb-3">Form Analysis</h4>
        <div className="p-4 rounded-xl bg-dark-800/50">
          <div className="flex items-center gap-3 mb-3">
            {results.formScorePercent >= 50 ? (
              <CheckCircle2 className="w-5 h-5 text-green-400" />
            ) : (
              <AlertCircle className="w-5 h-5 text-yellow-400" />
            )}
            <span className="text-white font-medium">
              {results.formScorePercent >= 80 
                ? 'Excellent form!' 
                : results.formScorePercent >= 50 
                  ? 'Good form with room for improvement'
                  : 'Focus on keeping the extended arm straight'
              }
            </span>
          </div>
          <p className="text-sm text-dark-400">
            Your extended arm was at the correct angle {results.formScorePercent.toFixed(0)}% of the time.
            Aim for ≥160° elbow angle when the arm should be straight.
          </p>
        </div>
      </div>

      {/* Video properties */}
      <div>
        <h4 className="text-sm font-medium text-dark-300 mb-3">Video Info</h4>
        <div className="grid grid-cols-2 gap-3">
          <div className="p-3 rounded-xl bg-dark-800/50">
            <p className="text-xs text-dark-500">Resolution</p>
            <p className="text-sm font-medium text-white">
              {results.videoProperties.width}×{results.videoProperties.height}
            </p>
          </div>
          <div className="p-3 rounded-xl bg-dark-800/50">
            <p className="text-xs text-dark-500">Duration</p>
            <p className="text-sm font-medium text-white">
              {results.videoProperties.durationSec.toFixed(1)}s
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

function FramesTab({ frames }: { frames: AnalysisFrame[] }) {
  // Sample every 10th frame for display
  const sampledFrames = frames.filter((_, i) => i % 10 === 0);

  return (
    <div className="space-y-2 max-h-[400px] overflow-y-auto pr-2">
      <div className="grid grid-cols-6 gap-2 text-xs text-dark-500 font-medium pb-2 border-b border-dark-800 sticky top-0 bg-dark-900/90 backdrop-blur-sm">
        <span>Time</span>
        <span>Phase</span>
        <span>Reps</span>
        <span>L Angle</span>
        <span>R Angle</span>
        <span>Form</span>
      </div>
      {sampledFrames.map((frame) => (
        <div 
          key={frame.frameIndex}
          className="grid grid-cols-6 gap-2 text-xs py-2 border-b border-dark-800/50"
        >
          <span className="text-dark-300">{frame.timestampSec.toFixed(2)}s</span>
          <span className={`font-medium ${
            frame.phase === 'LEFT' ? 'text-blue-400' :
            frame.phase === 'RIGHT' ? 'text-green-400' : 'text-dark-400'
          }`}>
            {frame.phase}
          </span>
          <span className="text-white">{frame.repCount}</span>
          <span className="text-dark-300">
            {frame.leftElbowDeg?.toFixed(0) ?? '-'}°
          </span>
          <span className="text-dark-300">
            {frame.rightElbowDeg?.toFixed(0) ?? '-'}°
          </span>
          <span>
            {frame.isGoodForm ? (
              <CheckCircle2 className="w-4 h-4 text-green-400" />
            ) : (
              <AlertCircle className="w-4 h-4 text-yellow-400" />
            )}
          </span>
        </div>
      ))}
    </div>
  );
}
