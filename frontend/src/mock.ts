// Mock de l'API, actif uniquement avec VITE_MOCK=1 (voir src/api.ts). Permet de
// vérifier toute l'interface sans backend : authentification, options, un job qui
// diffuse de faux logs pendant environ 8 secondes, et un historique de démonstration.
import { ApiError } from "./apiError";
import type {
  HistoryDetail,
  HistoryItem,
  JobResult,
  JobStatus,
  LogEntry,
  LogLevel,
  Options,
} from "./types";
import type { JobEventHandlers, JobEventSource } from "./api";

const MOCK_CODE = "1234";

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function uuid(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `mock-${Math.random().toString(36).slice(2)}-${Date.now()}`;
}

// --- Authentification -------------------------------------------------

// Simule le cookie de session : stocké en sessionStorage (pas de vrai cookie
// HttpOnly disponible côté mock) pour survivre au rechargement déclenché après
// la connexion, mais réinitialisé à chaque nouvelle session d'onglet, ce qui
// permet de revoir l'écran de code d'accès à chaque démarrage du mock.
const MOCK_AUTH_KEY = "svai-mock-authed";

function isAuthed(): boolean {
  try {
    return sessionStorage.getItem(MOCK_AUTH_KEY) === "1";
  } catch {
    return true; // stockage indisponible : on ne bloque pas la démo
  }
}

function setAuthed(value: boolean) {
  try {
    if (value) sessionStorage.setItem(MOCK_AUTH_KEY, "1");
    else sessionStorage.removeItem(MOCK_AUTH_KEY);
  } catch {
    // ignoré si le stockage est indisponible
  }
}

function requireAuth() {
  if (!isAuthed()) throw new ApiError(401, "Authentification requise.");
}

let attempts = 0;
let windowStart = 0;

export async function mockLogin(code: string): Promise<{ ok: true }> {
  await delay(250);
  const now = Date.now();
  if (now - windowStart > 60_000) {
    attempts = 0;
    windowStart = now;
  }
  attempts += 1;
  if (attempts > 5) {
    throw new ApiError(429, "Trop d'essais, réessaie dans quelques secondes.", 30);
  }
  if (code === MOCK_CODE) {
    attempts = 0;
    setAuthed(true);
    return { ok: true };
  }
  throw new ApiError(401, "Code incorrect");
}

export async function mockLogout(): Promise<{ ok: true }> {
  await delay(100);
  setAuthed(false);
  return { ok: true };
}

// --- Options / plafonds d'usage -----------------------------------------

const MOCK_DAILY_LIMIT = 5;
const MOCK_MAX_DURATION_MIN = 90;
let quotaRemaining = MOCK_DAILY_LIMIT;

export async function mockOptions(): Promise<Options> {
  await delay(150);
  requireAuth();
  return {
    daily_limit: MOCK_DAILY_LIMIT,
    quota_remaining: quotaRemaining,
    max_duration_min: MOCK_MAX_DURATION_MIN,
    styles: [
      { id: "Distill Wisdom", label: "Extraire la sagesse" },
      { id: "Summarization", label: "Résumé" },
      { id: "Only grammar correction with highlights", label: "Correction et surlignage" },
      { id: "Questions and answers", label: "Questions et réponses" },
      { id: "Essay Writing in Paul Graham Style", label: "Essai façon Paul Graham" },
      { id: "Research", label: "Recherche" },
      { id: "Fact Checker", label: "Vérification des faits" },
      { id: "Tutorial", label: "Tutoriel" },
      { id: "Reflections", label: "Réflexions" },
      { id: "Mermaid Diagram", label: "Diagramme Mermaid" },
      { id: "Distill Wisdom with diagrams", label: "Sagesse avec diagrammes" },
    ],
    default_style: "Summarization",
    languages: [
      { code: "fr", label: "Français" },
      { code: "en", label: "English" },
    ],
    default_language: "fr",
    max_upload_mb: 300,
    upload_extensions: [
      ".mp4",
      ".mkv",
      ".webm",
      ".mov",
      ".mp3",
      ".wav",
      ".m4a",
      ".ogg",
      ".flac",
      ".txt",
      ".md",
      ".vtt",
      ".srt",
    ],
  };
}

// --- Jobs -----------------------------------------------------------------

interface JobState {
  id: string;
  status: JobStatus;
  source_label: string;
  style: string;
  created_at: string;
  logs: LogEntry[];
  result: JobResult | null;
  error: string | null;
  error_code: string | null;
}

const jobs = new Map<string, JobState>();
const listeners = new Map<string, Set<JobEventHandlers>>();

function emitLog(id: string, message: string, status: LogLevel) {
  const job = jobs.get(id);
  if (!job) return;
  const log: LogEntry = { message, status, ts: new Date().toISOString() };
  job.logs.push(log);
  listeners.get(id)?.forEach((l) => l.onLog(log));
}

function emitStatus(id: string, status: JobStatus) {
  const job = jobs.get(id);
  if (!job) return;
  job.status = status;
  listeners.get(id)?.forEach((l) => l.onStatus(status));
}

function emitDone(id: string, result: JobResult) {
  const job = jobs.get(id);
  if (!job) return;
  job.result = result;
  job.status = "done";
  listeners.get(id)?.forEach((l) => l.onDone(result));
}

function emitError(id: string, error: string, code?: string) {
  const job = jobs.get(id);
  if (!job) return;
  job.error = error;
  job.error_code = code ?? null;
  job.status = "error";
  listeners.get(id)?.forEach((l) => l.onError(error, code));
}

const MOCK_SUMMARY = `# Les secrets d'une bonne nuit de sommeil

Cette vidéo explore **trois leviers simples** pour mieux dormir, validés par plusieurs études citées par l'intervenant.

## Points clés

- Se coucher et se lever à des horaires réguliers, même le week-end.
- Éviter les écrans dans l'heure qui précède le coucher : la lumière bleue retarde la sécrétion de mélatonine.
- Garder la chambre fraîche (autour de 18°C) et plongée dans le noir.

## Et la caféine ?

| Moment de la prise | Effet sur le sommeil |
| --- | --- |
| Matin | Négligeable |
| Après 14 h | Allonge le délai d'endormissement |
| Après 18 h | Réduit nettement le sommeil profond |

## Petit schéma du cycle de sommeil

\`\`\`mermaid
graph LR
  A[Endormissement] --> B[Sommeil léger]
  B --> C[Sommeil profond]
  C --> D[Sommeil paradoxal]
  D --> B
\`\`\`

> « Le sommeil n'est pas une perte de temps, c'est le moment où le cerveau fait le ménage. »

En résumé : routine stable, obscurité, fraîcheur, et une vigilance sur la caféine en fin de journée.
`;

const MOCK_TRANSCRIPT = `Bonjour à tous et bienvenue dans cette nouvelle vidéo. Aujourd'hui on va parler d'un sujet qui concerne
absolument tout le monde : le sommeil. On entend beaucoup de choses, parfois contradictoires, alors j'ai eu envie de
reprendre les études sérieuses sur le sujet pour en tirer trois conseils simples à appliquer dès ce soir...

(Transcription complète raccourcie pour la démonstration.)`;

// Déclencheurs de test manuels pour vérifier les cas d'erreur sans backend :
// coller/choisir une source dont le nom contient "long" simule une vidéo trop
// longue (code "too_long"), et "erreur"/"error" simule un échec générique.
function scheduleTimeline(id: string, sourceLabel: string) {
  const lower = sourceLabel.toLowerCase();
  const triggerTooLong = lower.includes("long");
  const triggerError = !triggerTooLong && /erreur|error/.test(lower);

  setTimeout(() => emitStatus(id, "running"), 300);
  setTimeout(() => emitLog(id, "Mise en file d'attente", "INFO"), 250);
  setTimeout(() => emitLog(id, "Récupération de la vidéo en cours", "PROCESSING"), 900);
  setTimeout(() => emitLog(id, "Vidéo récupérée avec succès", "SUCCESS"), 2100);

  if (triggerTooLong) {
    setTimeout(() => emitLog(id, "Vérification de la durée de la vidéo", "PROCESSING"), 2500);
    setTimeout(
      () => emitError(id, `Vidéo trop longue (plus de ${MOCK_MAX_DURATION_MIN} min).`, "too_long"),
      3400,
    );
    return;
  }
  if (triggerError) {
    setTimeout(() => emitLog(id, "Transcription audio en cours", "PROCESSING"), 2500);
    setTimeout(() => emitError(id, "Une erreur inattendue est survenue pendant le traitement."), 3600);
    return;
  }

  setTimeout(() => emitLog(id, "Transcription audio en cours", "PROCESSING"), 2500);
  setTimeout(() => emitLog(id, "Transcription terminée", "SUCCESS"), 4400);
  setTimeout(() => emitLog(id, "Génération du résumé en cours", "PROCESSING"), 4800);
  setTimeout(() => emitLog(id, "Résumé prêt", "SUCCESS"), 7000);
  setTimeout(() => {
    if (MOCK_DAILY_LIMIT > 0) quotaRemaining = Math.max(0, quotaRemaining - 1);
    emitDone(id, {
      title: "Les secrets d'une bonne nuit de sommeil",
      summary: MOCK_SUMMARY,
      transcript: MOCK_TRANSCRIPT,
      history_id: uuid(),
    });
  }, 7600);
}

export async function mockCreateJob(input: {
  url?: string;
  file?: File;
  style: string;
  language: string;
}): Promise<{ id: string; status: string }> {
  await delay(200);
  requireAuth();
  if (MOCK_DAILY_LIMIT > 0 && quotaRemaining <= 0) {
    throw new ApiError(429, "Limite du jour atteinte, réessaie demain.", undefined, "daily_limit");
  }
  // Déclencheurs de test pour les erreurs 400/413 (mêmes messages que le backend) :
  // un lien contenant "interne"/"localhost" simule une adresse refusée, un
  // fichier qui dépasse la taille max simule un 413.
  if (input.url && /interne|localhost/i.test(input.url)) {
    throw new ApiError(400, "Ce lien pointe vers une adresse interne, il est refusé.");
  }
  if (input.file && input.file.size > 300 * 1024 * 1024) {
    throw new ApiError(413, "Fichier trop volumineux (maximum 300 Mo).");
  }
  const id = uuid();
  const sourceLabel = input.file ? input.file.name : (input.url ?? "");
  const job: JobState = {
    id,
    status: "queued",
    source_label: sourceLabel,
    style: input.style,
    created_at: new Date().toISOString(),
    logs: [],
    result: null,
    error: null,
    error_code: null,
  };
  jobs.set(id, job);
  scheduleTimeline(id, sourceLabel);
  return { id, status: "queued" };
}

export async function mockFetchJob(id: string) {
  await delay(120);
  requireAuth();
  const job = jobs.get(id);
  if (!job) throw new ApiError(404, "Job introuvable.");
  return { ...job, logs: [...job.logs] };
}

export async function mockOpenEvents(
  id: string,
  since: number,
  handlers: JobEventHandlers,
): Promise<JobEventSource> {
  const job = jobs.get(id);
  if (!job) {
    handlers.onError("Job introuvable.");
    return { close: () => {} };
  }
  job.logs.slice(since).forEach((log) => handlers.onLog(log));
  if (job.status === "done" && job.result) {
    handlers.onDone(job.result);
  } else if (job.status === "error" && job.error) {
    handlers.onError(job.error, job.error_code ?? undefined);
  }
  let set = listeners.get(id);
  if (!set) {
    set = new Set();
    listeners.set(id, set);
  }
  set.add(handlers);
  return {
    close: () => {
      listeners.get(id)?.delete(handlers);
    },
  };
}

// --- Historique -------------------------------------------------------

async function demoHistory(): Promise<HistoryItem[]> {
  const now = Date.now();
  return [
    {
      id: "h1",
      title: "Les secrets d'une bonne nuit de sommeil",
      source: "youtube.com/watch?v=demo1",
      created_at: new Date(now - 2 * 3_600_000).toISOString(),
      preview: "Trois leviers simples pour mieux dormir, validés par plusieurs études.",
    },
    {
      id: "h2",
      title: "Comprendre les grands modèles de langage en 10 minutes",
      source: "youtube.com/watch?v=demo2",
      created_at: new Date(now - 28 * 3_600_000).toISOString(),
      preview: "Un tour d'horizon simple des LLM, sans jargon inutile.",
    },
    {
      id: "h3",
      title: "Recette de la tarte aux pommes de grand-mère",
      source: "tarte-aux-pommes.mp4",
      created_at: new Date(now - 5 * 24 * 3_600_000).toISOString(),
      preview: "Une recette familiale transmise de génération en génération.",
    },
    {
      id: "h4",
      title: "Les bases du jardinage en appartement",
      source: "youtube.com/watch?v=demo4",
      created_at: new Date(now - 18 * 24 * 3_600_000).toISOString(),
      preview: "Quelles plantes choisir et comment les entretenir sur un petit balcon.",
    },
  ];
}

export async function mockHistory(): Promise<HistoryItem[]> {
  await delay(150);
  requireAuth();
  return demoHistory();
}

export async function mockHistoryDetail(id: string): Promise<HistoryDetail> {
  await delay(150);
  requireAuth();
  const items = await demoHistory();
  const item = items.find((i) => i.id === id) ?? items[0];
  return {
    id: item.id,
    title: item.title,
    source: item.source,
    created_at: item.created_at,
    summary: MOCK_SUMMARY,
  };
}
