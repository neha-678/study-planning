"use client";

import { useState, useRef, useCallback, useEffect } from "react";
import {
  uploadDocument,
  generateStudyPlan,
  getCollectionInfo,
  type UploadResponse,
  type StudyPlanResponse,
  type CollectionInfo,
} from "../lib/api";

type Step = "upload" | "configure" | "result";
type Priority = "high" | "medium" | "low";

function priorityColor(p: Priority) {
  return p === "high"
    ? "var(--priority-high)"
    : p === "medium"
    ? "var(--priority-medium)"
    : "var(--priority-low)";
}

function fmtMinutes(m: number) {
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60);
  const rem = m % 60;
  return rem ? `${h}h ${rem}m` : `${h}h`;
}

function StatusPill({ info }: { info: CollectionInfo | null }) {
  if (!info) return null;
  const active = info.vectors_count > 0;
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 6,
        padding: "3px 10px",
        borderRadius: 99,
        fontSize: 12,
        fontWeight: 600,
        background: active ? "rgba(45, 212, 191, 0.12)" : "rgba(156,163,175,0.12)",
        color: active ? "var(--accent-teal)" : "var(--text-muted)",
        border: `1px solid ${active ? "rgba(45,212,191,0.25)" : "rgba(107,101,144,0.25)"}`,
      }}
    >
      <span
        style={{
          width: 7,
          height: 7,
          borderRadius: "50%",
          background: active ? "var(--accent-teal)" : "var(--text-muted)",
        }}
      />
      {active ? `${info.vectors_count} chunks indexed` : "No documents yet"}
    </span>
  );
}

function ProgressBar({ value, max }: { value: number; max: number }) {
  const pct = max > 0 ? Math.min(100, (value / max) * 100) : 0;
  return (
    <div style={{ height: 4, borderRadius: 2, background: "var(--bg-hover)", overflow: "hidden" }}>
      <div
        style={{
          height: "100%",
          width: `${pct}%`,
          background: "linear-gradient(90deg, var(--accent-primary), var(--accent-amber))",
          transition: "width 0.4s ease",
        }}
      />
    </div>
  );
}

function Spinner({ size = 18, color = "var(--accent-primary)" }: { size?: number; color?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" style={{ animation: "spin 0.8s linear infinite" }}>
      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      <circle cx="12" cy="12" r="10" stroke={color} strokeWidth="3" strokeOpacity="0.3" />
      <path d="M12 2a10 10 0 0 1 10 10" stroke={color} strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

export default function Home() {
  const [step, setStep] = useState<Step>("upload");
  const [collectionInfo, setCollectionInfo] = useState<CollectionInfo | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [clearExisting, setClearExisting] = useState(false);
  const [dragOver, setDragOver] = useState(false);

  const [query, setQuery] = useState("");
  const [days, setDays] = useState(7);
  const [hours, setHours] = useState(2);
  const [generating, setGenerating] = useState(false);
  const [planResult, setPlanResult] = useState<StudyPlanResponse | null>(null);
  const [planError, setPlanError] = useState<string | null>(null);

  const [expandedTopic, setExpandedTopic] = useState<string | null>(null);
  const [activeDay, setActiveDay] = useState<number>(1);

  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const fetchInfo = () =>
      getCollectionInfo()
        .then(setCollectionInfo)
        .catch(() => {});
    fetchInfo();
    const id = setInterval(fetchInfo, 10000);
    return () => clearInterval(id);
  }, []);

  const handleFile = useCallback((f: File) => {
    setFile(f);
    setUploadError(null);
    setUploadResult(null);
  }, []);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragOver(false);
      const f = e.dataTransfer.files[0];
      if (f) handleFile(f);
    },
    [handleFile]
  );

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setUploadError(null);
    try {
      const res = await uploadDocument(file, clearExisting);
      setUploadResult(res);
      const info = await getCollectionInfo();
      setCollectionInfo(info);
      setTimeout(() => setStep("configure"), 1400);
    } catch (e: unknown) {
      setUploadError(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleGenerate = async () => {
    if (!query.trim()) return;
    setGenerating(true);
    setPlanError(null);
    try {
      const res = await generateStudyPlan(query.trim(), days, hours);
      setPlanResult(res);
      setStep("result");
      setActiveDay(1);
    } catch (e: unknown) {
      setPlanError(e instanceof Error ? e.message : "Generation failed");
    } finally {
      setGenerating(false);
    }
  };

  const card: React.CSSProperties = {
    borderRadius: "var(--radius-md)",
    border: "1px solid var(--border)",
    background: "var(--bg-surface)",
    overflow: "hidden",
  };

  return (
    <div style={{ minHeight: "100vh", background: "var(--bg-base)", color: "var(--text-primary)" }}>
      {/* Header */}
      <header style={{ borderBottom: "1px solid var(--border)", background: "var(--bg-surface)" }}>
        <div style={{ maxWidth: 1100, margin: "0 auto", padding: "0 24px", height: 60, display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{ width: 32, height: 32, borderRadius: 8, background: "linear-gradient(135deg, var(--accent-primary), var(--accent-amber))", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 16 }}>🧠</span>
            <span style={{ fontWeight: 700, fontSize: 16, letterSpacing: "-0.02em" }}>StudyPlan <span style={{ color: "var(--accent-primary)" }}>AI</span></span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            <StatusPill info={collectionInfo} />
            {step !== "upload" && (
              <button onClick={() => setStep("upload")} style={{ padding: "5px 12px", borderRadius: 6, border: "1px solid var(--border)", background: "transparent", color: "var(--text-secondary)", fontSize: 13, cursor: "pointer" }}>
                ↑ Upload new
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Step nav */}
      <div style={{ borderBottom: "1px solid var(--border)", background: "var(--bg-surface)" }}>
        <div style={{ maxWidth: 1100, margin: "0 auto", display: "flex", padding: "0 24px" }}>
          {(["upload", "configure", "result"] as Step[]).map((s, i) => {
            const labels = ["1. Upload", "2. Configure", "3. Study Plan"];
            const active = step === s;
            const done = (s === "upload" && (step === "configure" || step === "result")) || (s === "configure" && step === "result");
            return (
              <button
                key={s}
                onClick={() => { if (done || active) setStep(s); }}
                style={{ padding: "12px 20px", border: "none", borderBottom: active ? "2px solid var(--accent-primary)" : "2px solid transparent", background: "transparent", color: active ? "var(--accent-primary)" : done ? "var(--text-secondary)" : "var(--text-muted)", fontSize: 13, fontWeight: active ? 600 : 400, cursor: done || active ? "pointer" : "default" }}
              >
                {done ? "✓ " : ""}{labels[i]}
              </button>
            );
          })}
        </div>
      </div>

      <main style={{ maxWidth: 1100, margin: "0 auto", padding: "40px 24px" }}>

        {/* ── UPLOAD ── */}
        {step === "upload" && (
          <div style={{ maxWidth: 640, margin: "0 auto" }}>
            <h1 style={{ fontSize: 28, fontWeight: 700, letterSpacing: "-0.03em", marginBottom: 8 }}>Upload your study material</h1>
            <p style={{ color: "var(--text-secondary)", marginBottom: 32, fontSize: 15 }}>
              Drop a PDF, TXT, or Markdown file. It will be chunked, embedded with a local model, and stored in Qdrant for semantic retrieval.
            </p>

            <div
              onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
              onDragLeave={() => setDragOver(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              style={{ border: `2px dashed ${dragOver ? "var(--accent-primary)" : file ? "var(--accent-teal)" : "var(--border)"}`, borderRadius: "var(--radius-lg)", padding: "48px 24px", textAlign: "center", cursor: "pointer", background: dragOver ? "rgba(124,106,247,0.06)" : file ? "rgba(45,212,191,0.05)" : "var(--bg-surface)", transition: "all 0.2s" }}
            >
              <input ref={fileInputRef} type="file" accept=".pdf,.txt,.md,.rst" style={{ display: "none" }} onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])} />
              <div style={{ fontSize: 40, marginBottom: 12 }}>{file ? "📄" : "📂"}</div>
              {file ? (
                <>
                  <p style={{ fontWeight: 600, marginBottom: 4 }}>{file.name}</p>
                  <p style={{ color: "var(--text-muted)", fontSize: 13 }}>{(file.size / 1024).toFixed(1)} KB · Click to change</p>
                </>
              ) : (
                <>
                  <p style={{ fontWeight: 600, marginBottom: 4 }}>Drop a file here, or click to browse</p>
                  <p style={{ color: "var(--text-muted)", fontSize: 13 }}>PDF, TXT, MD, RST · max 20 MB</p>
                </>
              )}
            </div>

            {file && (
              <label style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 16, cursor: "pointer", fontSize: 14, color: "var(--text-secondary)" }}>
                <input type="checkbox" checked={clearExisting} onChange={(e) => setClearExisting(e.target.checked)} style={{ accentColor: "var(--accent-primary)", width: 16, height: 16 }} />
                Clear existing index before uploading
              </label>
            )}

            <button
              onClick={handleUpload}
              disabled={!file || uploading}
              style={{ marginTop: 24, width: "100%", padding: "14px 24px", borderRadius: "var(--radius-md)", border: "none", background: !file || uploading ? "var(--bg-hover)" : "linear-gradient(135deg, var(--accent-primary), var(--accent-glow))", color: !file || uploading ? "var(--text-muted)" : "white", fontSize: 15, fontWeight: 600, cursor: !file || uploading ? "not-allowed" : "pointer", display: "flex", alignItems: "center", justifyContent: "center", gap: 8, transition: "all 0.2s" }}
            >
              {uploading ? <><Spinner size={16} color="white" />Processing document…</> : "Upload & Index →"}
            </button>

            {uploadResult && (
              <div style={{ marginTop: 16, padding: "14px 16px", borderRadius: "var(--radius-md)", background: "rgba(45,212,191,0.08)", border: "1px solid rgba(45,212,191,0.2)", color: "var(--accent-teal)", fontSize: 14 }}>
                ✓ {uploadResult.message}
              </div>
            )}
            {uploadError && (
              <div style={{ marginTop: 16, padding: "14px 16px", borderRadius: "var(--radius-md)", background: "rgba(248,113,113,0.08)", border: "1px solid rgba(248,113,113,0.2)", color: "var(--priority-high)", fontSize: 14 }}>
                ✗ {uploadError}
              </div>
            )}

            {collectionInfo && collectionInfo.vectors_count > 0 && (
              <div style={{ marginTop: 32, padding: 16, borderRadius: "var(--radius-md)", border: "1px solid var(--border)", background: "var(--bg-surface)" }}>
                <p style={{ fontSize: 13, color: "var(--text-secondary)", marginBottom: 10 }}>
                  Already indexed: <strong style={{ color: "var(--accent-teal)" }}>{collectionInfo.vectors_count} chunks</strong>
                </p>
                <button onClick={() => setStep("configure")} style={{ padding: "8px 16px", borderRadius: "var(--radius-sm)", border: "1px solid var(--border-light)", background: "transparent", color: "var(--text-primary)", fontSize: 13, cursor: "pointer", fontWeight: 600 }}>
                  Skip upload → Configure plan
                </button>
              </div>
            )}
          </div>
        )}

        {/* ── CONFIGURE ── */}
        {step === "configure" && (
          <div style={{ maxWidth: 640, margin: "0 auto" }}>
            <h1 style={{ fontSize: 28, fontWeight: 700, letterSpacing: "-0.03em", marginBottom: 8 }}>Configure your study plan</h1>
            <p style={{ color: "var(--text-secondary)", marginBottom: 32, fontSize: 15 }}>
              Describe what you want to master. The system will retrieve the most relevant chunks from Qdrant and generate a structured plan with Claude.
            </p>

            <label style={{ display: "block", marginBottom: 28 }}>
              <span style={{ display: "block", fontSize: 13, fontWeight: 600, color: "var(--text-secondary)", marginBottom: 8, textTransform: "uppercase" as const, letterSpacing: "0.08em" }}>Study goal</span>
              <textarea
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="e.g. Master machine learning fundamentals for my mid-term exam"
                rows={3}
                style={{ width: "100%", padding: "14px 16px", borderRadius: "var(--radius-md)", border: `1px solid ${query ? "var(--accent-primary)" : "var(--border)"}`, background: "var(--bg-surface)", color: "var(--text-primary)", fontSize: 15, resize: "vertical" as const, outline: "none", fontFamily: "inherit", transition: "border-color 0.2s" }}
              />
            </label>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20, marginBottom: 28 }}>
              <label>
                <span style={{ display: "block", fontSize: 13, fontWeight: 600, color: "var(--text-secondary)", marginBottom: 8, textTransform: "uppercase" as const, letterSpacing: "0.08em" }}>Days available</span>
                <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 8 }}>
                  <input type="range" min={1} max={30} value={days} onChange={(e) => setDays(Number(e.target.value))} style={{ flex: 1, accentColor: "var(--accent-primary)" }} />
                  <span style={{ minWidth: 40, textAlign: "center", fontWeight: 700, color: "var(--accent-amber)", fontSize: 20 }}>{days}</span>
                </div>
                <ProgressBar value={days} max={30} />
              </label>
              <label>
                <span style={{ display: "block", fontSize: 13, fontWeight: 600, color: "var(--text-secondary)", marginBottom: 8, textTransform: "uppercase" as const, letterSpacing: "0.08em" }}>Hours per day</span>
                <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 8 }}>
                  <input type="range" min={0.5} max={8} step={0.5} value={hours} onChange={(e) => setHours(Number(e.target.value))} style={{ flex: 1, accentColor: "var(--accent-primary)" }} />
                  <span style={{ minWidth: 40, textAlign: "center", fontWeight: 700, color: "var(--accent-amber)", fontSize: 20 }}>{hours}h</span>
                </div>
                <ProgressBar value={hours} max={8} />
              </label>
            </div>

            <div style={{ padding: "16px 20px", borderRadius: "var(--radius-md)", border: "1px solid var(--border)", background: "var(--bg-card)", display: "flex", gap: 32, marginBottom: 28 }}>
              {[
                { label: "Total time", value: `${(days * hours).toFixed(1)}h`, color: "var(--accent-primary)" },
                { label: "Per day", value: `${hours}h`, color: "var(--accent-amber)" },
                { label: "Indexed", value: `${collectionInfo?.vectors_count ?? 0} chunks`, color: "var(--accent-teal)" },
              ].map(({ label, value, color }) => (
                <div key={label}>
                  <p style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 2 }}>{label}</p>
                  <p style={{ fontWeight: 700, fontSize: 18, color }}>{value}</p>
                </div>
              ))}
            </div>

            <button
              onClick={handleGenerate}
              disabled={!query.trim() || generating}
              style={{ width: "100%", padding: "14px 24px", borderRadius: "var(--radius-md)", border: "none", background: !query.trim() || generating ? "var(--bg-hover)" : "linear-gradient(135deg, var(--accent-primary), var(--accent-glow))", color: !query.trim() || generating ? "var(--text-muted)" : "white", fontSize: 15, fontWeight: 600, cursor: !query.trim() || generating ? "not-allowed" : "pointer", display: "flex", alignItems: "center", justifyContent: "center", gap: 8 }}
            >
              {generating ? <><Spinner size={16} color="white" />Retrieving &amp; generating…</> : "Generate Study Plan →"}
            </button>

            {planError && (
              <div style={{ marginTop: 16, padding: "14px 16px", borderRadius: "var(--radius-md)", background: "rgba(248,113,113,0.08)", border: "1px solid rgba(248,113,113,0.2)", color: "var(--priority-high)", fontSize: 14 }}>
                ✗ {planError}
              </div>
            )}
          </div>
        )}

        {/* ── RESULT ── */}
        {step === "result" && planResult && (
          <div>
            {/* Plan header */}
            <div style={{ padding: "24px 28px", borderRadius: "var(--radius-lg)", border: "1px solid var(--border)", background: "linear-gradient(135deg, var(--bg-card) 0%, var(--bg-surface) 100%)", marginBottom: 28 }}>
              <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 16, flexWrap: "wrap" as const }}>
                <div>
                  <p style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 6, textTransform: "uppercase" as const, letterSpacing: "0.08em" }}>Study goal</p>
                  <h2 style={{ fontSize: 22, fontWeight: 700, letterSpacing: "-0.02em", maxWidth: 600 }}>{planResult.plan.goal}</h2>
                </div>
                <div style={{ display: "flex", gap: 12, flexShrink: 0 }}>
                  {[
                    { label: "Topics", value: planResult.plan.total_topics, color: "var(--accent-primary)" },
                    { label: "Hours", value: `${planResult.plan.total_hours}h`, color: "var(--accent-amber)" },
                    { label: "Days", value: planResult.plan.daily_schedule.length, color: "var(--accent-teal)" },
                  ].map(({ label, value, color }) => (
                    <div key={label} style={{ padding: "10px 16px", borderRadius: "var(--radius-md)", background: "var(--bg-base)", border: "1px solid var(--border)", textAlign: "center" as const, minWidth: 64 }}>
                      <p style={{ fontSize: 22, fontWeight: 800, color }}>{value}</p>
                      <p style={{ fontSize: 11, color: "var(--text-muted)", textTransform: "uppercase" as const, letterSpacing: "0.08em" }}>{label}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Two-col */}
            <div style={{ display: "grid", gridTemplateColumns: "1fr 340px", gap: 24, alignItems: "start" }}>
              {/* Topics */}
              <div>
                <h3 style={{ fontSize: 15, fontWeight: 700, marginBottom: 14, color: "var(--text-secondary)" }}>
                  📚 TOPICS ({planResult.plan.total_topics})
                </h3>
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {planResult.plan.topics.map((topic, i) => {
                    const isOpen = expandedTopic === topic.topic;
                    return (
                      <div key={topic.topic} style={{ ...card, border: `1px solid ${isOpen ? "var(--accent-primary)" : "var(--border)"}`, background: isOpen ? "var(--bg-card)" : "var(--bg-surface)", transition: "all 0.2s" }}>
                        <button
                          onClick={() => setExpandedTopic(isOpen ? null : topic.topic)}
                          style={{ width: "100%", padding: "14px 18px", background: "none", border: "none", color: "var(--text-primary)", cursor: "pointer", display: "flex", alignItems: "center", gap: 10, textAlign: "left" as const }}
                        >
                          <span style={{ width: 10, height: 10, borderRadius: "50%", background: priorityColor(topic.priority as Priority), flexShrink: 0 }} />
                          <span style={{ fontSize: 12, fontWeight: 700, color: "var(--text-muted)", minWidth: 22 }}>{String(i + 1).padStart(2, "0")}</span>
                          <span style={{ flex: 1, fontWeight: 600, fontSize: 14 }}>{topic.topic}</span>
                          <span style={{ fontSize: 12, color: "var(--text-muted)", background: "var(--bg-hover)", padding: "2px 8px", borderRadius: 99, flexShrink: 0 }}>{fmtMinutes(topic.suggested_duration_minutes)}</span>
                          <span style={{ fontSize: 11, fontWeight: 600, color: priorityColor(topic.priority as Priority), border: `1px solid ${priorityColor(topic.priority as Priority)}`, padding: "1px 7px", borderRadius: 99, textTransform: "uppercase" as const, letterSpacing: "0.06em", flexShrink: 0 }}>{topic.priority}</span>
                          <span style={{ fontSize: 18, color: "var(--text-muted)", transform: isOpen ? "rotate(90deg)" : "none", transition: "transform 0.2s" }}>›</span>
                        </button>
                        {isOpen && (
                          <div style={{ padding: "0 18px 18px", borderTop: "1px solid var(--border)" }}>
                            <p style={{ fontSize: 14, color: "var(--text-secondary)", lineHeight: 1.7, marginTop: 14, marginBottom: 16 }}>{topic.summary}</p>
                            <p style={{ fontSize: 11, fontWeight: 700, color: "var(--text-muted)", textTransform: "uppercase" as const, letterSpacing: "0.08em", marginBottom: 8 }}>Key concepts</p>
                            <div style={{ display: "flex", flexWrap: "wrap" as const, gap: 6 }}>
                              {topic.key_concepts.map((kc) => (
                                <span key={kc} style={{ fontSize: 12, padding: "3px 10px", borderRadius: 99, background: "rgba(124,106,247,0.12)", color: "var(--accent-primary)", border: "1px solid rgba(124,106,247,0.2)" }}>{kc}</span>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Right sidebar */}
              <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
                {/* Daily schedule */}
                <div style={card}>
                  <div style={{ padding: "14px 18px", borderBottom: "1px solid var(--border)", fontWeight: 700, fontSize: 14 }}>📅 Daily Schedule</div>
                  <div style={{ display: "flex", flexWrap: "wrap" as const, gap: 4, padding: "10px 12px", borderBottom: "1px solid var(--border)" }}>
                    {planResult.plan.daily_schedule.map((d) => (
                      <button key={d.day} onClick={() => setActiveDay(d.day)} style={{ padding: "4px 9px", border: "none", borderRadius: 6, background: activeDay === d.day ? "var(--accent-primary)" : "transparent", color: activeDay === d.day ? "white" : "var(--text-muted)", fontSize: 12, fontWeight: activeDay === d.day ? 700 : 400, cursor: "pointer" }}>
                        D{d.day}
                      </button>
                    ))}
                  </div>
                  {planResult.plan.daily_schedule.filter((d) => d.day === activeDay).map((d) => (
                    <div key={d.day} style={{ padding: 14 }}>
                      <p style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 10, fontWeight: 600 }}>Day {d.day} · {fmtMinutes(d.total_minutes)}</p>
                      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        {d.topics.length > 0 ? d.topics.map((t, i) => (
                          <div key={i} style={{ display: "flex", alignItems: "center", gap: 8, padding: "7px 10px", borderRadius: "var(--radius-sm)", background: "var(--bg-base)", fontSize: 13 }}>
                            <span style={{ color: "var(--accent-primary)", fontWeight: 700, fontSize: 11, minWidth: 16 }}>{i + 1}.</span>{t}
                          </div>
                        )) : <p style={{ color: "var(--text-muted)", fontSize: 13 }}>Rest day</p>}
                      </div>
                    </div>
                  ))}
                </div>

                {/* Study tips */}
                {planResult.plan.study_tips.length > 0 && (
                  <div style={card}>
                    <div style={{ padding: "14px 18px", borderBottom: "1px solid var(--border)", fontWeight: 700, fontSize: 14 }}>💡 Study Tips</div>
                    <div style={{ padding: 14, display: "flex", flexDirection: "column", gap: 10 }}>
                      {planResult.plan.study_tips.map((tip, i) => (
                        <div key={i} style={{ display: "flex", gap: 8, fontSize: 13, color: "var(--text-secondary)", lineHeight: 1.6 }}>
                          <span style={{ color: "var(--accent-amber)", flexShrink: 0, fontWeight: 700 }}>{i + 1}.</span>{tip}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Retrieved chunks */}
                <details style={card}>
                  <summary style={{ padding: "14px 18px", fontWeight: 700, fontSize: 14, cursor: "pointer", listStyle: "none", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                    🔍 Source chunks ({planResult.retrieved_chunks.length})
                    <span style={{ color: "var(--text-muted)", fontWeight: 400, fontSize: 12 }}>expand</span>
                  </summary>
                  <div style={{ borderTop: "1px solid var(--border)", padding: 12, display: "flex", flexDirection: "column", gap: 8, maxHeight: 300, overflowY: "auto" as const }}>
                    {planResult.retrieved_chunks.map((c) => (
                      <div key={c.id} style={{ padding: "9px 11px", borderRadius: "var(--radius-sm)", background: "var(--bg-base)", fontSize: 12 }}>
                        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 5 }}>
                          <span style={{ color: "var(--text-muted)" }}>{c.source} · #{c.chunk_index}</span>
                          <span style={{ color: c.score > 0.7 ? "var(--accent-teal)" : c.score > 0.4 ? "var(--accent-amber)" : "var(--text-muted)", fontWeight: 700 }}>{(c.score * 100).toFixed(0)}%</span>
                        </div>
                        <p style={{ color: "var(--text-secondary)", lineHeight: 1.55, display: "-webkit-box", WebkitLineClamp: 3, WebkitBoxOrient: "vertical" as const, overflow: "hidden" }}>{c.text}</p>
                      </div>
                    ))}
                  </div>
                </details>

                <button onClick={() => { setStep("configure"); setPlanResult(null); setQuery(""); }} style={{ padding: 12, borderRadius: "var(--radius-md)", border: "1px solid var(--border)", background: "transparent", color: "var(--text-secondary)", fontSize: 13, cursor: "pointer", fontWeight: 600 }}>
                  ← Generate a different plan
                </button>
              </div>
            </div>
          </div>
        )}
      </main>

      <footer style={{ borderTop: "1px solid var(--border)", padding: "14px 24px", textAlign: "center" as const, fontSize: 12, color: "var(--text-muted)" }}>
        StudyPlan AI · Chunk → Embed → Qdrant → Retrieve → Plan
      </footer>
    </div>
  );
}
