import React, { useState } from "react";
import { Sidebar, ViewTab, advancedTabs } from "./components/Sidebar";
import { Header } from "./components/Header";
import { AudioPlayer } from "./components/AudioPlayer";

import { DashboardView } from "./views/DashboardView";
import { NewChatView } from "./views/NewChatView";
import { StudioView } from "./views/StudioView";
import { VoiceLibraryView } from "./views/VoiceLibraryView";
import { HistoryView } from "./views/HistoryView";
import { SettingsView } from "./views/SettingsView";
import { VideoStudioView } from "./views/VideoStudioView";

import { PodcastEpisode } from "./types";

export default function App() {
  const [currentTab, setCurrentTab] = useState<ViewTab>("dashboard");
  const [activeEpisode, setActiveEpisode] = useState<PodcastEpisode | null>(
    null,
  );
  const [videoOpened, setVideoOpened] = useState(false);
  const [episodeRequest, setEpisodeRequest] = useState(0);
  const selectTab = (tab: ViewTab) => {
    if (tab === "video") setVideoOpened(true);
    setCurrentTab(tab);
  };

  // Auto-load latest episode on initial startup
  React.useEffect(() => {
    fetch("/api/podcasts")
      .then((r) => r.json())
      .then((episodes) => {
        if (episodes && episodes.length > 0) {
          const completed =
            episodes.find((e: any) => e.status === "completed") || episodes[0];
          setActiveEpisode(completed);
        }
      })
      .catch(() => {});
  }, []);

  const handlePlayEpisode = (ep: PodcastEpisode) => {
    setActiveEpisode(ep);
    setEpisodeRequest((previous) => previous + 1);
  };

  return (
    <div className="app-shell flex h-screen w-screen overflow-hidden bg-charcoal-950 text-slate-100 antialiased">
      {/* Fixed Left Navigation Sidebar */}
      <Sidebar
        currentTab={currentTab}
        onSelectTab={selectTab}
        activeEpisodeTitle={activeEpisode?.title}
      />

      {/* Main Workspace Frame */}
      <div className="flex-1 flex flex-col min-w-0 h-full overflow-hidden">
        {/* Top Telemetry & Controls Header */}
        <Header currentTab={currentTab} onSelectTab={selectTab} />

        {/* Dynamic Viewport Container */}
        <main className="flex-1 min-h-0 overflow-hidden relative">
          {currentTab === "dashboard" && (
            <DashboardView
              onSelectTab={selectTab}
              onPlayEpisode={handlePlayEpisode}
            />
          )}
          {currentTab === "chat" && (
            <NewChatView
              onSelectTab={selectTab}
              onPlayEpisode={handlePlayEpisode}
            />
          )}
          {currentTab === "studio" && (
            <StudioView
              activeEpisode={activeEpisode}
              onPlayEpisode={handlePlayEpisode}
            />
          )}
          {videoOpened && (
            <div className="h-full" hidden={currentTab !== "video"}>
              <VideoStudioView
                activeEpisode={activeEpisode}
                active={currentTab === "video"}
                episodeRequest={episodeRequest}
              />
            </div>
          )}
          {currentTab === "voices" && <VoiceLibraryView />}
          {currentTab === "history" && (
            <HistoryView
              onSelectTab={selectTab}
              onPlayEpisode={handlePlayEpisode}
            />
          )}
          {advancedTabs.includes(currentTab) && (
            <SettingsView section={currentTab} onSelectTab={selectTab} />
          )}
        </main>

        {/* Persistent Bottom Audio Player Dock */}
        {currentTab !== "video" && !advancedTabs.includes(currentTab) && (
          <AudioPlayer episode={activeEpisode} />
        )}
      </div>
    </div>
  );
}
