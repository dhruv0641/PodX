import React, { useEffect, useRef, useState } from 'react';
import { PodcastEpisode } from '../types';

type Cue = { start_time: number; end_time: number; text: string; speaker: string };
type Source = { source_id: string; audio_url: string; title: string; cues: Cue[] };

export function VideoStudioView({ activeEpisode }: { activeEpisode: PodcastEpisode | null }) {
  const [episodes, setEpisodes] = useState<PodcastEpisode[]>([]);
  const [selected, setSelected] = useState('');
  const [source, setSource] = useState<Source | null>(null);
  const [cues, setCues] = useState<Cue[]>([]);
  const [background, setBackground] = useState('#082b27');
  const [accent, setAccent] = useState('#a78bfa');
  const [captionColor, setCaptionColor] = useState('#ffffff');
  const [animation, setAnimation] = useState('wave');
  const [images, setImages] = useState<{ left?: string; right?: string }>({});
  const [job, setJob] = useState('');
  const [status, setStatus] = useState('');
  const [url, setUrl] = useState('');
  const [time, setTime] = useState(0);
  const audio = useRef<HTMLAudioElement>(null);

  useEffect(() => {
    fetch('/api/podcasts').then(r => r.json()).then((all: PodcastEpisode[]) => {
      const ready = all.filter(e => e.status === 'completed');
      setEpisodes(ready);
      if (!selected && ready.length) setSelected(activeEpisode?.status === 'completed' ? activeEpisode.id : ready[0].id);
    }).catch(() => setStatus('Could not load episodes'));
  }, []);

  useEffect(() => {
    if (!selected) return;
    fetch(`/api/video/episodes/${selected}`).then(r => r.json()).then((value: Source) => {
      setSource(value);
      setCues(value.cues.map(c => ({ start_time: c.start_time, end_time: c.end_time, text: c.text, speaker: c.speaker })));
      setUrl('');
    }).catch(() => setStatus('Could not open episode'));
  }, [selected]);

  useEffect(() => {
    if (!job || status !== 'rendering') return;
    const timer = window.setInterval(async () => {
      const result = await fetch(`/api/video/jobs/${job}`).then(r => r.json());
      setStatus(result.status === 'failed' ? result.error : result.status);
      if (result.url) setUrl(result.url);
    }, 1500);
    return () => window.clearInterval(timer);
  }, [job, status]);

  async function uploadAudio(file: File) {
    const form = new FormData(); form.append('audio', file);
    setStatus('Uploading audio');
    const response = await fetch('/api/video/upload', { method: 'POST', body: form });
    if (!response.ok) { setStatus((await response.json()).detail); return; }
    const value = await response.json();
    setSelected(''); setSource({ ...value, title: file.name }); setCues([]); setStatus('Audio ready. Generate captions or add them yourself.');
  }

  async function uploadImage(file: File, side: 'left' | 'right') {
    const form = new FormData(); form.append('image', file);
    const response = await fetch('/api/video/image', { method: 'POST', body: form });
    if (!response.ok) { setStatus((await response.json()).detail); return; }
    const value = await response.json();
    setImages(previous => ({ ...previous, [side]: value.image_id }));
  }

  async function transcribe() {
    if (!source) return;
    setStatus('Generating captions locally. This can take a few minutes.');
    let response: Response;
    try { response = await fetch(`/api/video/transcribe/${source.source_id}`, { method: 'POST' }); }
    catch { setStatus('Local transcription failed. Import an SRT or add captions manually.'); return; }
    if (!response.ok) { setStatus((await response.json()).detail || 'Caption generation failed'); return; }
    setCues((await response.json()).cues); setStatus('Captions ready for review');
  }

  async function importSrt(file: File) {
    const blocks = (await file.text()).replace(/\r/g, '').trim().split(/\n\s*\n/);
    const parsed = blocks.flatMap(block => {
      const lines = block.split('\n');
      const timeLine = lines.findIndex(line => line.includes('-->'));
      if (timeLine < 0) return [];
      const times = lines[timeLine].split('-->').map(value => value.trim());
      const seconds = (value: string) => { const parts = value.replace(',', '.').split(':').map(Number); return parts[0] * 3600 + parts[1] * 60 + parts[2]; };
      const start_time = seconds(times[0]), end_time = seconds(times[1]);
      const text = lines.slice(timeLine + 1).join(' ').trim();
      return text && Number.isFinite(start_time) && end_time > start_time ? [{ start_time, end_time, text, speaker: 'HOST 1' }] : [];
    });
    setCues(parsed); setStatus(`Imported ${parsed.length} captions. Review speaker assignments.`);
  }

  async function render(preview: boolean) {
    if (!source) return;
    setStatus('rendering'); setUrl('');
    const response = await fetch('/api/video/render', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
      source_id: source.source_id, title: source.title, cues, background: background.slice(1), accent: accent.slice(1),
      caption_color: captionColor.slice(1), animation, left_image: images.left, right_image: images.right, preview,
    }) });
    if (!response.ok) { setStatus((await response.json()).detail || 'Render failed'); return; }
    setJob((await response.json()).job_id);
  }

  const currentCue = cues.find(c => time >= c.start_time && time < c.end_time);
  const input = 'w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white';
  return <div className="h-full overflow-y-auto p-6 lg:p-8"><div className="mx-auto max-w-7xl space-y-6">
    <div><h1 className="text-2xl font-bold">Video Studio</h1><p className="text-sm text-slate-400 mt-1">Turn a podcast or uploaded audio into a captioned video.</p></div>
    <div className="grid gap-6 xl:grid-cols-[360px_1fr]">
      <div className="space-y-5">
        <section className="rounded-2xl border border-slate-800 bg-charcoal-900 p-5 space-y-3"><h2 className="font-semibold">Audio</h2>
          <select aria-label="Choose episode" className={input} value={selected} onChange={e => setSelected(e.target.value)}><option value="">Choose an episode</option>{episodes.map(e => <option key={e.id} value={e.id}>{e.title}</option>)}</select>
          <label className="block text-sm text-slate-300">Or upload MP3, WAV, M4A or FLAC<input aria-label="Upload audio" type="file" accept="audio/*" className="mt-2 block w-full text-xs" onChange={e => e.target.files?.[0] && uploadAudio(e.target.files[0])} /></label>
          {source && <><audio ref={audio} controls src={source.audio_url} onTimeUpdate={e => setTime(e.currentTarget.currentTime)} className="w-full" />
            <button onClick={transcribe} className="text-sm text-cyan-300">Generate captions from audio</button><label className="block text-xs text-slate-300">Or import SRT<input aria-label="Import SRT" type="file" accept=".srt" className="mt-2 block w-full" onChange={e => e.target.files?.[0] && importSrt(e.target.files[0])} /></label></>}
        </section>
        <section className="rounded-2xl border border-slate-800 bg-charcoal-900 p-5 space-y-4"><h2 className="font-semibold">Host images</h2>
          {(['left', 'right'] as const).map(side => <label key={side} className="block text-sm text-slate-300">{side === 'left' ? 'Left host' : 'Right host'}<input aria-label={`${side} host image`} type="file" accept="image/png,image/jpeg,image/webp" className="mt-2 block w-full text-xs" onChange={e => e.target.files?.[0] && uploadImage(e.target.files[0], side)} /></label>)}
          <div className="flex gap-2">{(['left', 'right'] as const).map(side => <button key={side} onClick={() => setImages(previous => ({ ...previous, [side]: `preset-${side}` }))} className="rounded-lg border border-slate-600 px-3 py-2 text-xs">Use {side} avatar</button>)}</div>
        </section>
        <section className="rounded-2xl border border-slate-800 bg-charcoal-900 p-5 space-y-4"><h2 className="font-semibold">Look and motion</h2>
          {[['Background', background, setBackground], ['Visualizer', accent, setAccent], ['Captions', captionColor, setCaptionColor]].map(([label, value, setter]) => <label className="flex items-center justify-between text-sm" key={label as string}>{label as string}<input aria-label={`${label} color`} type="color" value={value as string} onChange={e => (setter as React.Dispatch<React.SetStateAction<string>>)(e.target.value)} /></label>)}
          <select aria-label="Animation" value={animation} onChange={e => setAnimation(e.target.value)} className={input}><option value="wave">Waveform</option><option value="spectrum">Spectrum</option><option value="none">Still</option></select>
        </section>
      </div>
      <div className="space-y-5 min-w-0">
        <div className="relative aspect-video rounded-2xl overflow-hidden border border-slate-700" style={{ backgroundColor: background }}>
          <div className="absolute top-[14%] left-[7%] w-[28%] aspect-square rounded-xl border-2 flex items-center justify-center text-slate-300" style={{ borderColor: currentCue?.speaker === 'HOST 1' ? accent : '#64748b', boxShadow: currentCue?.speaker === 'HOST 1' ? `0 0 24px ${accent}` : '' }}>{images.left ? <img className="w-full h-full object-cover rounded-xl" src={`/api/video/image/${images.left}`} /> : 'HOST 1'}</div>
          <div className="absolute top-[14%] right-[7%] w-[28%] aspect-square rounded-xl border-2 flex items-center justify-center text-slate-300" style={{ borderColor: currentCue?.speaker === 'HOST 2' ? accent : '#64748b', boxShadow: currentCue?.speaker === 'HOST 2' ? `0 0 24px ${accent}` : '' }}>{images.right ? <img className="w-full h-full object-cover rounded-xl" src={`/api/video/image/${images.right}`} /> : 'HOST 2'}</div>
          <div className="absolute top-[48%] left-[38%] right-[38%] text-center text-xs uppercase tracking-widest" style={{ color: accent }}>{animation === 'none' ? '' : animation === 'wave' ? '▂▃▅▇▅▃▂▃▅' : '▁▃▆█▆▃▁'}</div>
          <div className="absolute bottom-[7%] left-[8%] right-[8%] text-center text-xl lg:text-3xl font-bold leading-tight" style={{ color: captionColor, textShadow: '0 2px 8px #000' }}>{currentCue?.text || source?.title || 'Your podcast video'}</div>
        </div>
        <div className="rounded-2xl border border-slate-800 bg-charcoal-900 p-5"><div className="flex items-center justify-between gap-3 mb-4"><h2 className="font-semibold">Captions · {cues.length}</h2><button onClick={() => setCues([...cues, { start_time: Math.round(time * 10) / 10, end_time: Math.round((time + 3) * 10) / 10, text: 'New caption', speaker: 'HOST 1' }])} className="text-sm text-cyan-300">Add caption</button></div>
          <div className="max-h-72 overflow-y-auto space-y-2">{cues.map((cue, index) => <div key={index} className="grid grid-cols-[75px_75px_100px_1fr_28px] gap-2 items-center"><input aria-label="Start seconds" type="number" step="0.1" className={input} value={cue.start_time} onChange={e => setCues(cues.map((c, i) => i === index ? { ...c, start_time: +e.target.value } : c))} /><input aria-label="End seconds" type="number" step="0.1" className={input} value={cue.end_time} onChange={e => setCues(cues.map((c, i) => i === index ? { ...c, end_time: +e.target.value } : c))} /><select aria-label="Speaker" className={input} value={cue.speaker} onChange={e => setCues(cues.map((c, i) => i === index ? { ...c, speaker: e.target.value } : c))}><option>HOST 1</option><option>HOST 2</option></select><input aria-label="Caption text" className={input} value={cue.text} onChange={e => setCues(cues.map((c, i) => i === index ? { ...c, text: e.target.value } : c))} onFocus={() => { if (audio.current) audio.current.currentTime = cue.start_time; }} /><button aria-label="Delete caption" onClick={() => setCues(cues.filter((_, i) => i !== index))} className="text-slate-400">×</button></div>)}</div>
        </div>
        <div className="flex flex-wrap items-center gap-3"><button disabled={!source || status === 'rendering'} onClick={() => render(true)} className="rounded-lg border border-purple-500 px-5 py-2 text-sm disabled:opacity-40">Preview 12 seconds</button><button disabled={!source || status === 'rendering'} onClick={() => render(false)} className="rounded-lg bg-purple-600 px-5 py-2 text-sm font-semibold disabled:opacity-40">Export full MP4</button><span className="text-sm text-slate-400">{status}</span></div>
        {url && <div className="space-y-2"><video controls src={url} className="w-full rounded-xl" /><a href={url} download className="inline-block text-cyan-300 text-sm">Download MP4</a></div>}
      </div>
    </div>
  </div></div>;
}
