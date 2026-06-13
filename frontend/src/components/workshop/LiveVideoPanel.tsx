import React, { useState, useEffect, useRef, useCallback } from "react";
import { Video, Maximize2, Minimize2, ChevronLeft, ChevronRight, SkipForward, Play } from "lucide-react";
import { usePersistentState } from "@/hooks/usePersistentState";
import { Tooltip } from "../Tooltip";
import { cn } from "@/lib/utils";

interface VideoPlayerPanelProps {
  isRunning:         boolean;
  minimized:         boolean;
  onToggleMinimize:  () => void;
  selectedRunId?:    string | null;
}

// Parses backend filenames like "BEST_FINAL_BEST_SCORE_ep100_sc15_st200.mp4" into "🏆 Ep 100 (Score 15)"
function parseVideoName(url: string) {
  const filename = url.split('/').pop() || "";
  let name = filename;
  const epMatch = filename.match(/ep(\d+)/);
  const scMatch = filename.match(/s[c]?([0-9_na]+)/);
  if (epMatch) {
    name = `Ep ${epMatch[1]}`;
    if (scMatch) name += ` - Score ${scMatch[1].replace("_na", "N/A")}`;
    if (filename.includes("BEST") || filename.includes("HIGHSCORE")) name = `🏆 ${name}`;
  }
  return name;
}

export const LiveVideoPanel = React.memo(function LiveVideoPanelBase({
  isRunning, minimized, onToggleMinimize, selectedRunId
}: VideoPlayerPanelProps) {
  const [videos, setVideos] = useState<string[]>([]);
  const [isHovered, setIsHovered] = useState(false);
  const [selectedIndex, setSelectedIndex] = useState<number>(-1);
  const [autoPlayMode, setAutoPlayMode] = usePersistentState("rldeck_vid_autoplay", false);
  const [loading, setLoading] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
  const videoRef = useRef<HTMLVideoElement>(null);
  const pollRef = useRef<ReturnType<typeof setInterval>>();
  const initialLoadDone = useRef(false);

  // Reset initial load state when run changes
  useEffect(() => {
    initialLoadDone.current = false;
  }, [selectedRunId]);

  const fetchVideos = useCallback(async () => {
    try {
      let runId = selectedRunId;
      if (!runId || runId === "__ongoing__") {
          const status = await fetch("/api/train/status").then(r => r.json());
          runId = status.active_run;
      }
      if (!runId) {
          setVideos([]);
          return;
      }

      setLoading(true);
      const res = await fetch(`/api/runs/${runId}/videos`).then(r => r.json()).catch(() => null);
      if (res?.videos) {
          // Map to absolute URLs
          const urlList = res.videos.map((v: string) => `/output/${v}`);
          setVideos(prev => {
            // Only update state if array changed to avoid unnecessary re-renders
            if (prev.length === urlList.length && prev[prev.length-1] === urlList[urlList.length-1]) {
                return prev;
            }
            return urlList;
          });
      } else {
          setVideos([]);
      }
    } catch {}
    finally { setLoading(false); }
  },[selectedRunId]);

  // Initial fetch and polling if running
  useEffect(() => {
    fetchVideos();
    if (isRunning) {
      pollRef.current = setInterval(fetchVideos, 5000);
    } else {
      clearInterval(pollRef.current);
    }
    return () => clearInterval(pollRef.current);
  }, [isRunning, fetchVideos]);

  // Handle Auto-Latest logic
  useEffect(() => {
    if (videos.length > 0 && autoPlayMode) {
      setSelectedIndex(videos.length - 1);
    } else if (videos.length === 0) {
      setSelectedIndex(-1);
    }

    if (videos.length > 0) {
      setTimeout(() => {
        initialLoadDone.current = true;
      }, 50);
    }
  }, [videos, autoPlayMode]);

  const handleSelect = (idx: number) => {
    setSelectedIndex(idx);
    setAutoPlayMode(idx === videos.length - 1);
  };

  const currentVideo = videos[selectedIndex];

  useEffect(() => {
    setIsPlaying(false);
  }, [currentVideo]);

  return (
    <div className={cn("live-video-panel", minimized && "live-video-panel--minimized")}>
      <div className="live-video-header" style={{ display: "flex", gap: 6, alignItems: "center" }}>
        {!minimized && videos.length > 0 && (
          <div style={{ display: "flex", alignItems: "center", gap: 2, flex: 1, minWidth: 0 }}>
            <button className="icon-btn" style={{ width: 18, height: 18, minHeight:0, padding:0, flexShrink: 0 }}
              disabled={selectedIndex <= 0} onClick={() => handleSelect(selectedIndex - 1)}>
              <ChevronLeft size={10} />
            </button>

            <select
              style={{
                background: "var(--surface2)", border: "1px solid var(--border2)", borderRadius: 3,
                color: "var(--text2)", fontSize: 9, fontFamily: "var(--font-mono)", padding: "1px 4px",
                flex: 1, minWidth: 0, outline: "none", cursor: "pointer", overflow: "hidden",
                textOverflow: "ellipsis"
              }}
              value={selectedIndex}
              onChange={(e) => handleSelect(Number(e.target.value))}
            >
              {videos.map((url, i) => (
                <option key={url} value={i}>{parseVideoName(url)}</option>
              ))}
            </select>

            <button className="icon-btn" style={{ width: 18, height: 18, minHeight:0, padding:0, flexShrink: 0 }}
              disabled={selectedIndex >= videos.length - 1} onClick={() => handleSelect(selectedIndex + 1)}>
              <ChevronRight size={10} />
            </button>

            <Tooltip text={autoPlayMode ? "Autoplay Newest: ON" : "Autoplay Newest: OFF"} position="bottom" align="right">
              <button
                className={cn("icon-btn", autoPlayMode && "pill--active")}
                style={{
                  width: 18, height: 18, minHeight:0, padding:0, flexShrink: 0,
                  background: autoPlayMode ? "var(--surface3)" : "transparent",
                  borderColor: autoPlayMode ? "var(--text2)" : "var(--border2)"
                }}
                onClick={() => {
                   const next = !autoPlayMode;
                   setAutoPlayMode(next);
                   if (next && videos.length > 0) setSelectedIndex(videos.length - 1);
                }}
              >
                <Play size={9} color={autoPlayMode ? "var(--text2)" : "var(--text3)"} fill={autoPlayMode ? "var(--text2)" : "none"} />
              </button>
            </Tooltip>
          </div>
        )}

        {(!videos.length || minimized) && (
          <span className="panel-title" style={{ fontSize: 9, flex: 1 }}>Highlights</span>
        )}

        <button className="icon-btn" onClick={onToggleMinimize} style={{ flexShrink: 0 }}>
          {minimized ? <Maximize2 size={11} /> : <Minimize2 size={11} />}
        </button>
      </div>

      {!minimized && (
        <div className="live-video-body" onMouseEnter={() => setIsHovered(true)} onMouseLeave={() => setIsHovered(false)}>
          {currentVideo ? (
            <div style={{ position: 'relative', display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', width: '100%', background: '#000' }}>
              <video
                ref={videoRef}
                className="live-video"
                src={currentVideo}
                loop
                muted
                playsInline
                key={currentVideo}
                autoPlay={autoPlayMode && initialLoadDone.current}
                onPlay={() => setIsPlaying(true)}
                onPause={() => setIsPlaying(false)}
                onEnded={() => setIsPlaying(false)}
              />
              <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', background: (!isPlaying || isHovered) ? 'rgba(0,0,0,0.4)' : 'transparent', pointerEvents: 'none' }}>
                <button
                  className="action-btn"
                  style={{ background: 'var(--surface)', color: 'var(--text)', padding: '8px 16px', borderRadius: '4px', fontSize: '11px', fontWeight: 'bold', border: '1px solid var(--border2)', cursor: 'pointer', pointerEvents: 'auto', opacity: (!isPlaying || isHovered) ? 1 : 0, transition: 'opacity 0.2s' }}
                  onClick={() => {
                    if (videoRef.current) {
                      if (isPlaying) videoRef.current.pause();
                      else videoRef.current.play();
                    }
                  }}
                >
                  {isPlaying ? "PAUSE" : "PLAY HIGHLIGHT"}
                </button>
              </div>
            </div>
          ) : (
            <div className="live-video-empty">
              <Video size={24} style={{ opacity: 0.15 }} />
              <span>{loading ? "Loading..." : "No highlight videos saved yet."}</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
});
