import React, { useEffect, useState } from "react";
import {
  Cpu,
  HardDrive,
  Activity,
  Wand2,
  Layers,
  ArrowRight,
  RefreshCw,
} from "lucide-react";
import { ViewTab, viewNames } from "../components/Sidebar";
import { HardwareStatus } from "../types";
import { VoiceDesignerLab } from "./VoiceDesignerLab";
import { FineTuningLabView } from "./FineTuningLabView";
import { ModelManagerView } from "./ModelManagerView";
import { AgentMonitorView } from "./AgentMonitorView";

export function SettingsView({
  section,
  onSelectTab,
}: {
  section: ViewTab;
  onSelectTab: (tab: ViewTab) => void;
}) {
  const [hardware, setHardware] = useState<HardwareStatus | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  async function refresh() {
    setLoading(true);
    try {
      const response = await fetch("/api/system/hardware");
      if (!response.ok) throw new Error("Hardware status is unavailable.");
      setHardware(await response.json());
      setError("");
    } catch {
      setError("Could not load hardware status. Try refreshing.");
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    if (section === "settings") void refresh();
  }, [section]);
  const tools = [
    {
      id: "models",
      icon: Cpu,
      text: "View installed speech models and hardware requirements.",
    },
    {
      id: "designer",
      icon: Wand2,
      text: "Explore voice design and custom voice controls.",
    },
    {
      id: "finetune",
      icon: Layers,
      text: "Manage datasets and available training tools.",
    },
    {
      id: "agents",
      icon: Activity,
      text: "Inspect generation progress and processing stages.",
    },
  ] as const;
  if (section !== "settings")
    return (
      <div className="advanced-workspace">
        <nav className="settings-tabs" aria-label="Settings tools">
          <button onClick={() => onSelectTab("settings")}>Overview</button>
          {tools.map((t) => (
            <button
              key={t.id}
              className={section === t.id ? "selected" : ""}
              aria-current={section === t.id ? "page" : undefined}
              onClick={() => onSelectTab(t.id)}
            >
              {viewNames[t.id]}
            </button>
          ))}
        </nav>
        <div className="advanced-content">
          {section === "models" && <ModelManagerView />}
          {section === "designer" && <VoiceDesignerLab />}
          {section === "finetune" && <FineTuningLabView />}
          {section === "agents" && <AgentMonitorView />}
        </div>
      </div>
    );
  return (
    <div className="page-scroll">
      <div className="settings-page">
        <div className="page-title">
          <h1>Settings</h1>
          <p>Production defaults, device information, and advanced tools.</p>
        </div>
        <section className="settings-section">
          <h2>Advanced tools</h2>
          <div className="settings-tool-grid">
            {tools.map(({ id, icon: Icon, text }) => (
              <button
                className="settings-tool"
                key={id}
                onClick={() => onSelectTab(id)}
              >
                <Icon size={21} />
                <div>
                  <strong>{viewNames[id]}</strong>
                  <p>{text}</p>
                </div>
                <ArrowRight size={17} />
              </button>
            ))}
          </div>
        </section>
        <section className="settings-section">
          <h2>Audio production</h2>
          <p className="muted">
            Current server defaults used for new episodes.
          </p>
          <dl className="defaults-grid">
            <div>
              <dt>Stereo loudness</dt>
              <dd>−16 LUFS</dd>
            </div>
            <div>
              <dt>True peak ceiling</dt>
              <dd>−1 dBTP</dd>
            </div>
            <div>
              <dt>Master sample rate</dt>
              <dd>48 kHz</dd>
            </div>
            <div>
              <dt>Default speaker gap</dt>
              <dd>0.45 seconds</dd>
            </div>
          </dl>
        </section>
        <section className="settings-section">
          <div className="section-heading">
            <h2>Your device</h2>
            <button
              className="btn btn-quiet"
              disabled={loading}
              onClick={refresh}
            >
              <RefreshCw size={15} className={loading ? "spin" : ""} />
              Refresh
            </button>
          </div>
          {error && (
            <p role="alert" className="error-text">
              {error}
            </p>
          )}
          {hardware ? (
            <dl className="defaults-grid">
              <div>
                <dt>
                  <Cpu size={15} />
                  Graphics
                </dt>
                <dd>
                  {hardware.gpu.available ? hardware.gpu.name : "CPU rendering"}
                </dd>
              </div>
              <div>
                <dt>Memory available</dt>
                <dd>
                  {hardware.ram.free_gb} GB of {hardware.ram.total_gb} GB
                </dd>
              </div>
              <div>
                <dt>
                  <HardDrive size={15} />
                  Storage available
                </dt>
                <dd>{hardware.storage.free_gb} GB</dd>
              </div>
            </dl>
          ) : (
            loading && <p className="muted">Reading device information…</p>
          )}
        </section>
      </div>
    </div>
  );
}
