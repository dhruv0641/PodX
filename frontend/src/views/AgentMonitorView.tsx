import React from 'react';
import {
  Activity,
  CheckCircle2,
  Layers,
  Sparkles,
  ArrowRight,
  ShieldCheck,
  RotateCw,
  Cpu,
  Volume2
} from 'lucide-react';

export const AgentMonitorView: React.FC = () => {
  const agents = [
    { id: 1, name: 'Master Orchestration Agent', role: 'Coordinates generation lifecycle; durable recovery is being built', status: 'Partial' },
    { id: 2, name: 'Script Intelligence Agent', role: 'Parses dialogue, directions and pauses', status: 'Active' },
    { id: 3, name: 'Podcast Director Agent', role: 'Applies basic conversational pauses', status: 'Partial' },
    { id: 4, name: 'Voice Casting Agent', role: 'Assigns declared voices and checks two-host gender', status: 'Active' },
    { id: 5, name: 'Emotion & Prosody Agent', role: 'Maps direction tags to speaking rate', status: 'Partial' },
    { id: 6, name: 'Pronunciation Agent', role: 'Hinglish pronunciation dictionary is planned', status: 'Planned' },
    { id: 7, name: 'Speech Generation Agent', role: 'Synthesizes with local Kokoro voices', status: 'Active' },
    { id: 8, name: 'Continuity Agent', role: 'Resamples audio; voice identity checks are planned', status: 'Partial' },
    { id: 9, name: 'Audio Engineering Agent', role: 'Assembles audio and normalizes the export', status: 'Active' },
    { id: 10, name: 'Audio QA Agent', role: 'Checks output levels; speech verification is planned', status: 'Partial' },
    { id: 11, name: 'Recovery Agent', role: 'Manual segment regeneration and resume are available', status: 'Partial' },
    { id: 12, name: 'Memory Agent', role: 'Saves segment checkpoints in SQLite WAL', status: 'Partial' }
  ];

  return (
    <div className="h-full p-8 max-w-5xl mx-auto space-y-8 overflow-y-auto">
      <div>
        <h2 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2">
          <Activity className="w-6 h-6 text-purple-400" />
          <span>Agent Orchestration Monitor</span>
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Current production stages and their implementation status.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {agents.map((ag) => (
          <div
            key={ag.id}
            className="p-5 rounded-2xl bg-charcoal-900 border border-charcoal-800 space-y-3 flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-mono text-purple-400">Agent {String(ag.id).padStart(2, '0')}</span>
                <span className={`text-[11px] px-2 py-0.5 rounded-full font-medium flex items-center gap-1 ${ag.status === 'Active' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-amber-500/10 text-amber-300 border border-amber-500/20'}`}>
                  <span className={`w-1.5 h-1.5 rounded-full inline-block ${ag.status === 'Active' ? 'bg-emerald-400' : 'bg-amber-300'}`} />
                  {ag.status}
                </span>
              </div>
              <h4 className="text-sm font-bold text-white">{ag.name}</h4>
              <p className="text-xs text-slate-400 mt-1 leading-relaxed">{ag.role}</p>
            </div>

            <div className="pt-3 border-t border-charcoal-800 text-[11px] text-slate-500 font-mono flex items-center justify-between">
              <span>Progress shown by production stage</span>
              <span>{ag.status}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
