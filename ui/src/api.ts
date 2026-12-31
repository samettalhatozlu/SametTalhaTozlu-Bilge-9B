export type AgentEvent =
  | { type: "tool_call"; seq: number; step: number; name: string; arguments: Record<string, unknown>; needs_approval: boolean; dry_run: boolean }
  | { type: "approval_required"; seq: number; approval_id: string; name: string; arguments: Record<string, unknown>; overwrites: boolean }
  | { type: "approval_result"; seq: number; approval_id: string; approved: boolean }
  | { type: "tool_result"; seq: number; step: number; name: string; cancelled: boolean; is_error?: boolean; output: string }
  | { type: "final"; seq: number; text: string; source?: Source; links?: Source[] }
  | { type: "error"; seq: number; message: string }
  | { type: "stopped"; seq: number };

/** Where an internet answer came from. */
export interface Source {
  label: string;
  url: string;
}

export interface Info {
  name: string;
  version: string;
  attribution: string;
  backend: "omlx" | "mlx" | "ollama";
  model: string;
  workspace: string;
  writes_enabled: boolean;
  mutating_tools: string[];
  busy: boolean;
}

export interface FileEntry {
  path: string;
  type: "file" | "dir";
  size_bytes?: number;
}

export interface FolderListing {
  path: string;
  name: string;
  parent: string | null;
  selectable: boolean;
  reason: string | null;
  folders: { name: string; path: string }[];
}

export interface HistoryMessage {
  role: "user" | "assistant";
  content: string;
}

export interface ChatSummary {
  id: string;
  title: string;
  workspace: string;
  updated: number;
}

async function json<T>(res: Response): Promise<T> {
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error((body as { error?: string }).error ?? `HTTP ${res.status}`);
  return body as T;
}

export const getInfo = () => fetch("/api/info").then((r) => json<Info>(r));

export const getFiles = () =>
  fetch("/api/files").then((r) => json<{ entries: FileEntry[] }>(r)).then((b) => b.entries ?? []);

export const browseFolders = (path?: string) =>
  fetch(`/api/folders${path ? `?path=${encodeURIComponent(path)}` : ""}`).then((r) => json<FolderListing>(r));

export const changeWorkspace = (path: string) =>
  fetch("/api/workspace", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path }),
  }).then((r) => json<Info>(r));

export const sendMessage = (message: string, history: HistoryMessage[], online: boolean) =>
  fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, history, online }),
  }).then((r) => json<{ task_id: string }>(r));

export const decide = (taskId: string, approvalId: string, approved: boolean) =>
  fetch(`/api/tasks/${taskId}/approval`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ approval_id: approvalId, approved }),
  }).then((r) => json<{ ok: boolean }>(r));

/** Streams a task's events; resolves when the task ends. */
export function streamEvents(taskId: string, onEvent: (e: AgentEvent) => void): Promise<void> {
  return new Promise((resolve) => {
    const es = new EventSource(`/api/tasks/${taskId}/events`);
    es.onmessage = (m) => {
      const ev = JSON.parse(m.data) as AgentEvent;
      onEvent(ev);
      if (ev.type === "final" || ev.type === "error" || ev.type === "stopped") {
        es.close();
        resolve();
      }
    };
    es.onerror = () => {
      es.close();
      onEvent({ type: "error", seq: -1, message: "Bağlantı koptu (program yeniden başlatılmış veya kapanmış olabilir). Mesajınızı tekrar gönderin." });
      resolve();
    };
  });
}

export const TOOL_LABELS: Record<string, string> = {
  list_files: "Dosyalar listelendi",
  read_text_file: "Dosya okundu",
  search_files: "Dosyalarda arandı",
  get_workspace_summary: "Klasör incelendi",
  calculate: "Hesaplandı",
  create_folder: "Klasör oluştur",
  move_file: "Dosya taşı",
  write_note: "Not yaz",
  internet: "İnternete bakıldı",
};

const post = (url: string, body: unknown) =>
  fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const stopTask = (taskId: string) => post(`/api/tasks/${taskId}/stop`, {}).then((r) => json<{ ok: boolean }>(r));

export const listChats = () =>
  fetch("/api/chats").then((r) => json<{ chats: ChatSummary[] }>(r)).then((b) => b.chats);

export const getChat = <T>(id: string) => fetch(`/api/chats/${id}`).then((r) => json<ChatSummary & { turns: T[] }>(r));

export const saveChat = (id: string, workspace: string, turns: unknown[]) =>
  post("/api/chats", { id, workspace, turns }).then((r) => json<{ ok: boolean }>(r));

export const deleteChat = (id: string) => post(`/api/chats/${id}/delete`, {}).then((r) => json<{ ok: boolean }>(r));
