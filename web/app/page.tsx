"use client";

import { useState, useEffect, useCallback } from "react";

interface Prompt {
  id: number;
  conversation_id: number;
  content: string;
  prompt_index: number;
  timestamp: string;
}

interface ConversationWithPrompts {
  id: number;
  topic: string;
  source: string | null;
  created_at: string;
  updated_at: string;
  prompts: Prompt[];
}

interface DateGroup {
  date: string;
  conversations: ConversationWithPrompts[];
}

interface SearchResult {
  id: number;
  conversation_id: number;
  content: string;
  prompt_index: number;
  timestamp: string;
  topic: string;
  source: string | null;
}

interface Stats {
  totalPrompts: number;
  totalConversations: number;
  sources: { source: string; count: number }[];
}

type View = "date" | "topic" | "search";

function sourceColor(source: string | null): string {
  switch (source?.toLowerCase()) {
    case "claude":
      return "var(--source-claude)";
    case "chatgpt":
      return "var(--source-chatgpt)";
    case "cursor":
      return "var(--source-cursor)";
    default:
      return "var(--source-default)";
  }
}

function formatDate(dateStr: string): string {
  const [year, month, day] = dateStr.split("-").map(Number);
  const date = new Date(year, month - 1, day);
  return date.toLocaleDateString("en-US", {
    weekday: "long",
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

function formatTime(timestamp: string): string {
  const normalized = timestamp.replace(" ", "T");
  const date = new Date(normalized + "Z");
  return date.toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  });
}

function ConversationCard({
  conversation,
  index,
}: {
  conversation: ConversationWithPrompts;
  index: number;
}) {
  const [expanded, setExpanded] = useState(false);
  const staggerClass = `stagger-${Math.min(index + 1, 8)}`;

  return (
    <div
      className={`opacity-0 animate-fade-in ${staggerClass}`}
      style={{
        borderLeft: `2px solid ${sourceColor(conversation.source)}`,
      }}
    >
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full text-left px-5 py-4 transition-colors duration-150 hover:bg-[var(--bg-hover)] group"
        style={{ background: "var(--bg-secondary)" }}
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span
              className="text-[10px] uppercase tracking-[0.15em] font-medium px-2 py-0.5 rounded-sm"
              style={{
                color: sourceColor(conversation.source),
                background: `color-mix(in srgb, ${sourceColor(conversation.source)} 10%, transparent)`,
              }}
            >
              {conversation.source || "unknown"}
            </span>
            <span className="text-sm font-medium" style={{ color: "var(--text-primary)" }}>
              {conversation.topic}
            </span>
          </div>
          <div className="flex items-center gap-4">
            <span
              className="text-xs tabular-nums"
              style={{ color: "var(--text-muted)" }}
            >
              {conversation.prompts.length} prompt{conversation.prompts.length !== 1 ? "s" : ""}
            </span>
            <svg
              className={`w-3.5 h-3.5 transition-transform duration-200 ${expanded ? "rotate-180" : ""}`}
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              style={{ color: "var(--text-muted)" }}
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
            </svg>
          </div>
        </div>
      </button>

      {expanded && (
        <div
          className="border-t"
          style={{
            borderColor: "var(--border)",
            background: "var(--bg-tertiary)",
          }}
        >
          {conversation.prompts.map((prompt, i) => (
            <div
              key={prompt.id}
              className={`px-5 py-3.5 opacity-0 animate-slide-in stagger-${Math.min(i + 1, 8)} ${
                i !== conversation.prompts.length - 1 ? "border-b" : ""
              }`}
              style={{ borderColor: "var(--border)" }}
            >
              <div className="flex items-start gap-3">
                <span
                  className="text-[10px] font-medium tabular-nums mt-1.5 shrink-0 w-5 text-right"
                  style={{ color: "var(--text-muted)" }}
                >
                  {prompt.prompt_index}
                </span>
                <div className="flex-1 min-w-0">
                  <p
                    className="text-[13px] leading-relaxed break-words"
                    style={{ color: "var(--text-primary)" }}
                  >
                    {prompt.content}
                  </p>
                  <span
                    className="text-[10px] mt-1.5 block tabular-nums"
                    style={{ color: "var(--text-muted)" }}
                  >
                    {formatTime(prompt.timestamp)}
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function SearchResultCard({ result, index }: { result: SearchResult; index: number }) {
  const staggerClass = `stagger-${Math.min(index + 1, 8)}`;

  return (
    <div
      className={`px-5 py-4 opacity-0 animate-fade-in ${staggerClass}`}
      style={{
        background: "var(--bg-secondary)",
        borderLeft: `2px solid ${sourceColor(result.source)}`,
      }}
    >
      <div className="flex items-center gap-3 mb-2">
        <span
          className="text-[10px] uppercase tracking-[0.15em] font-medium px-2 py-0.5 rounded-sm"
          style={{
            color: sourceColor(result.source),
            background: `color-mix(in srgb, ${sourceColor(result.source)} 10%, transparent)`,
          }}
        >
          {result.source || "unknown"}
        </span>
        <span className="text-xs" style={{ color: "var(--text-secondary)" }}>
          {result.topic}
        </span>
        <span className="text-[10px] tabular-nums ml-auto" style={{ color: "var(--text-muted)" }}>
          #{result.prompt_index}
        </span>
      </div>
      <p className="text-[13px] leading-relaxed" style={{ color: "var(--text-primary)" }}>
        {result.content}
      </p>
      <span className="text-[10px] mt-1.5 block tabular-nums" style={{ color: "var(--text-muted)" }}>
        {formatTime(result.timestamp)}
      </span>
    </div>
  );
}

export default function Home() {
  const [view, setView] = useState<View>("date");
  const [dateGroups, setDateGroups] = useState<DateGroup[]>([]);
  const [conversations, setConversations] = useState<ConversationWithPrompts[]>([]);
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchData = useCallback(async (currentView: View, query?: string) => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (query) {
        params.set("q", query);
      } else {
        params.set("view", currentView);
      }

      const res = await fetch(`/api/prompts?${params}`);
      const data = await res.json();

      if (data.error) {
        setError(data.error);
        return;
      }

      if (data.view === "search") {
        setSearchResults(data.results);
        setView("search");
      } else if (data.view === "topic") {
        setConversations(data.conversations);
        setView("topic");
      } else {
        setDateGroups(data.dateGroups);
        setStats(data.stats);
        setView("date");
      }
    } catch {
      setError("Failed to connect to database. Make sure prompts.db exists.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData("date");
  }, [fetchData]);

  const handleViewChange = (newView: View) => {
    if (newView === "search") return;
    setSearchQuery("");
    fetchData(newView);
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      fetchData("search", searchQuery.trim());
    }
  };

  const handleClearSearch = () => {
    setSearchQuery("");
    fetchData("date");
  };

  const totalPrompts =
    view === "date"
      ? dateGroups.reduce(
          (sum, g) =>
            sum + g.conversations.reduce((s, c) => s + c.prompts.length, 0),
          0
        )
      : conversations.reduce((sum, c) => sum + c.prompts.length, 0);

  return (
    <div className="min-h-screen noise-bg" style={{ background: "var(--bg-primary)" }}>
      {/* Header */}
      <header
        className="sticky top-0 z-50 border-b backdrop-blur-md"
        style={{
          borderColor: "var(--border)",
          background: "color-mix(in srgb, var(--bg-primary) 85%, transparent)",
        }}
      >
        <div className="max-w-4xl mx-auto px-6 py-5">
          <div className="flex items-end justify-between mb-5">
            <div>
              <h1
                className="text-3xl tracking-tight"
                style={{ fontFamily: "var(--font-serif)", color: "var(--text-primary)" }}
              >
                local memory
              </h1>
              <p className="text-[11px] mt-1 tracking-wide uppercase" style={{ color: "var(--text-muted)" }}>
                your second brain
              </p>
            </div>
            {stats && !loading && (
              <div className="flex gap-6 text-right">
                <div>
                  <span
                    className="text-lg font-semibold tabular-nums block"
                    style={{ color: "var(--accent)" }}
                  >
                    {stats.totalPrompts}
                  </span>
                  <span className="text-[10px] uppercase tracking-wider" style={{ color: "var(--text-muted)" }}>
                    prompts
                  </span>
                </div>
                <div>
                  <span
                    className="text-lg font-semibold tabular-nums block"
                    style={{ color: "var(--text-primary)" }}
                  >
                    {stats.totalConversations}
                  </span>
                  <span className="text-[10px] uppercase tracking-wider" style={{ color: "var(--text-muted)" }}>
                    conversations
                  </span>
                </div>
              </div>
            )}
          </div>

          {/* Controls */}
          <div className="flex items-center gap-4">
            <div
              className="flex rounded-sm overflow-hidden border"
              style={{ borderColor: "var(--border)" }}
            >
              <button
                onClick={() => handleViewChange("date")}
                className="px-4 py-2 text-[11px] uppercase tracking-wider font-medium transition-colors duration-150"
                style={{
                  background:
                    view === "date" || view === "search"
                      ? "var(--bg-tertiary)"
                      : "transparent",
                  color:
                    view === "date" || view === "search"
                      ? "var(--accent)"
                      : "var(--text-muted)",
                }}
              >
                By Date
              </button>
              <button
                onClick={() => handleViewChange("topic")}
                className="px-4 py-2 text-[11px] uppercase tracking-wider font-medium transition-colors duration-150 border-l"
                style={{
                  borderColor: "var(--border)",
                  background: view === "topic" ? "var(--bg-tertiary)" : "transparent",
                  color: view === "topic" ? "var(--accent)" : "var(--text-muted)",
                }}
              >
                By Topic
              </button>
            </div>

            <form onSubmit={handleSearch} className="flex-1 flex">
              <div
                className="flex-1 flex items-center border rounded-sm overflow-hidden"
                style={{ borderColor: "var(--border)", background: "var(--bg-secondary)" }}
              >
                <svg
                  className="w-3.5 h-3.5 ml-3 shrink-0"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                  style={{ color: "var(--text-muted)" }}
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
                  />
                </svg>
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="search prompts..."
                  className="flex-1 bg-transparent px-3 py-2 text-xs outline-none placeholder:text-[var(--text-muted)]"
                  style={{ color: "var(--text-primary)" }}
                />
                {view === "search" && (
                  <button
                    type="button"
                    onClick={handleClearSearch}
                    className="px-3 text-xs transition-colors hover:text-[var(--text-primary)]"
                    style={{ color: "var(--text-muted)" }}
                  >
                    clear
                  </button>
                )}
              </div>
            </form>
          </div>
        </div>
      </header>

      {/* Content */}
      <main className="max-w-4xl mx-auto px-6 py-8">
        {loading && (
          <div className="flex items-center justify-center py-20">
            <div className="flex items-center gap-3">
              <div
                className="w-1.5 h-1.5 rounded-full animate-pulse"
                style={{ background: "var(--accent)" }}
              />
              <span className="text-xs uppercase tracking-wider" style={{ color: "var(--text-muted)" }}>
                Loading
              </span>
            </div>
          </div>
        )}

        {error && (
          <div
            className="rounded-sm border px-5 py-4 text-sm animate-fade-in"
            style={{
              borderColor: "#4a2020",
              background: "#1a0a0a",
              color: "#d47474",
            }}
          >
            {error}
          </div>
        )}

        {!loading && !error && view === "search" && (
          <div>
            <p className="text-xs mb-6" style={{ color: "var(--text-muted)" }}>
              {searchResults.length} result{searchResults.length !== 1 ? "s" : ""} for &ldquo;
              <span style={{ color: "var(--accent)" }}>{searchQuery}</span>&rdquo;
            </p>
            <div className="flex flex-col gap-2">
              {searchResults.map((result, i) => (
                <SearchResultCard key={result.id} result={result} index={i} />
              ))}
              {searchResults.length === 0 && (
                <p className="text-center py-12 text-sm" style={{ color: "var(--text-muted)" }}>
                  No prompts found
                </p>
              )}
            </div>
          </div>
        )}

        {!loading && !error && view === "date" && (
          <div className="flex flex-col gap-10">
            {dateGroups.map((group) => (
              <section key={group.date} className="animate-fade-in">
                <div className="flex items-center gap-4 mb-4">
                  <h2
                    className="text-[13px] font-medium tracking-wide"
                    style={{ color: "var(--text-secondary)" }}
                  >
                    {formatDate(group.date)}
                  </h2>
                  <div className="flex-1 h-px" style={{ background: "var(--border)" }} />
                  <span className="text-[10px] tabular-nums" style={{ color: "var(--text-muted)" }}>
                    {group.conversations.reduce((s, c) => s + c.prompts.length, 0)} prompts
                  </span>
                </div>
                <div className="flex flex-col gap-2">
                  {group.conversations.map((conv, i) => (
                    <ConversationCard key={conv.id} conversation={conv} index={i} />
                  ))}
                </div>
              </section>
            ))}
            {dateGroups.length === 0 && (
              <div className="text-center py-20">
                <p
                  className="text-xl mb-2"
                  style={{ fontFamily: "var(--font-serif)", color: "var(--text-secondary)" }}
                >
                  Nothing here yet
                </p>
                <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                  Start logging prompts through the MCP server
                </p>
              </div>
            )}
          </div>
        )}

        {!loading && !error && view === "topic" && (
          <div className="flex flex-col gap-2">
            {conversations.map((conv, i) => (
              <ConversationCard key={conv.id} conversation={conv} index={i} />
            ))}
            {conversations.length === 0 && (
              <div className="text-center py-20">
                <p
                  className="text-xl mb-2"
                  style={{ fontFamily: "var(--font-serif)", color: "var(--text-secondary)" }}
                >
                  Nothing here yet
                </p>
                <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                  Start logging prompts through the MCP server
                </p>
              </div>
            )}
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="mt-auto border-t py-6" style={{ borderColor: "var(--border)" }}>
        <div className="max-w-4xl mx-auto px-6 flex items-center justify-between">
          <span className="text-[10px] uppercase tracking-wider" style={{ color: "var(--text-muted)" }}>
            local memory v0.1.0
          </span>
          <span className="text-[10px] tabular-nums" style={{ color: "var(--text-muted)" }}>
            {totalPrompts} prompts stored locally
          </span>
        </div>
      </footer>
    </div>
  );
}
