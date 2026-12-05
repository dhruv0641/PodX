import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle, ArrowRight, Check, CheckCircle2, Clock3, Copy, ExternalLink,
  FileText, Headphones, Loader2, Mic2, Music2, Pause, Play, Radio, Upload
} from 'lucide-react';
import { PodcastEpisode, VoiceProfile } from '../types';
import { ViewTab } from '../components/Sidebar';

interface NewChatViewProps {
  onSelectTab: (tab: ViewTab) => void;
  onPlayEpisode: (ep: PodcastEpisode) => void;
}

type PodcastLanguage = 'English' | 'Hinglish' | 'Hindi';
type HostSide = 'left' | 'right';
interface Assignment {
  script_label: string;
  voice_id: string;
  voice_name: string;
  provider_voice_id: string;
}
interface ScriptPreview {
  title: string;
  assignments: Record<HostSide, Assignment>;
  speaker_mapping: Record<string, string>;
  total_segments: number;
  estimated_duration_sec: number;
  music_cues: number;
  warnings: string[];
}

const exampleScript = (language: PodcastLanguage) => `TITLE: A Better Way to Learn
LANGUAGE: ${language}
MODE: two-host

[INTRO MUSIC - 3 seconds]

HOST 1: [Energetic] ${language === 'English'
  ? 'Welcome back! Today we are sharing a simple way to learn something new every day.'
  : 'Welcome back! आज हम हर दिन कुछ नया सीखने के एक simple तरीके पर बात करेंगे.'}
HOST 2: [Warm] ${language === 'English'
  ? 'That sounds useful. What is the first step?'
  : 'यह बहुत useful है. पहला step क्या है?'}

[PAUSE - 1 second]

HOST 1: [Curious] ${language === 'English'
  ? 'How can we make it a habit without feeling overwhelmed?'
  : 'इसे habit कैसे बनाएँ, बिना overwhelmed महसूस किए?'}
HOST 2: [Thoughtful] ${language === 'English'
  ? 'Start small, stay consistent, and notice what works for you.'
  : 'छोटे से शुरू करें, consistent रहें, और देखें कि आपके लिए क्या काम करता है.'}

[OUTRO MUSIC - 5 seconds]
[END OF EPISODE]`;

function buildChatGptPrompt(language: PodcastLanguage, topic: string, minutes: string): string {
  const languageRule = language === 'English'
    ? 'Write every spoken word in English.'
    : language === 'Hindi'
      ? 'Write Hindi dialogue in Devanagari. Keep only established English brand and technical names in Latin letters.'
      : 'Write Hindi words in Devanagari and English words, brands, and technical terms in Latin letters. Keep this convention throughout.';
  return `Write a complete ${minutes || '10'}-minute YouTube podcast script about ${topic.trim() || '[TOPIC]'} for a general audience. Output only the finished plain-text script ready for PodX.

Use exactly two conversational hosts. HOST 1 is the left male voice; HOST 2 is the right female voice. Give each a consistent personality, natural reactions, follow-up questions, and varied turn lengths. Use a strong opening, useful examples, smooth transitions, a concise recap, and a natural call to action.

Use this exact structure:
TITLE: [Specific episode title]
LANGUAGE: ${language}
MODE: two-host

[INTRO MUSIC - 3 seconds]
HOST 1: [Energetic] [Opening dialogue]
HOST 2: [Warm] [Response]
HOST 1: [Curious] [Follow-up]
HOST 2: [Thoughtful] [Explanation]

[TRANSITION MUSIC - 2 seconds]
[Continue the complete conversation with every turn labelled]

HOST 1: [Warm] [Closing and natural YouTube call to action]
HOST 2: [Warm] [Brief goodbye]
[OUTRO MUSIC - 5 seconds]
[END OF EPISODE]

Rules:
- Label every spoken turn exactly HOST 1: or HOST 2:. Never switch their identities.
- ${languageRule}
- Use delivery tags sparingly: [Energetic], [Curious], [Surprised], [Concerned], [Thoughtful], [Serious], [Warm], or [Playful]. Place a tag at the start of the spoken turn.
- Put pauses and music cues on their own lines. A pause must be at most 10 seconds; a music cue must be at most 30 seconds.
- Spell out numbers and currencies in the language in which they should be spoken.
- Aim for 120–140 spoken words per minute. Keep the conversation useful and avoid filler or repeated points.
- Do not invent facts, statistics, quotes, or sources. Do not write literal laughter or breath directions as if they will create sound effects.
- Do not include Markdown fences, explanations, or any text outside the finished script.`;
}

export const NewChatView: React.FC<NewChatViewProps> = ({ onSelectTab, onPlayEpisode }) => {
  const [language, setLanguage] = useState<PodcastLanguage>('Hinglish');
  const [voices, setVoices] = useState<VoiceProfile[]>([]);
  const [voicesError, setVoicesError] = useState('');
  const [leftVoiceId, setLeftVoiceId] = useState('M10');
  const [rightVoiceId, setRightVoiceId] = useState('F09');
  const [script, setScript] = useState('');
  const [fileName, setFileName] = useState('');
  const [topic, setTopic] = useState('');
  const [minutes, setMinutes] = useState('10');
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState('');
  const [preview, setPreview] = useState<ScriptPreview | null>(null);
  const [previewError, setPreviewError] = useState('');
  const [isPreviewing, setIsPreviewing] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [generationError, setGenerationError] = useState('');
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [jobProgress, setJobProgress] = useState<any>(null);
  const [playingVoiceId, setPlayingVoiceId] = useState<string | null>(null);
  const voiceAudio = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    let alive = true;
    fetch('/api/voices')
      .then(async response => {
        if (!response.ok) throw new Error('Voice library is unavailable');
        return response.json();
      })
      .then((data: VoiceProfile[]) => { if (alive) setVoices(data); })
      .catch(error => { if (alive) setVoicesError(error.message || 'Could not load voices'); });
    return () => { alive = false; voiceAudio.current?.pause(); };
  }, []);

  const voicePrefix = language === 'English' ? 'en' : 'hi';
  const leftVoices = useMemo(() => voices.filter(v => v.gender === 'male'), [voices]);
  const rightVoices = useMemo(() => voices.filter(v => v.gender === 'female'), [voices]);
  useEffect(() => {
    if (leftVoices.length && !leftVoices.some(v => v.id === leftVoiceId)) setLeftVoiceId(leftVoices[0].id);
    if (rightVoices.length && !rightVoices.some(v => v.id === rightVoiceId)) setRightVoiceId(rightVoices[0].id);
  }, [leftVoices, rightVoices, leftVoiceId, rightVoiceId]);

  const leftVoice = voices.find(v => v.id === leftVoiceId);
  const rightVoice = voices.find(v => v.id === rightVoiceId);
  const prompt = useMemo(() => buildChatGptPrompt(language, topic, minutes), [language, topic, minutes]);

  const changeLanguage = (selected: PodcastLanguage) => {
    setLanguage(selected);
    setLeftVoiceId(selected === 'English' ? 'M01' : 'M10');
    setRightVoiceId(selected === 'English' ? 'F01' : 'F09');
  };

  useEffect(() => {
    if (!script.trim() || !leftVoiceId || !rightVoiceId || !leftVoices.length || !rightVoices.length) {
      setPreview(null);
      setPreviewError('');
      return;
    }
    const controller = new AbortController();
    setPreview(null);
    setPreviewError('');
    setIsPreviewing(true);
    const timer = window.setTimeout(async () => {
      try {
        const response = await fetch('/api/chat/preview', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: script, language, left_voice_id: leftVoiceId, right_voice_id: rightVoiceId }),
          signal: controller.signal
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || 'Could not read script');
        setPreview(data);
      } catch (error) {
        if (!controller.signal.aborted) setPreviewError(error instanceof Error ? error.message : 'Could not read script');
      } finally {
        if (!controller.signal.aborted) setIsPreviewing(false);
      }
    }, 450);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [script, language, leftVoiceId, rightVoiceId, leftVoices.length, rightVoices.length]);

  useEffect(() => {
    if (!activeJobId) return;
    const events = new EventSource(`/api/podcasts/${activeJobId}/progress`);
    events.onmessage = async event => {
      try {
        const data = JSON.parse(event.data);
        setJobProgress(data);
        if (data.status === 'completed' || data.status === 'failed') {
          events.close();
          setIsLoading(false);
          if (data.status === 'failed') {
            setGenerationError(data.error_message || 'Podcast generation failed. Review the job in Podcast Studio.');
          } else {
            const response = await fetch(`/api/podcasts/${activeJobId}`);
            const result = await response.json();
            if (result.episode) onPlayEpisode(result.episode);
          }
        }
      } catch { setGenerationError('Could not read generation progress.'); }
    };
    events.onerror = () => { setGenerationError('Progress connection was interrupted. Check Podcast Studio for the job state.'); };
    return () => events.close();
  }, [activeJobId, onPlayEpisode]);

  const copyPrompt = async () => {
    try {
      await navigator.clipboard.writeText(prompt);
      setCopied(true);
      setCopyError('');
      window.setTimeout(() => setCopied(false), 2200);
    } catch { setCopyError('Clipboard access failed. Select and copy the prompt text below.'); }
  };

  const playVoice = async (voiceId: string) => {
    if (playingVoiceId === voiceId) {
      voiceAudio.current?.pause();
      setPlayingVoiceId(null);
      return;
    }
    voiceAudio.current?.pause();
    const audio = new Audio(`/api/voices/${voiceId}/preview`);
    voiceAudio.current = audio;
    audio.onended = () => setPlayingVoiceId(null);
    audio.onerror = () => { setPlayingVoiceId(null); setVoicesError('Voice preview could not play. Check that the local model is installed.'); };
    try { await audio.play(); setPlayingVoiceId(voiceId); }
    catch { setPlayingVoiceId(null); setVoicesError('Voice preview could not play. Check that the local model is installed.'); }
  };

  const uploadScript = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    if (file.size > 1_000_000) { setPreviewError('Script file must be under 1 MB.'); return; }
    const reader = new FileReader();
    reader.onload = () => { setScript(String(reader.result || '')); setFileName(file.name); };
    reader.readAsText(file);
    event.target.value = '';
  };

  const generatePodcast = async () => {
    if (!script.trim() || isLoading) return;
    setGenerationError('');
    setIsLoading(true);
    try {
      const request = { message: script, language, left_voice_id: leftVoiceId, right_voice_id: rightVoiceId };
      const check = await fetch('/api/chat/preview', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(request)
      });
      const checked = await check.json();
      if (!check.ok) throw new Error(checked.detail || 'Script needs a correction before generation');
      setPreview(checked);
      const response = await fetch('/api/chat', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...request, generate: true })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || 'Could not start podcast generation');
      setActiveJobId(result.episode_id);
      setJobProgress({ status: 'queued', stage: 'Preparing episode', progress: 0, rendered_segments: 0, total_segments: checked.total_segments });
    } catch (error) {
      setGenerationError(error instanceof Error ? error.message : 'Could not start podcast generation');
      setIsLoading(false);
    }
  };

  const voiceCard = (side: HostSide, voice: VoiceProfile | undefined, options: VoiceProfile[], selected: string, choose: (id: string) => void) => (
    <div className={`rounded-2xl border p-5 bg-charcoal-900/80 ${side === 'left' ? 'border-purple-500/30' : 'border-cyan-500/30'}`}>
      <div className="flex items-start justify-between gap-3 mb-5">
        <div className="flex items-center gap-3">
          <div className={`w-11 h-11 rounded-xl flex items-center justify-center ${side === 'left' ? 'bg-purple-500/15 text-purple-300' : 'bg-cyan-500/15 text-cyan-300'}`}>
            {side === 'left' ? <Mic2 className="w-5 h-5" /> : <Headphones className="w-5 h-5" />}
          </div>
          <div><div className="text-xs uppercase tracking-[0.16em] text-slate-400">{side} voice · Host {side === 'left' ? '1' : '2'}</div>
            <div className="font-semibold text-slate-100">{side === 'left' ? 'Male host' : 'Female host'}</div></div>
        </div>
        <span className={`rounded-full px-2.5 py-1 text-[11px] font-medium ${side === 'left' ? 'bg-purple-500/10 text-purple-300' : 'bg-cyan-500/10 text-cyan-300'}`}>{options.length} choices</span>
      </div>
      <label htmlFor={`${side}-voice`} className="block text-xs font-medium text-slate-400 mb-2">Choose voice</label>
      <div className="flex gap-2">
        <select id={`${side}-voice`} value={selected} onChange={event => choose(event.target.value)} disabled={!options.length}
          className="min-w-0 flex-1 rounded-xl border border-charcoal-700 bg-charcoal-950 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-purple-500/50 disabled:opacity-50">
          <optgroup label={`Recommended for ${language}`}>
            {options.filter(option => option.language.toLowerCase().startsWith(voicePrefix)).map(option =>
              <option key={option.id} value={option.id}>{option.name} · {option.accent} ({option.id})</option>)}
          </optgroup>
          <optgroup label="Other voices — review pronunciation">
            {options.filter(option => !option.language.toLowerCase().startsWith(voicePrefix)).map(option =>
              <option key={option.id} value={option.id}>{option.name} · {option.accent} ({option.id})</option>)}
          </optgroup>
        </select>
        <button type="button" onClick={() => playVoice(selected)} disabled={!selected}
          aria-label={`${playingVoiceId === selected ? 'Pause' : 'Preview'} ${side} voice`}
          className="rounded-xl border border-charcoal-700 px-3 text-slate-200 hover:border-purple-400/60 hover:bg-charcoal-800 disabled:opacity-40">
          {playingVoiceId === selected ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
        </button>
      </div>
      <p className="mt-3 text-xs leading-relaxed text-slate-400 min-h-[2.5rem]">{voice?.description || 'Select a voice to hear and assign it.'}</p>
      {voice && !voice.language.toLowerCase().startsWith(voicePrefix) &&
        <p className="mt-2 flex items-start gap-1.5 text-xs leading-relaxed text-amber-300"><AlertCircle className="w-3.5 h-3.5 shrink-0" />This voice is tuned for {voice.language}; {language} pronunciation may be inaccurate.</p>}
      <div className="mt-3 pt-3 border-t border-charcoal-800 text-xs text-slate-500">
        Script role: <span className="font-mono text-slate-300">{preview?.assignments[side]?.script_label || `HOST ${side === 'left' ? '1' : '2'}`}</span>
      </div>
    </div>
  );

  return (
    <div className="h-full overflow-y-auto bg-charcoal-950">
      <div className="mx-auto max-w-6xl px-5 py-7 md:px-8 pb-12 space-y-6">
        <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <div className="text-xs uppercase tracking-[0.2em] font-semibold text-purple-300 mb-2">PodX · New episode</div>
            <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-white">Create a two-host podcast</h1>
            <p className="mt-2 text-sm text-slate-400 max-w-2xl">Cast the two voices, paste a complete script, and review exactly which speaker each voice will read.</p>
          </div>
          <div className="flex items-center gap-2 text-xs text-slate-400" aria-label="Creation steps">
            <span className="rounded-full border border-purple-500/40 bg-purple-500/10 px-3 py-1.5 text-purple-200">1 · Voices</span>
            <ArrowRight className="w-3 h-3" /><span>2 · Script</span><ArrowRight className="w-3 h-3" /><span>3 · Generate</span>
          </div>
        </header>

        <section aria-labelledby="cast-heading" className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
            <div><h2 id="cast-heading" className="text-lg font-semibold text-slate-100">01 / Cast your hosts</h2>
              <p className="text-sm text-slate-400 mt-1">Host 1 uses the left voice. Host 2 uses the right voice. All library voices are available; language matches are listed first.</p></div>
            <label className="text-xs text-slate-400 flex items-center gap-2">Script language
              <select value={language} onChange={event => changeLanguage(event.target.value as PodcastLanguage)}
                className="rounded-lg border border-charcoal-700 bg-charcoal-900 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-purple-500/50">
                <option>Hinglish</option><option>English</option><option>Hindi</option>
              </select>
            </label>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {voiceCard('left', leftVoice, leftVoices, leftVoiceId, setLeftVoiceId)}
            {voiceCard('right', rightVoice, rightVoices, rightVoiceId, setRightVoiceId)}
          </div>
          {voicesError && <p role="alert" className="text-sm text-rose-300 flex gap-2"><AlertCircle className="w-4 h-4 shrink-0" />{voicesError}</p>}
        </section>

        <section aria-labelledby="prompt-heading" className="rounded-2xl border border-charcoal-800 bg-charcoal-900/60 p-5 md:p-6">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div><div className="text-xs uppercase tracking-[0.16em] text-cyan-300 mb-1">Need a script?</div>
              <h2 id="prompt-heading" className="text-lg font-semibold text-slate-100">Get a PodX-ready script from ChatGPT</h2>
              <p className="text-sm text-slate-400 mt-1">Copy this prompt, ask ChatGPT, then paste its finished script below.</p></div>
            <div className="flex gap-2">
              <button type="button" onClick={copyPrompt} className="inline-flex items-center gap-2 rounded-lg bg-cyan-500/15 px-3 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25">
                {copied ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}{copied ? 'Copied' : 'Copy prompt'}
              </button>
              <a href="https://chatgpt.com/" target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 rounded-lg border border-charcoal-700 px-3 py-2 text-xs text-slate-200 hover:bg-charcoal-800">Open ChatGPT <ExternalLink className="w-3.5 h-3.5" /></a>
            </div>
          </div>
          <div className="mt-5 grid grid-cols-1 sm:grid-cols-[1fr_140px] gap-3">
            <label className="text-xs text-slate-400">Episode topic
              <input value={topic} onChange={event => setTopic(event.target.value)} placeholder="e.g. How to learn English confidently"
                className="mt-1.5 w-full rounded-lg border border-charcoal-700 bg-charcoal-950 px-3 py-2.5 text-sm text-slate-100 placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-cyan-500/40" />
            </label>
            <label className="text-xs text-slate-400">Minutes
              <input type="number" min="2" max="60" value={minutes} onChange={event => setMinutes(event.target.value)}
                className="mt-1.5 w-full rounded-lg border border-charcoal-700 bg-charcoal-950 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-cyan-500/40" />
            </label>
          </div>
          <details className="mt-4 group">
            <summary className="cursor-pointer text-xs font-medium text-cyan-300 hover:text-cyan-200">Read the full script instruction</summary>
            <textarea readOnly value={prompt} rows={11} aria-label="ChatGPT script instruction"
              className="mt-3 w-full resize-y rounded-xl border border-charcoal-700 bg-charcoal-950 p-4 font-mono text-xs leading-relaxed text-slate-300 focus:outline-none" />
          </details>
          {copyError && <p role="alert" className="mt-2 text-xs text-rose-300">{copyError}</p>}
        </section>

        <section aria-labelledby="script-heading" className="space-y-4">
          <div><h2 id="script-heading" className="text-lg font-semibold text-slate-100">02 / Add your script</h2>
            <p className="text-sm text-slate-400 mt-1">Use <span className="font-mono text-slate-200">HOST 1:</span> and <span className="font-mono text-slate-200">HOST 2:</span>, or clearly labelled male and female turns. The mapping below checks the actual text.</p></div>
          <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_290px] gap-4">
            <div className="rounded-2xl border border-charcoal-700 bg-charcoal-900 overflow-hidden focus-within:border-purple-500/60">
              <textarea value={script} onChange={event => { setScript(event.target.value); setFileName(''); }} rows={14}
                aria-label="Podcast script" placeholder={'TITLE: Your episode title\nLANGUAGE: ' + language + '\n\n[INTRO MUSIC - 3 seconds]\nHOST 1: [Energetic] Welcome to the show...\nHOST 2: [Warm] Let’s get started...'}
                className="w-full resize-y min-h-[280px] bg-transparent p-5 font-mono text-sm leading-relaxed text-slate-100 placeholder-slate-600 focus:outline-none" />
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-charcoal-800 px-4 py-3">
                <div className="flex items-center gap-3">
                  <label className="cursor-pointer inline-flex items-center gap-2 text-xs text-slate-300 hover:text-white"><Upload className="w-4 h-4" />Upload .txt or .md
                    <input type="file" accept=".txt,.md" onChange={uploadScript} className="hidden" /></label>
                  <button type="button" onClick={() => { setScript(exampleScript(language)); setFileName('Example script'); }} className="text-xs text-purple-300 hover:text-purple-200">Load example</button>
                </div>
                <span className="text-xs text-slate-500">{fileName || `${script.trim().split(/\s+/).filter(Boolean).length} words`}</span>
              </div>
            </div>
            <aside className="rounded-2xl border border-charcoal-800 bg-charcoal-900/70 p-5 space-y-4" aria-label="Script check">
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-100"><FileText className="w-4 h-4 text-purple-300" /> Script check</div>
              {!script.trim() && <p className="text-xs leading-relaxed text-slate-400">Paste or upload your script to see its speaker assignments, estimated duration, and music cues before generation.</p>}
              {script.trim() && isPreviewing && <p className="flex items-center gap-2 text-xs text-slate-400"><Loader2 className="w-4 h-4 animate-spin" />Checking speaker labels…</p>}
              {previewError && <p role="alert" className="flex items-start gap-2 text-xs leading-relaxed text-rose-300"><AlertCircle className="w-4 h-4 shrink-0" />{previewError}</p>}
              {preview && !isPreviewing && <>
                <p className="flex items-center gap-2 text-xs text-emerald-300"><CheckCircle2 className="w-4 h-4" />Two hosts identified</p>
                <div className="space-y-3 text-xs">
                  <div className="rounded-lg bg-purple-500/10 p-3"><span className="text-purple-300">LEFT · {preview.assignments.left.script_label}</span><div className="text-slate-100 mt-1">{preview.assignments.left.voice_name}</div></div>
                  <div className="rounded-lg bg-cyan-500/10 p-3"><span className="text-cyan-300">RIGHT · {preview.assignments.right.script_label}</span><div className="text-slate-100 mt-1">{preview.assignments.right.voice_name}</div></div>
                </div>
                <div className="border-t border-charcoal-800 pt-3 space-y-2 text-xs text-slate-400">
                  <p className="flex items-center gap-2"><Clock3 className="w-3.5 h-3.5" />About {Math.max(1, Math.round(preview.estimated_duration_sec / 60))} min · {preview.total_segments} dialogue chunks</p>
                  <p className="flex items-center gap-2"><Music2 className="w-3.5 h-3.5" />{preview.music_cues} music cues</p>
                </div>
                {preview.warnings.map((warning, index) => <p key={index} className="text-xs text-amber-300">{warning}</p>)}
              </>}
            </aside>
          </div>
          {generationError && <p role="alert" className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">{generationError}</p>}
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <p className="text-xs text-slate-500">Each host keeps its selected voice throughout the episode. Listen to the final audio before publishing.</p>
            <button type="button" onClick={generatePodcast} disabled={!script.trim() || !leftVoices.length || !rightVoices.length || isLoading}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-purple-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-purple-900/30 hover:bg-purple-500 disabled:cursor-not-allowed disabled:opacity-40 focus:outline-none focus:ring-2 focus:ring-purple-400">
              {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Radio className="w-4 h-4" />}{isLoading ? 'Generating episode…' : 'Generate podcast'}
            </button>
          </div>
        </section>

        {jobProgress && <section aria-live="polite" className="rounded-2xl border border-purple-500/30 bg-charcoal-900 p-5 space-y-3">
          <div className="flex items-center justify-between gap-3"><div className="flex items-center gap-2 text-sm font-semibold text-slate-100"><Radio className="w-4 h-4 text-purple-300" />{jobProgress.stage || 'Preparing episode'}</div><span className="text-sm font-mono text-purple-200">{Math.round(jobProgress.progress || 0)}%</span></div>
          <div className="h-2 rounded-full bg-charcoal-800 overflow-hidden"><div className="h-full bg-purple-500 transition-all" style={{ width: `${Math.min(100, Math.max(0, jobProgress.progress || 0))}%` }} /></div>
          <div className="flex flex-wrap justify-between gap-2 text-xs text-slate-400"><span>{jobProgress.rendered_segments || 0} / {jobProgress.total_segments || 0} chunks</span><span>{jobProgress.status}</span>{jobProgress.qa_status && <span>QA: {jobProgress.qa_status}</span>}</div>
          {jobProgress.status === 'completed' && <button onClick={() => onSelectTab('studio')} className="inline-flex items-center gap-2 rounded-lg bg-purple-600 px-4 py-2 text-xs font-semibold text-white hover:bg-purple-500">Open Podcast Studio <ArrowRight className="w-3.5 h-3.5" /></button>}
        </section>}
      </div>
    </div>
  );
};
