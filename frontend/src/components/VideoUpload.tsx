import { useState, useCallback } from 'react';
import { Upload, Film, X } from 'lucide-react';

interface VideoUploadProps {
  onUpload: (file: File) => void;
}

export function VideoUpload({ onUpload }: VideoUploadProps) {
  const [isDragging, setIsDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);

  const handleDrag = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
  }, []);

  const handleDragIn = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  }, []);

  const handleDragOut = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);

    const files = e.dataTransfer.files;
    if (files && files.length > 0) {
      handleFile(files[0]);
    }
  }, []);

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (files && files.length > 0) {
      handleFile(files[0]);
    }
  };

  const handleFile = (file: File) => {
    if (!file.type.startsWith('video/')) {
      alert('Please upload a video file');
      return;
    }

    setSelectedFile(file);
    
    // Create preview URL
    const url = URL.createObjectURL(file);
    setPreview(url);
  };

  const clearSelection = () => {
    setSelectedFile(null);
    if (preview) {
      URL.revokeObjectURL(preview);
      setPreview(null);
    }
  };

  const handleSubmit = () => {
    if (selectedFile) {
      onUpload(selectedFile);
    }
  };

  return (
    <div className="space-y-6">
      {!selectedFile ? (
        <div
          className={`
            relative border-2 border-dashed rounded-3xl p-12 text-center transition-all duration-300
            ${isDragging 
              ? 'border-primary-500 bg-primary-500/10' 
              : 'border-dark-700 hover:border-dark-600 bg-dark-900/50'
            }
          `}
          onDragEnter={handleDragIn}
          onDragLeave={handleDragOut}
          onDragOver={handleDrag}
          onDrop={handleDrop}
        >
          <input
            type="file"
            accept="video/*"
            onChange={handleFileInput}
            className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
          />

          <div className="flex flex-col items-center">
            <div className={`
              w-16 h-16 rounded-2xl flex items-center justify-center mb-6 transition-colors
              ${isDragging ? 'bg-primary-500' : 'bg-dark-800'}
            `}>
              <Upload className={`w-8 h-8 ${isDragging ? 'text-white' : 'text-dark-400'}`} />
            </div>

            <p className="text-lg font-medium text-white mb-2">
              {isDragging ? 'Drop your video here' : 'Drag and drop your video'}
            </p>
            <p className="text-dark-400 mb-4">
              or click to browse
            </p>
            <p className="text-sm text-dark-500">
              Supports MP4, MOV, AVI • Max 100MB
            </p>
          </div>
        </div>
      ) : (
        <div className="glass rounded-3xl p-6">
          <div className="flex items-start gap-4">
            {/* Video preview */}
            <div className="relative w-48 h-32 rounded-xl overflow-hidden bg-dark-800 flex-shrink-0">
              {preview && (
                <video
                  src={preview}
                  className="w-full h-full object-cover"
                  muted
                />
              )}
              <div className="absolute inset-0 bg-gradient-to-t from-dark-900/80 to-transparent" />
              <div className="absolute bottom-2 left-2 flex items-center gap-1.5 text-white">
                <Film className="w-4 h-4" />
                <span className="text-xs font-medium">Video</span>
              </div>
            </div>

            {/* File info */}
            <div className="flex-1 min-w-0">
              <h4 className="font-medium text-white truncate">{selectedFile.name}</h4>
              <p className="text-sm text-dark-400 mt-1">
                {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB
              </p>
            </div>

            {/* Remove button */}
            <button
              onClick={clearSelection}
              className="p-2 rounded-lg hover:bg-dark-800 transition-colors"
            >
              <X className="w-5 h-5 text-dark-400" />
            </button>
          </div>

          {/* Analyze button */}
          <button
            onClick={handleSubmit}
            className="w-full mt-6 py-4 px-6 rounded-2xl bg-gradient-to-r from-primary-500 to-primary-600 
                       text-white font-semibold text-lg shadow-lg shadow-primary-500/25
                       hover:shadow-xl hover:shadow-primary-500/30 hover:scale-[1.02]
                       active:scale-[0.98] transition-all duration-200"
          >
            Analyze Video
          </button>
        </div>
      )}
    </div>
  );
}
