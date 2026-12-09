import React from "react";
import { ChevronRight, Settings } from "lucide-react";
import { advancedTabs, viewNames, ViewTab } from "./Sidebar";

export function Header({
  currentTab,
  onSelectTab,
}: {
  currentTab: ViewTab;
  onSelectTab: (tab: ViewTab) => void;
}) {
  return (
    <header className="app-header">
      <div className="breadcrumb">
        <span>Workspace</span>
        <ChevronRight size={14} />
        {advancedTabs.includes(currentTab) && currentTab !== "settings" && (
          <>
            <button onClick={() => onSelectTab("settings")}>Settings</button>
            <ChevronRight size={14} />
          </>
        )}
        <strong>{viewNames[currentTab]}</strong>
      </div>
      <button
        className="header-settings"
        onClick={() => onSelectTab("settings")}
      >
        <Settings size={15} />
        <span>Preferences & tools</span>
      </button>
    </header>
  );
}
