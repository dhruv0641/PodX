import React, { useEffect, useRef, useState } from "react";
import {
  Upload,
  ImagePlus,
  Captions,
  Palette,
  Music2,
  Play,
  Pause,
  SkipBack,
  Download,
  Plus,
  Trash2,
  Loader2,
  Check,
  AlertCircle,
} from "lucide-react";
import { PodcastEpisode } from "../types";
import {
  formats,
  LayerId,
  Layout,
  VideoFormat,
  useLayoutHistory,
  validLayout,
} from "../video/layout";
import {
  LayoutCanvas,
  LayoutInspector,
  LayoutToolbar,
} from "../video/LayoutEditor";

type Cue = {
  start_time: number;
  end_time: number;
  text: string;
  speaker: string;
};
type Source = {
  source_id: string;
  audio_url: string;
  title: string;
  cues: Cue[];
};
type InspectorTab = "audio" | "design" | "captions";
const formatTime = (value: number) =>
  `${Math.floor((value || 0) / 60)}:${Math.floor((value || 0) % 60)
    .toString()
    .padStart(2, "0")}`;

async function readResponse(response: Response) {
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    if (typeof detail === "string" && detail.includes("Application Control"))
      throw new Error(
        "Windows blocked the local caption model. Import an SRT file or edit the episode captions below.",
      );
    throw new Error(
      typeof detail === "string"
        ? detail
        : "The request failed. Please try again.",
    );
  }
  return data;
}

function FileButton({
  label,
  accept,
  disabled,
  onFile,
  icon = <Upload size={16} />,
}: {
  label: string;
  accept: string;
  disabled?: boolean;
  onFile: (file: File) => void;
  icon?: React.ReactNode;
}) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <button
        className="btn btn-secondary"
        disabled={disabled}
        onClick={() => input.current?.click()}
      >
        {icon}
        {label}
      </button>
      <input
        ref={input}
        type="file"
        accept={accept}
        aria-label={label}
        hidden
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) onFile(file);
          event.target.value = "";
        }}
      />
    </>
  );
}

function Visualizer({
  audio,
  playing,
  color,
  mode,
}: {
  audio: React.RefObject<HTMLAudioElement>;
  playing: boolean;
  color: string;
  mode: string;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const context = useRef<AudioContext | null>(null);
  const analyser = useRef<AnalyserNode | null>(null);
  useEffect(() => {
    if (playing && audio.current && !context.current) {
      context.current = new AudioContext();
      const node = context.current.createMediaElementSource(audio.current);
      analyser.current = context.current.createAnalyser();
      analyser.current.fftSize = 256;
      node.connect(analyser.current);
      analyser.current.connect(context.current.destination);
    }
    if (playing) void context.current?.resume();
    const data = new Uint8Array(128);
    let frame = 0;
    function draw() {
      const ctx = canvas.current?.getContext("2d");
      if (!ctx) return;
      ctx.clearRect(0, 0, 440, 110);
      if (mode !== "none") {
        ctx.fillStyle = color;
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        if (playing && analyser.current) {
          if (mode === "spectrum") {
            analyser.current.getByteFrequencyData(data);
            for (let i = 0; i < 40; i++) {
              const height = (data[i] / 255) * 100;
              ctx.fillRect(i * 11, 110 - height, 7, height);
            }
          } else {
            analyser.current.getByteTimeDomainData(data);
            ctx.beginPath();
            data.forEach((value, i) => {
              const y = (value / 255) * 110;
              if (i === 0) ctx.moveTo(0, y);
              else ctx.lineTo((i / 127) * 440, y);
            });
            ctx.stroke();
          }
        } else {
          ctx.globalAlpha = 0.35;
          ctx.fillRect(0, 54, 440, 2);
          ctx.globalAlpha = 1;
        }
      }
      if (playing) frame = requestAnimationFrame(draw);
    }
    draw();
    return () => cancelAnimationFrame(frame);
  }, [audio, playing, color, mode]);
  useEffect(
    () => () => {
      void context.current?.close();
    },
    [],
  );
  return (
    <canvas
      ref={canvas}
      width={440}
      height={110}
      className="scene-visualizer"
      aria-hidden="true"
    />
  );
}

export function VideoStudioView({
  activeEpisode,
  active = true,
  episodeRequest = 0,
}: {
  activeEpisode: PodcastEpisode | null;
  active?: boolean;
  episodeRequest?: number;
}) {
  const history = useLayoutHistory();
  const { layout } = history;
  const [selectedLayer, setSelectedLayer] = useState<LayerId | null>(null);
  const [snap, setSnap] = useState(true);
  const [episodes, setEpisodes] = useState<PodcastEpisode[]>([]);
  const [selected, setSelected] = useState("");
  const [source, setSource] = useState<Source | null>(null);
  const [cues, setCues] = useState<Cue[]>([]);
  const [tab, setTab] = useState<InspectorTab>("audio");
  const [selectedCue, setSelectedCue] = useState(0);
  const [background, setBackground] = useState("#082b27");
  const [accent, setAccent] = useState("#a78bfa");
  const [captionColor, setCaptionColor] = useState("#ffffff");
  const [animation, setAnimation] = useState("wave");
  const [images, setImages] = useState({
    left: "preset-left",
    right: "preset-right",
  });
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [job, setJob] = useState("");
  const [url, setUrl] = useState("");
  const [renderedFormat, setRenderedFormat] =
    useState<VideoFormat>("landscape");
  const pendingFormat = useRef<VideoFormat>("landscape");
  const [renderKind, setRenderKind] = useState("Preview");
  const [showResult, setShowResult] = useState(false);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [deleted, setDeleted] = useState<{ cue: Cue; index: number } | null>(
    null,
  );
  const audio = useRef<HTMLAudioElement>(null);
  const renderVideo = useRef<HTMLVideoElement>(null);
  const handledEpisodeRequest = useRef(episodeRequest);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/podcasts", { signal: controller.signal })
      .then(readResponse)
      .then((all: PodcastEpisode[]) => {
        const ready = all.filter((episode) => episode.status === "completed");
        setEpisodes(ready);
        if (ready.length)
          setSelected(
            activeEpisode?.status === "completed"
              ? activeEpisode.id
              : ready[0].id,
          );
      })
      .catch((reason) => {
        if (reason.name !== "AbortError")
          setError("Could not load episodes. Reload the page to try again.");
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    setBusy("Loading episode");
    setError("");
    fetch(`/api/video/episodes/${selected}`, { signal: controller.signal })
      .then(readResponse)
      .then((value: Source) => {
        setSource(value);
        setCues(
          value.cues.map((cue) => ({
            start_time: cue.start_time,
            end_time: cue.end_time,
            text: cue.text,
            speaker: cue.speaker,
          })),
        );
        setTime(0);
        setDuration(0);
        setSelectedCue(0);
        setUrl("");
        setShowResult(false);
        setDirty(false);
        setDeleted(null);
        setMessage("");
      })
      .catch((reason) => {
        if (reason.name !== "AbortError") {
          setError(reason.message);
          setSource(null);
          setCues([]);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setBusy("");
      });
    return () => controller.abort();
  }, [selected]);

  useEffect(() => {
    if (!active) {
      audio.current?.pause();
      renderVideo.current?.pause();
    }
  }, [active]);

  useEffect(() => {
    if (!active || busy || episodeRequest === handledEpisodeRequest.current)
      return;
    handledEpisodeRequest.current = episodeRequest;
    if (
      source &&
      activeEpisode?.status === "completed" &&
      selected !== activeEpisode.id &&
      mayReplaceCaptions()
    )
      setSelected(activeEpisode.id);
  }, [episodeRequest, active, busy]);

  useEffect(() => {
    if (!job) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const controller = new AbortController();
    async function poll() {
      try {
        const response = await fetch(`/api/video/jobs/${job}`, {
          signal: controller.signal,
        });
        if (response.status === 404) {
          if (!cancelled) {
            setError(
              "This render is no longer available. The server may have restarted. Start a new preview.",
            );
            setBusy("");
            setJob("");
          }
          return;
        }
        const result = await readResponse(response);
        if (cancelled) return;
        setError("");
        if (result.status === "failed") {
          setError(
            "Video export failed. Please try again. " + (result.error || ""),
          );
          setBusy("");
          setJob("");
        } else if (result.status === "completed") {
          setUrl(result.url);
          setMessage(`${renderKind} ready`);
          setBusy("");
          setJob("");
          setRenderedFormat(pendingFormat.current);
          setShowResult(true);
          audio.current?.pause();
        } else timer = setTimeout(poll, 1500);
      } catch (reason) {
        if (!cancelled) {
          setError("Could not check render progress. Retrying…");
          timer = setTimeout(poll, 4000);
        }
      }
    }
    void poll();
    return () => {
      cancelled = true;
      controller.abort();
      clearTimeout(timer);
    };
  }, [job, renderKind]);

  async function perform(label: string, action: () => Promise<void>) {
    setBusy(label);
    setError("");
    setMessage("");
    try {
      await action();
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Something went wrong. Please try again.",
      );
    } finally {
      setBusy("");
    }
  }
  function mayReplaceCaptions() {
    return (
      !dirty ||
      window.confirm("Replace your edited captions with the new source?")
    );
  }
  function changeEpisode(id: string) {
    if (mayReplaceCaptions()) setSelected(id);
  }
  async function uploadAudio(file: File) {
    if (!mayReplaceCaptions()) return;
    await perform("Uploading audio", async () => {
      const form = new FormData();
      form.append("audio", file);
      const value = await fetch("/api/video/upload", {
        method: "POST",
        body: form,
      }).then(readResponse);
      setSelected("");
      setSource({ ...value, title: file.name });
      setCues([]);
      setTime(0);
      setDuration(value.duration || 0);
      setUrl("");
      setShowResult(false);
      setDirty(false);
      setDeleted(null);
      setSelectedCue(0);
      setMessage(
        "Audio added. Import subtitles or generate captions to continue.",
      );
    });
  }
  async function uploadImage(
    file: File,
    side: "left" | "right" | "background",
  ) {
    await perform("Uploading image", async () => {
      const form = new FormData();
      form.append("image", file);
      const value = await fetch("/api/video/image", {
        method: "POST",
        body: form,
      }).then(readResponse);
      if (side === "background")
        changeLayout({ ...layout, background_image: value.image_id });
      else setImages((previous) => ({ ...previous, [side]: value.image_id }));
    });
  }
  async function transcribe() {
    if (!source || !mayReplaceCaptions()) return;
    await perform("Generating captions on your PC", async () => {
      const value = await fetch(`/api/video/transcribe/${source.source_id}`, {
        method: "POST",
      }).then(readResponse);
      setCues(value.cues);
      setSelectedCue(0);
      setDirty(false);
      setDeleted(null);
      setTab("captions");
      setMessage("Captions generated. Review the text and assign each host.");
    });
  }
  async function importSrt(file: File) {
    if (!mayReplaceCaptions()) return;
    await perform("Importing captions", async () => {
      const blocks = (await file.text())
        .replace(/\r/g, "")
        .trim()
        .split(/\n\s*\n/);
      const parsed = blocks.flatMap((block) => {
        const lines = block.split("\n");
        const index = lines.findIndex((line) => line.includes("-->"));
        if (index < 0) return [];
        const match = lines[index].match(
          /(\d+):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d+):(\d{2}):(\d{2})[,.](\d{3})/,
        );
        if (!match) return [];
        const start_time =
          +match[1] * 3600 + +match[2] * 60 + +match[3] + +match[4] / 1000;
        const end_time =
          +match[5] * 3600 + +match[6] * 60 + +match[7] + +match[8] / 1000;
        const text = lines
          .slice(index + 1)
          .join("\n")
          .trim();
        return text && end_time > start_time
          ? [{ start_time, end_time, text, speaker: "HOST 1" }]
          : [];
      });
      if (!parsed.length)
        throw new Error(
          "No valid captions found. Choose an SRT file with timestamps.",
        );
      setCues(parsed);
      setSelectedCue(0);
      setDirty(true);
      setDeleted(null);
      setTab("captions");
      setMessage(
        `Imported ${parsed.length} captions. Assign each caption to a host.`,
      );
    });
  }
  function seek(value: number) {
    if (audio.current) audio.current.currentTime = value;
    setTime(value);
  }
  function chooseCue(index: number) {
    setShowResult(false);
    setSelectedCue(index);
    seek(cues[index].start_time);
  }
  function updateCue(change: Partial<Cue>) {
    setShowResult(false);
    setCues((previous) =>
      previous.map((cue, index) =>
        index === selectedCue ? { ...cue, ...change } : cue,
      ),
    );
    setDirty(true);
  }
  function addCue() {
    const start =
      Math.round(Math.min(time, Math.max(0, duration - 0.1)) * 100) / 100;
    const next = [
      ...cues,
      {
        start_time: start,
        end_time: Math.min(duration || start + 3, start + 3),
        text: "New caption",
        speaker: "HOST 1",
      },
    ];
    setCues(next);
    setSelectedCue(next.length - 1);
    setDirty(true);
  }
  function deleteCue() {
    setDeleted({ cue: cues[selectedCue], index: selectedCue });
    setCues(cues.filter((_, index) => index !== selectedCue));
    setSelectedCue(Math.max(0, selectedCue - 1));
    setDirty(true);
  }
  function undoDelete() {
    if (!deleted) return;
    const next = [...cues];
    next.splice(deleted.index, 0, deleted.cue);
    setCues(next);
    setSelectedCue(deleted.index);
    setDeleted(null);
  }
  const invalid = cues.findIndex(
    (cue) =>
      !cue.text.trim() ||
      cue.text.length > 800 ||
      !Number.isFinite(cue.start_time) ||
      !Number.isFinite(cue.end_time) ||
      cue.start_time < 0 ||
      cue.end_time <= cue.start_time,
  );
  async function render(preview: boolean) {
    if (!source || busy || invalid >= 0) return;
    audio.current?.pause();
    setBusy("Rendering video");
    setError("");
    setMessage("");
    pendingFormat.current = layout.format;
    setRenderKind(preview ? "Preview" : "Full episode");
    setShowResult(false);
    try {
      const result = await fetch("/api/video/render", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          source_id: source.source_id,
          title: source.title,
          cues,
          background: background.slice(1),
          accent: accent.slice(1),
          caption_color: captionColor.slice(1),
          animation,
          left_image: images.left || null,
          right_image: images.right || null,
          preview,
          layout,
        }),
      }).then(readResponse);
      setJob(result.job_id);
    } catch (reason) {
      setError(
        reason instanceof Error ? reason.message : "Could not start rendering.",
      );
      setBusy("");
    }
  }
  function changeLayout(value: Layout) {
    setShowResult(false);
    history.commit(value);
  }
  function selectLayer(id: LayerId | null) {
    setSelectedLayer(id);
    if (id) setTab("design");
  }
  useEffect(() => {
    if (tab === "design" && selectedLayer)
      document
        .querySelector(".video-inspector .inspector-content")
        ?.scrollTo({ top: 0 });
  }, [selectedLayer, tab]);
  function saveDesign() {
    try {
      localStorage.setItem(
        "podx-video-design-v1",
        JSON.stringify({
          layout,
          images,
          background,
          accent,
          captionColor,
          animation,
        }),
      );
      setMessage(
        "Design saved on this browser. It will load when you reopen Video Studio.",
      );
    } catch {
      setError(
        "Could not save this design. Browser storage may be full or disabled.",
      );
    }
  }
  function loadDesign(silent = false) {
    try {
      const raw = localStorage.getItem("podx-video-design-v1");
      if (!raw) {
        if (!silent)
          setMessage(
            "No saved design yet. Arrange the layers, then choose Save design.",
          );
        return;
      }
      const saved = JSON.parse(raw);
      const imageId = /^(?:[a-f0-9]{32}|preset-left|preset-right)$/;
      if (
        !validLayout(saved.layout) ||
        ![saved.background, saved.accent, saved.captionColor].every((value) =>
          /^#[a-f0-9]{6}$/i.test(value),
        ) ||
        ![saved.images?.left, saved.images?.right].every(
          (value) => typeof value === "string" && imageId.test(value),
        ) ||
        !["wave", "spectrum", "none"].includes(saved.animation)
      )
        throw new Error("invalid");
      changeLayout(saved.layout);
      setImages(saved.images);
      setBackground(saved.background);
      setAccent(saved.accent);
      setCaptionColor(saved.captionColor);
      setAnimation(saved.animation);
      if (!silent)
        setMessage(
          "Saved design loaded. Your audio and captions are unchanged.",
        );
    } catch {
      setError(
        "The saved design could not be loaded. Save a new design to replace it.",
      );
    }
  }
  useEffect(() => {
    loadDesign(true);
  }, []);
  const currentCue = cues.find(
    (cue) => time >= cue.start_time && time < cue.end_time,
  );
  const edited = cues[selectedCue];
  const displayFormat = showResult ? renderedFormat : layout.format;
  const tabs = [
    { id: "audio", label: "Audio", icon: Music2 },
    { id: "design", label: "Design", icon: Palette },
    { id: "captions", label: "Captions", icon: Captions },
  ] as const;
  return (
    <div className="video-page">
      <div className="video-toolbar">
        <div className="page-title">
          <h1>Video Studio</h1>
          <p>
            {source?.title || "Start with an episode or upload your audio."}
          </p>
        </div>
        <div className="export-actions">
          <button
            className="btn btn-secondary"
            disabled={!source || !!busy || invalid >= 0}
            onClick={() => render(true)}
          >
            <Play size={15} />
            Render preview
          </button>
          <button
            className="btn btn-primary"
            disabled={!source || !!busy || invalid >= 0}
            onClick={() => render(false)}
          >
            {busy === "Rendering video" ? (
              <Loader2 size={16} className="spin" />
            ) : (
              <Download size={16} />
            )}
            Export MP4
          </button>
        </div>
      </div>
      {(busy || error || message) && (
        <div
          className={`studio-notice ${error ? "has-error" : ""}`}
          role={error ? "alert" : "status"}
        >
          {error ? (
            <AlertCircle size={17} />
          ) : busy ? (
            <Loader2 size={17} className="spin" />
          ) : (
            <Check size={17} />
          )}
          <span>{error || (busy ? `${busy}…` : message)}</span>
          {!busy && (
            <button
              aria-label="Dismiss message"
              onClick={() => {
                setMessage("");
                setError("");
              }}
            >
              ×
            </button>
          )}
        </div>
      )}
      <div className="video-workspace">
        <section className="preview-workspace" aria-label="Video preview">
          <div className="preview-caption">
            <span>{showResult ? "Rendered video" : "Layout preview"}</span>
            <span>
              {formats[displayFormat].width} × {formats[displayFormat].height} ·
              30 fps
            </span>
          </div>
          {!showResult && (
            <LayoutToolbar
              undo={() => history.undo()}
              redo={() => history.redo()}
              canUndo={history.canUndo}
              canRedo={history.canRedo}
              snap={snap}
              setSnap={setSnap}
              save={saveDesign}
              load={() => loadDesign()}
              disabled={!!busy}
            />
          )}
          <div
            className="preview-stage"
            style={
              {
                "--video-ratio":
                  formats[displayFormat].width / formats[displayFormat].height,
              } as React.CSSProperties
            }
          >
            {showResult && url && (
              <video
                ref={renderVideo}
                controls
                src={url}
                className="rendered-video"
                onPlay={() => audio.current?.pause()}
              />
            )}
            <div hidden={showResult && !!url}>
              <LayoutCanvas
                layout={layout}
                selected={selectedLayer}
                onSelect={selectLayer}
                onChange={changeLayout}
                onBegin={history.begin}
                onUpdate={history.update}
                disabled={!!busy}
                snap={snap}
                background={background}
                color={captionColor}
                accent={accent}
                images={images}
                caption={currentCue?.text || ""}
                speaker={currentCue?.speaker}
                visualizer={
                  <Visualizer
                    audio={audio}
                    playing={playing}
                    color={accent}
                    mode={animation}
                  />
                }
              />
            </div>
          </div>
          <audio
            ref={audio}
            src={source?.audio_url}
            onTimeUpdate={(event) => setTime(event.currentTarget.currentTime)}
            onLoadedMetadata={(event) =>
              setDuration(event.currentTarget.duration)
            }
            onPlay={() => setPlaying(true)}
            onPause={() => setPlaying(false)}
            onEnded={() => setPlaying(false)}
            onError={() =>
              source &&
              setError(
                "This audio could not be loaded. Choose the source again.",
              )
            }
          />
          {!showResult && (
            <div className="video-transport">
              <button
                className="icon-button"
                disabled={!source}
                title="Back 10 seconds"
                aria-label="Back 10 seconds"
                onClick={() => seek(Math.max(0, time - 10))}
              >
                <SkipBack size={18} />
              </button>
              <button
                className="transport-play"
                disabled={!source}
                aria-label={
                  playing ? "Pause preview audio" : "Play preview audio"
                }
                onClick={() => {
                  setShowResult(false);
                  if (playing) audio.current?.pause();
                  else
                    void audio.current
                      ?.play()
                      .catch(() =>
                        setError("Audio playback could not start. Try again."),
                      );
                }}
              >
                {playing ? <Pause size={18} /> : <Play size={18} />}
              </button>
              <span className="timecode">{formatTime(time)}</span>
              <input
                type="range"
                aria-label="Preview audio position"
                min="0"
                max={duration || 1}
                step="0.01"
                value={Math.min(time, duration || 1)}
                disabled={!source}
                onChange={(event) => seek(+event.target.value)}
              />
              <span className="timecode">{formatTime(duration)}</span>
            </div>
          )}
          <div className="preview-footer">
            <span>
              {cues.length} captions{dirty ? " · Edited" : ""}
            </span>
            {url ? (
              <div>
                <button
                  className="text-button"
                  onClick={() => {
                    audio.current?.pause();
                    setShowResult(!showResult);
                  }}
                >
                  {showResult ? "Back to editing" : "Watch last render"}
                </button>
                <a href={url} download className="text-button">
                  <Download size={14} />
                  Download
                </a>
              </div>
            ) : (
              <span>Preview renders up to 12 seconds</span>
            )}
          </div>
          <p className="preview-help">
            {showResult
              ? "Review the rendered video before downloading."
              : "Drag a layer to move it; use its corners to resize. Arrow keys nudge; Shift moves 10 px. Hold Alt to bypass snapping."}
          </p>
        </section>
        <aside className="video-inspector">
          <div
            className="inspector-tabs"
            role="tablist"
            aria-label="Video controls"
          >
            {tabs.map(({ id, label, icon: Icon }) => (
              <button
                role="tab"
                id={`tab-${id}`}
                aria-selected={tab === id}
                aria-controls={`panel-${id}`}
                tabIndex={tab === id ? 0 : -1}
                key={id}
                onClick={() => {
                  setTab(id);
                  setShowResult(false);
                }}
                onKeyDown={(event) => {
                  if (
                    !["ArrowLeft", "ArrowRight", "Home", "End"].includes(
                      event.key,
                    )
                  )
                    return;
                  event.preventDefault();
                  const index = tabs.findIndex((item) => item.id === tab);
                  const next =
                    event.key === "Home"
                      ? 0
                      : event.key === "End"
                        ? 2
                        : (index + (event.key === "ArrowRight" ? 1 : 2)) % 3;
                  setTab(tabs[next].id);
                  setShowResult(false);
                  document.getElementById(`tab-${tabs[next].id}`)?.focus();
                }}
              >
                <Icon size={16} />
                {label}
              </button>
            ))}
          </div>
          <div
            className="inspector-content"
            role="tabpanel"
            id={`panel-${tab}`}
            aria-labelledby={`tab-${tab}`}
          >
            {tab === "audio" && (
              <>
                <section className="inspector-section">
                  <h2>Episode audio</h2>
                  <label className="field-label" htmlFor="video-episode">
                    Choose a completed episode
                  </label>
                  <select
                    id="video-episode"
                    className="field"
                    value={selected}
                    disabled={!!busy}
                    onChange={(event) => changeEpisode(event.target.value)}
                  >
                    <option value="" disabled>
                      Choose an episode
                    </option>
                    {episodes.map((episode) => (
                      <option key={episode.id} value={episode.id}>
                        {episode.title}
                      </option>
                    ))}
                  </select>
                  <div className="upload-zone">
                    <Music2 size={24} />
                    <strong>Bring your own audio</strong>
                    <span>MP3, WAV, M4A or FLAC · up to 500 MB</span>
                    <FileButton
                      label="Upload audio"
                      accept=".mp3,.wav,.m4a,.flac"
                      disabled={!!busy}
                      onFile={uploadAudio}
                    />
                  </div>
                  {source && (
                    <div className="source-summary">
                      <Check size={16} />
                      <span>{source.title}</span>
                    </div>
                  )}
                </section>
                <section className="inspector-section">
                  <h2>Subtitles</h2>
                  <p className="muted">
                    Episode captions load automatically. For uploaded audio,
                    import an SRT or generate captions locally.
                  </p>
                  <div className="button-stack">
                    <FileButton
                      label="Import SRT"
                      accept=".srt"
                      disabled={!source || !!busy}
                      onFile={importSrt}
                      icon={<Captions size={16} />}
                    />
                    <button
                      className="btn btn-secondary"
                      disabled={!source || !!busy}
                      onClick={transcribe}
                    >
                      Generate captions
                    </button>
                  </div>
                  <button
                    className="text-button"
                    onClick={() => setTab("captions")}
                  >
                    Review {cues.length} captions
                  </button>
                </section>
              </>
            )}
            {tab === "design" && (
              <fieldset disabled={!!busy}>
                <LayoutInspector
                  layout={layout}
                  selected={selectedLayer}
                  onSelect={selectLayer}
                  onChange={changeLayout}
                  uploadBackground={(file) => uploadImage(file, "background")}
                />
                <section className="inspector-section">
                  <h2>Host images</h2>
                  <p className="muted">
                    Select a photo layer to adjust its crop, size, and position.
                  </p>
                  {(["left", "right"] as const).map((side, index) => (
                    <div className="host-image-control" key={side}>
                      <div className="host-thumb">
                        {images[side] ? (
                          <img
                            src={`/api/video/image/${images[side]}`}
                            alt=""
                          />
                        ) : (
                          <ImagePlus size={22} />
                        )}
                      </div>
                      <div>
                        <strong>
                          Host {index + 1} · {side}
                        </strong>
                        <FileButton
                          label="Change image"
                          accept=".png,.jpg,.jpeg,.webp"
                          onFile={(file) => uploadImage(file, side)}
                          icon={<ImagePlus size={14} />}
                        />
                        <button
                          className="text-button"
                          onClick={() =>
                            setImages((previous) => ({
                              ...previous,
                              [side]: `preset-${side}`,
                            }))
                          }
                        >
                          Use default avatar
                        </button>
                      </div>
                    </div>
                  ))}
                </section>
                <section className="inspector-section">
                  <h2>Colors</h2>
                  <div className="theme-presets">
                    {[
                      { name: "Forest", bg: "#082b27", accent: "#a78bfa" },
                      { name: "Midnight", bg: "#141d32", accent: "#7dd3fc" },
                      { name: "Plum", bg: "#302036", accent: "#f9a8d4" },
                    ].map((theme) => (
                      <button
                        key={theme.name}
                        title={theme.name}
                        aria-label={`${theme.name} colors`}
                        className={background === theme.bg ? "selected" : ""}
                        style={{ background: theme.bg }}
                        onClick={() => {
                          setBackground(theme.bg);
                          setAccent(theme.accent);
                          setCaptionColor("#ffffff");
                        }}
                      >
                        <span style={{ background: theme.accent }} />
                        {theme.name}
                      </button>
                    ))}
                  </div>
                  {[
                    {
                      name: "Background",
                      value: background,
                      change: setBackground,
                    },
                    {
                      name: "Speaker & visualizer",
                      value: accent,
                      change: setAccent,
                    },
                    {
                      name: "Caption text",
                      value: captionColor,
                      change: setCaptionColor,
                    },
                  ].map((color) => (
                    <label className="color-field" key={color.name}>
                      <span>{color.name}</span>
                      <code>{color.value.toUpperCase()}</code>
                      <input
                        type="color"
                        aria-label={color.name}
                        value={color.value}
                        onChange={(event) => color.change(event.target.value)}
                      />
                    </label>
                  ))}
                </section>
                <section className="inspector-section">
                  <h2>Audio animation</h2>
                  <select
                    className="field"
                    aria-label="Audio animation"
                    value={animation}
                    onChange={(event) => setAnimation(event.target.value)}
                  >
                    <option value="wave">Waveform</option>
                    <option value="spectrum">Spectrum</option>
                    <option value="none">None</option>
                  </select>
                  <p className="muted">
                    The visualizer follows the audio. Render a short preview to
                    check the final appearance.
                  </p>
                </section>
              </fieldset>
            )}
            {tab === "captions" && (
              <>
                <div className="caption-tools">
                  <strong>{cues.length} captions</strong>
                  <button
                    className="btn btn-quiet"
                    disabled={!source || !!busy}
                    onClick={addCue}
                  >
                    <Plus size={15} />
                    Add
                  </button>
                </div>
                {invalid >= 0 && (
                  <p role="alert" className="error-text">
                    Caption {invalid + 1} needs text and a valid start/end time.
                  </p>
                )}
                {deleted && (
                  <div className="undo-bar">
                    Caption removed <button onClick={undoDelete}>Undo</button>
                  </div>
                )}
                {edited ? (
                  <fieldset className="caption-editor" disabled={!!busy}>
                    <div className="section-heading">
                      <strong>Caption {selectedCue + 1}</strong>
                      <button
                        className="icon-button"
                        aria-label="Delete selected caption"
                        onClick={deleteCue}
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                    <label className="field-label" htmlFor="caption-speaker">
                      Speaker
                    </label>
                    <select
                      id="caption-speaker"
                      className="field"
                      value={edited.speaker}
                      onChange={(event) =>
                        updateCue({ speaker: event.target.value })
                      }
                    >
                      {!["HOST 1", "HOST 2"].includes(edited.speaker) && (
                        <option value={edited.speaker}>
                          {edited.speaker} (assign a host)
                        </option>
                      )}
                      <option value="HOST 1">
                        Host 1 ·{" "}
                        {layout.elements.left_name.text || "First voice"}
                      </option>
                      <option value="HOST 2">
                        Host 2 ·{" "}
                        {layout.elements.right_name.text || "Second voice"}
                      </option>
                    </select>
                    <div className="caption-timing">
                      <label>
                        Start (seconds)
                        <input
                          className="field"
                          type="number"
                          step="0.01"
                          min="0"
                          value={edited.start_time}
                          onChange={(event) =>
                            updateCue({
                              start_time: Number(event.target.value),
                            })
                          }
                        />
                      </label>
                      <label>
                        End (seconds)
                        <input
                          className="field"
                          type="number"
                          step="0.01"
                          min="0"
                          value={edited.end_time}
                          onChange={(event) =>
                            updateCue({ end_time: Number(event.target.value) })
                          }
                        />
                      </label>
                    </div>
                    <label className="field-label" htmlFor="caption-text">
                      Caption text
                    </label>
                    <textarea
                      id="caption-text"
                      className="field"
                      rows={4}
                      maxLength={800}
                      value={edited.text}
                      onChange={(event) =>
                        updateCue({ text: event.target.value })
                      }
                    />
                    <button
                      className="text-button"
                      onClick={() => {
                        setShowResult(false);
                        renderVideo.current?.pause();
                        seek(edited.start_time);
                        void audio.current
                          ?.play()
                          .catch(() => setError("Playback failed. Try again."));
                      }}
                    >
                      <Play size={14} />
                      Listen from here
                    </button>
                  </fieldset>
                ) : (
                  <div className="caption-empty">
                    <Captions size={28} />
                    <strong>No captions yet</strong>
                    <p>
                      Import subtitles from the Audio tab or add your first
                      caption.
                    </p>
                  </div>
                )}
                <div className="caption-list" aria-label="Caption timeline">
                  {cues.map((cue, index) => (
                    <button
                      key={index}
                      disabled={!!busy}
                      className={`caption-item ${selectedCue === index ? "selected" : ""}`}
                      aria-pressed={selectedCue === index}
                      onClick={() => chooseCue(index)}
                    >
                      <span className="cue-number">{index + 1}</span>
                      <div>
                        <div className="cue-meta">
                          <span>
                            {formatTime(cue.start_time)}–
                            {formatTime(cue.end_time)}
                          </span>
                          <span>{cue.speaker}</span>
                        </div>
                        <p>{cue.text}</p>
                      </div>
                    </button>
                  ))}
                </div>
              </>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}
