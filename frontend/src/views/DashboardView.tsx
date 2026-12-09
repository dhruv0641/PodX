import React, { useEffect, useState } from "react";
import {
  Plus,
  Mic2,
  Clapperboard,
  ArrowUpRight,
  Play,
  Headphones,
  Clock,
  ArrowRight,
} from "lucide-react";
import { PodcastEpisode, VoiceProfile } from "../types";
import { ViewTab } from "../components/Sidebar";

interface DashboardViewProps {
  onSelectTab: (tab: ViewTab) => void;
  onPlayEpisode: (episode: PodcastEpisode) => void;
}
export const DashboardView: React.FC<DashboardViewProps> = ({
  onSelectTab,
  onPlayEpisode,
}) => {
  const [episodes, setEpisodes] = useState<PodcastEpisode[]>([]);
  const [voices, setVoices] = useState<VoiceProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    Promise.all([fetch("/api/podcasts"), fetch("/api/voices")])
      .then(async ([episodeResponse, voiceResponse]) => {
        if (!episodeResponse.ok || !voiceResponse.ok)
          throw new Error("Could not load your workspace.");
        setEpisodes(await episodeResponse.json());
        setVoices(await voiceResponse.json());
      })
      .catch(() =>
        setError(
          "Could not load your workspace. Refresh the page to try again.",
        ),
      )
      .finally(() => setLoading(false));
  }, []);
  const completed = episodes.filter(
    (episode) => episode.status === "completed",
  );
  const minutes = Math.round(
    completed.reduce(
      (total, episode) => total + (episode.duration_seconds || 0),
      0,
    ) / 60,
  );
  function openEpisode(episode: PodcastEpisode, tab: ViewTab) {
    onPlayEpisode(episode);
    onSelectTab(tab);
  }
  return (
    <div className="page-scroll">
      <div className="home-page">
        <div className="home-intro">
          <div>
            <h1>Your next conversation starts here.</h1>
            <p>
              Write the script. Cast your voices. Bring the episode to life.
            </p>
          </div>
          <button
            className="btn btn-primary"
            onClick={() => onSelectTab("chat")}
          >
            <Plus size={17} />
            Create podcast
          </button>
        </div>
        <div className="home-actions">
          <button className="home-action" onClick={() => onSelectTab("video")}>
            <div className="action-art video-art">
              <Clapperboard size={34} />
            </div>
            <div>
              <h2>Turn audio into video</h2>
              <p>Add hosts, captions, and your visual style.</p>
            </div>
            <ArrowUpRight size={21} />
          </button>
          <button className="home-action" onClick={() => onSelectTab("voices")}>
            <div className="action-art voice-art">
              <Mic2 size={34} />
            </div>
            <div>
              <h2>Find your hosts</h2>
              <p>Listen to voices and choose your cast.</p>
            </div>
            <ArrowUpRight size={21} />
          </button>
        </div>
        {!loading && !error && (
          <div className="workspace-summary">
            <span>
              <Headphones size={16} />
              <strong>{completed.length}</strong> completed episodes
            </span>
            <span>
              <Clock size={16} />
              <strong>{minutes}</strong> minutes of audio
            </span>
            <span>
              <Mic2 size={16} />
              <strong>{voices.length}</strong> voice profiles
            </span>
          </div>
        )}
        <section className="episode-section">
          <div className="section-heading">
            <h2>Recent episodes</h2>
            <button
              className="text-button"
              onClick={() => onSelectTab("history")}
            >
              View all
              <ArrowRight size={16} />
            </button>
          </div>
          {error && (
            <p role="alert" className="error-text">
              {error}
            </p>
          )}
          {loading ? (
            <div className="home-empty">Loading your episodes…</div>
          ) : episodes.length === 0 && !error ? (
            <div className="home-empty">
              <Headphones size={32} />
              <h3>Your first episode belongs here.</h3>
              <p>
                Create a podcast from a script, or start a video with your own
                audio.
              </p>
              <button
                className="btn btn-secondary"
                onClick={() => onSelectTab("chat")}
              >
                Create your first podcast
              </button>
            </div>
          ) : (
            episodes.slice(0, 6).map((episode) => (
              <article className="episode-row" key={episode.id}>
                <button
                  className="episode-play"
                  disabled={episode.status !== "completed"}
                  aria-label={`Open ${episode.title}`}
                  onClick={() => openEpisode(episode, "studio")}
                >
                  <Play size={17} />
                </button>
                <div className="episode-info">
                  <h3>{episode.title}</h3>
                  <p>
                    {Math.floor(episode.duration_seconds / 60)}:
                    {Math.floor(episode.duration_seconds % 60)
                      .toString()
                      .padStart(2, "0")}{" "}
                    <span>·</span> {episode.total_segments} turns <span>·</span>{" "}
                    {episode.status === "completed"
                      ? "Audio ready"
                      : episode.current_stage || episode.status}
                  </p>
                </div>
                <div className="episode-actions">
                  <button
                    className="btn btn-quiet"
                    onClick={() => openEpisode(episode, "studio")}
                  >
                    Edit audio
                  </button>
                  {episode.status === "completed" && (
                    <button
                      className="btn btn-secondary"
                      onClick={() => openEpisode(episode, "video")}
                    >
                      <Clapperboard size={15} />
                      Create video
                    </button>
                  )}
                </div>
              </article>
            ))
          )}
        </section>
      </div>
    </div>
  );
};
