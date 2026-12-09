import React from "react";
import {
  LayoutDashboard,
  Plus,
  SlidersHorizontal,
  Mic2,
  History,
  Settings,
  Clapperboard,
  AudioLines,
} from "lucide-react";

export type ViewTab =
  | "dashboard"
  | "chat"
  | "studio"
  | "video"
  | "voices"
  | "designer"
  | "finetune"
  | "models"
  | "history"
  | "agents"
  | "settings";
export const advancedTabs: ViewTab[] = [
  "settings",
  "designer",
  "finetune",
  "models",
  "agents",
];
export const viewNames: Record<ViewTab, string> = {
  dashboard: "Home",
  chat: "Create podcast",
  studio: "Podcast editor",
  video: "Video Studio",
  voices: "Voices",
  history: "Episodes",
  settings: "Settings",
  designer: "Voice design",
  finetune: "Training",
  models: "Models",
  agents: "Activity",
};
interface SidebarProps {
  currentTab: ViewTab;
  onSelectTab: (tab: ViewTab) => void;
  activeEpisodeTitle?: string;
}
export const Sidebar: React.FC<SidebarProps> = ({
  currentTab,
  onSelectTab,
  activeEpisodeTitle,
}) => {
  const links = [
    { id: "dashboard", icon: LayoutDashboard },
    { id: "studio", icon: SlidersHorizontal },
    { id: "video", icon: Clapperboard },
    { id: "voices", icon: Mic2 },
    { id: "history", icon: History },
  ] as const;
  return (
    <aside className="app-sidebar">
      <button
        className="brand"
        onClick={() => onSelectTab("dashboard")}
        aria-label="PodX home"
      >
        <span className="brand-icon">
          <AudioLines size={22} />
        </span>
        <span className="sidebar-label">
          PodX <small>Studio</small>
        </span>
      </button>
      <button
        className="new-podcast"
        onClick={() => onSelectTab("chat")}
        aria-current={currentTab === "chat" ? "page" : undefined}
        title="Create podcast"
      >
        <Plus size={19} />
        <span className="sidebar-label">Create podcast</span>
      </button>
      <nav aria-label="Main navigation" className="sidebar-nav">
        {links.map(({ id, icon: Icon }) => (
          <button
            key={id}
            onClick={() => onSelectTab(id)}
            title={viewNames[id]}
            className={`nav-link ${currentTab === id ? "is-active" : ""}`}
            aria-current={currentTab === id ? "page" : undefined}
          >
            <Icon size={19} />
            <span className="sidebar-label">{viewNames[id]}</span>
          </button>
        ))}
      </nav>
      <div className="sidebar-bottom">
        {activeEpisodeTitle && (
          <button
            className="current-project sidebar-label"
            onClick={() => onSelectTab("studio")}
            title={activeEpisodeTitle}
          >
            <span>Current episode</span>
            <strong>{activeEpisodeTitle}</strong>
          </button>
        )}
        <button
          className={`nav-link ${advancedTabs.includes(currentTab) ? "is-active" : ""}`}
          onClick={() => onSelectTab("settings")}
          title="Settings"
          aria-current={advancedTabs.includes(currentTab) ? "page" : undefined}
        >
          <Settings size={19} />
          <span className="sidebar-label">Settings</span>
        </button>
        <div className="local-status sidebar-label">
          <span />
          Runs on your PC
        </div>
      </div>
    </aside>
  );
};
