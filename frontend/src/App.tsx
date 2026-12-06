import { useCallback, useEffect, useRef, useState } from "react";
import {
  createJobFromFile,
  createJobFromUrl,
  fetchHistory,
  fetchHistoryDetail,
  fetchJob,
  fetchOptions,
  openJobEvents,
  type JobEventSource,
} from "./api";
import { ApiError } from "./apiError";
import type { HistoryItem, Job, JobResult, JobStatus, LogEntry, Options, ProgressStep } from "./types";
import { stepFromMessage } from "./utils/progress";
import { extractUrl, fileExtension } from "./utils/url";
import { describeJobError } from "./utils/errors";
import { useTheme } from "./hooks/useTheme";
import { AccessScreen } from "./components/AccessScreen";
import { IconRail } from "./components/IconRail";
import { ThemeSwitch } from "./components/ThemeSwitch";
import { GreetingCard } from "./components/GreetingCard";
import { CentralInput } from "./components/CentralInput";
import { StyleTiles } from "./components/StyleTiles";
import { ProgressHex } from "./components/ProgressHex";
import { ResultCard } from "./components/ResultCard";
import { ErrorCard } from "./components/ErrorCard";
import { StatsTiles } from "./components/StatsTiles";
import { HistoryList } from "./components/HistoryList";
import { DropOverlay } from "./components/DropOverlay";
import { Confetti } from "./components/Confetti";
import { Toast } from "./components/Toast";

const JOB_KEY = "svai-job-id";
const CELEBRATED_KEY = "svai-celebrated";

type View = "home" | "history";

interface LaunchParams {
  url?: string;
  file?: File;
  style: string;
  language: string;
}

export default function App() {
  const { theme, applyTheme } = useTheme();
  const [authed, setAuthed] = useState<boolean | null>(null);
  const [options, setOptions] = useState<Options | null>(null);
  const [view, setView] = useState<View>("home");

  const [url, setUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [style, setStyle] = useState("");
  const [language, setLanguage] = useState("fr");
  const [launching, setLaunching] = useState(false);

  const [job, setJob] = useState<Job | null>(null);
  const [progressStep, setProgressStep] = useState<ProgressStep>(0);
  const [lastMessage, setLastMessage] = useState<string | null>(null);

  const [detail, setDetail] = useState<{ title: string; summary: string; transcript: string | null } | null>(
    null,
  );

  const [history, setHistory] = useState<HistoryItem[] | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [confettiKey, setConfettiKey] = useState(0);
  // Message convivial quand POST /api/jobs refuse à cause du plafond du jour
  // (429, code "daily_limit") : distinct de l'écran du code d'accès.
  const [launchError, setLaunchError] = useState<string | null>(null);

  const eventsRef = useRef<JobEventSource | null>(null);
  const lastLaunchRef = useRef<LaunchParams | null>(null);

  const handleUnauthorized = useCallback(() => {
    setAuthed(false);
  }, []);

  const refreshHistory = useCallback(async () => {
    try {
      const items = await fetchHistory();
      setHistory(items);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) handleUnauthorized();
    }
  }, [handleUnauthorized]);

  // Après chaque job terminé, on relit /api/options pour rafraîchir
  // quota_remaining (le reste ne change pas en cours de session).
  const refreshOptions = useCallback(async () => {
    try {
      const opts = await fetchOptions();
      setOptions(opts);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) handleUnauthorized();
    }
  }, [handleUnauthorized]);

  const subscribeToJob = useCallback(
    async (id: string, since: number) => {
      eventsRef.current?.close();
      eventsRef.current = await openJobEvents(id, since, {
        onLog: (log: LogEntry) => {
          setJob((prev) => (prev && prev.id === id ? { ...prev, logs: [...prev.logs, log] } : prev));
          setLastMessage(log.message);
          const step = stepFromMessage(log.message);
          if (step) setProgressStep((prev) => (step > prev ? step : prev));
        },
        onStatus: (status: JobStatus) => {
          setJob((prev) => (prev && prev.id === id ? { ...prev, status } : prev));
        },
        onDone: (result: JobResult) => {
          setJob((prev) => (prev && prev.id === id ? { ...prev, status: "done", result } : prev));
          setDetail({ title: result.title, summary: result.summary, transcript: result.transcript });
          setProgressStep(4);
          eventsRef.current = null;
          let alreadyCelebrated = false;
          try {
            alreadyCelebrated = sessionStorage.getItem(CELEBRATED_KEY) === "1";
          } catch {
            // stockage indisponible
          }
          if (!alreadyCelebrated) {
            try {
              sessionStorage.setItem(CELEBRATED_KEY, "1");
            } catch {
              // ignoré si indisponible
            }
            setConfettiKey((k) => k + 1);
          }
          void refreshHistory();
          void refreshOptions();
        },
        onError: (error: string, code?: string) => {
          setJob((prev) =>
            prev && prev.id === id ? { ...prev, status: "error", error, error_code: code ?? null } : prev,
          );
          eventsRef.current = null;
        },
      });
    },
    [refreshHistory, refreshOptions],
  );

  const restoreJob = useCallback(async () => {
    let id: string | null = null;
    try {
      id = localStorage.getItem(JOB_KEY);
    } catch {
      id = null;
    }
    if (!id) return;
    try {
      const snapshot = await fetchJob(id);
      setJob(snapshot);
      let maxStep: ProgressStep = 0;
      for (const log of snapshot.logs) {
        const step = stepFromMessage(log.message);
        if (step && step > maxStep) maxStep = step;
      }
      if (snapshot.status === "done") maxStep = 4;
      setProgressStep(maxStep);
      setLastMessage(snapshot.logs.at(-1)?.message ?? null);
      if (snapshot.status === "done" && snapshot.result) {
        setDetail({
          title: snapshot.result.title,
          summary: snapshot.result.summary,
          transcript: snapshot.result.transcript,
        });
      } else if (snapshot.status === "queued" || snapshot.status === "running") {
        void subscribeToJob(id, snapshot.logs.length);
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        try {
          localStorage.removeItem(JOB_KEY);
        } catch {
          // ignoré
        }
        setToast("Le suivi précédent a été perdu après un redémarrage du serveur.");
      } else if (err instanceof ApiError && err.status === 401) {
        handleUnauthorized();
      }
    }
  }, [handleUnauthorized, subscribeToJob]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const opts = await fetchOptions();
        if (cancelled) return;
        setOptions(opts);
        setStyle(opts.default_style);
        setLanguage(opts.default_language);
        setAuthed(true);
        void refreshHistory();
        void restoreJob();
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 401) {
          setAuthed(false);
        } else {
          setAuthed(true);
          setToast("Impossible de contacter le serveur.");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    return () => {
      eventsRef.current?.close();
    };
  }, []);

  // Ctrl+V n'importe où (hors champ de saisie) : détecte un lien et le propose.
  useEffect(() => {
    function onPaste(e: ClipboardEvent) {
      const active = document.activeElement as HTMLElement | null;
      const tag = active?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || active?.isContentEditable) return;
      const text = e.clipboardData?.getData("text") ?? "";
      const found = extractUrl(text);
      if (found) {
        setView("home");
        setFile(null);
        setUrl(found);
        setToast("Lien détecté : appuie sur Entrée ou clique sur Résumer.");
      }
    }
    document.addEventListener("paste", onPaste);
    return () => document.removeEventListener("paste", onPaste);
  }, []);

  // Glisser-déposer un fichier n'importe où sur la page.
  useEffect(() => {
    let counter = 0;
    function hasFiles(e: DragEvent) {
      return Array.from(e.dataTransfer?.types ?? []).includes("Files");
    }
    function onDragEnter(e: DragEvent) {
      if (!hasFiles(e)) return;
      counter += 1;
      setDragActive(true);
    }
    function onDragOver(e: DragEvent) {
      if (hasFiles(e)) e.preventDefault();
    }
    function onDragLeave() {
      counter = Math.max(0, counter - 1);
      if (counter === 0) setDragActive(false);
    }
    function onDrop(e: DragEvent) {
      if (!hasFiles(e)) return;
      e.preventDefault();
      counter = 0;
      setDragActive(false);
      const dropped = e.dataTransfer?.files?.[0];
      if (dropped) {
        setView("home");
        setFile(dropped);
        setUrl("");
      }
    }
    window.addEventListener("dragenter", onDragEnter);
    window.addEventListener("dragover", onDragOver);
    window.addEventListener("dragleave", onDragLeave);
    window.addEventListener("drop", onDrop);
    return () => {
      window.removeEventListener("dragenter", onDragEnter);
      window.removeEventListener("dragover", onDragOver);
      window.removeEventListener("dragleave", onDragLeave);
      window.removeEventListener("drop", onDrop);
    };
  }, []);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 4200);
    return () => clearTimeout(t);
  }, [toast]);

  async function launch(params: LaunchParams) {
    if (!options) return;
    if (params.file) {
      const ext = fileExtension(params.file.name);
      if (!options.upload_extensions.includes(ext)) {
        setToast(`Extension non prise en charge (${ext || "inconnue"}).`);
        return;
      }
      const maxBytes = options.max_upload_mb * 1024 * 1024;
      if (params.file.size > maxBytes) {
        setToast(`Fichier trop volumineux (maximum ${options.max_upload_mb} Mo).`);
        return;
      }
    } else if (!params.url?.trim()) {
      return;
    }

    lastLaunchRef.current = params;
    setLaunching(true);
    setDetail(null);
    setLaunchError(null);
    setProgressStep(0);
    setLastMessage(null);
    try {
      const res = params.file
        ? await createJobFromFile(params.file, params.style, params.language)
        : await createJobFromUrl(params.url!.trim(), params.style, params.language);
      try {
        localStorage.setItem(JOB_KEY, res.id);
      } catch {
        // ignoré si stockage indisponible
      }
      const initialJob: Job = {
        id: res.id,
        status: "queued",
        source_label: params.file ? params.file.name : (params.url?.trim() ?? ""),
        style: params.style,
        created_at: new Date().toISOString(),
        logs: [],
        result: null,
        error: null,
        error_code: null,
      };
      setJob(initialJob);
      setUrl("");
      setFile(null);
      void subscribeToJob(res.id, 0);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 401) {
          handleUnauthorized();
        } else if (err.status === 429 && err.code === "daily_limit") {
          setLaunchError("Limite du jour atteinte, réessaie demain.");
        } else {
          setToast(err.detail ?? "Impossible de lancer le résumé.");
        }
      } else {
        setToast("Impossible de lancer le résumé.");
      }
    } finally {
      setLaunching(false);
    }
  }

  function handleSubmit() {
    void launch({ url: url || undefined, file: file ?? undefined, style, language });
  }

  function handleRetry() {
    const params = lastLaunchRef.current;
    if (params) void launch(params);
  }

  async function openHistoryItem(id: string) {
    try {
      const item = await fetchHistoryDetail(id);
      setView("home");
      setJob(null);
      setDetail({ title: item.title, summary: item.summary, transcript: null });
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) handleUnauthorized();
      else setToast("Impossible de récupérer ce résumé.");
    }
  }

  if (authed === null) {
    return (
      <div className="boot-screen" aria-busy="true">
        <div className="boot-spinner" aria-hidden="true" />
      </div>
    );
  }

  if (authed === false) {
    return <AccessScreen onSuccess={() => window.location.reload()} />;
  }

  const showProgress = job !== null && job.status !== "done" && job.status !== "error";
  const showError = job?.status === "error";

  return (
    <div className="app-shell">
      <div className="starfield" aria-hidden="true" />
      <div className="halo" aria-hidden="true" />
      <IconRail view={view} onNavigate={setView} theme={theme} applyTheme={applyTheme} />
      <main className="content">
        <div className="content__topbar">
          <ThemeSwitch theme={theme} applyTheme={applyTheme} variant="full" />
        </div>

        {view === "home" && (
          <div className="dashboard-grid">
            <GreetingCard />
            {options && (
              <CentralInput
                url={url}
                onUrlChange={(value) => {
                  setUrl(value);
                  if (value) setFile(null);
                }}
                file={file}
                onFileChange={setFile}
                onSubmit={handleSubmit}
                busy={launching}
                acceptExtensions={options.upload_extensions}
                dailyLimit={options.daily_limit}
                quotaRemaining={options.quota_remaining}
                maxDurationMin={options.max_duration_min}
              />
            )}
            {options && (
              <StyleTiles
                styles={options.styles}
                selected={style}
                onSelect={setStyle}
                languages={options.languages}
                language={language}
                onLanguageChange={setLanguage}
              />
            )}
            {showProgress && <ProgressHex step={progressStep} message={lastMessage} />}
            {showError && (
              <ErrorCard
                message={describeJobError(job?.error, job?.error_code, options?.max_duration_min)}
                onRetry={handleRetry}
              />
            )}
            {launchError && <ErrorCard message={launchError} />}
            {detail && !showProgress && (
              <ResultCard
                title={detail.title}
                summary={detail.summary}
                transcript={detail.transcript}
                theme={theme}
              />
            )}
            <StatsTiles history={history} />
          </div>
        )}

        {view === "history" && <HistoryList items={history} onOpen={openHistoryItem} />}
      </main>
      <DropOverlay visible={dragActive} />
      <Confetti trigger={confettiKey} />
      {toast && <Toast message={toast} onDismiss={() => setToast(null)} />}
    </div>
  );
}
