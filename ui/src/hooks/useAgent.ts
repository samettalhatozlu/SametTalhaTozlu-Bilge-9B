import { useCallback, useEffect, useState } from "react";
import {
  AgentEvent,
  FileEntry,
  HistoryMessage,
  Info,
  Source,
  changeWorkspace,
  decide,
  getChat,
  getFiles,
  getInfo,
  saveChat,
  sendMessage,
  stopTask,
  streamEvents,
} from "../api";

export interface Step {
  key: string;
  name: string;
  args: Record<string, unknown>;
  dryRun: boolean;
  status: "running" | "waiting" | "rejected" | "done" | "error";
  approved?: boolean;
  output?: string;
}

export interface Approval {
  id: string;
  name: string;
  args: Record<string, unknown>;
  overwrites: boolean;
  sending: boolean;
}

export interface Turn {
  id: string;
  taskId?: string;
  user: string;
  steps: Step[];
  approval?: Approval;
  final?: string;
  source?: Source;
  links?: Source[];
  error?: string;
  stopped?: boolean;
}

function patchLast(steps: Step[], change: Partial<Step>): Step[] {
  return steps.map((s, i) => (i === steps.length - 1 ? { ...s, ...change } : s));
}

function reduce(t: Turn, ev: AgentEvent): Turn {
  switch (ev.type) {
    case "tool_call":
      return {
        ...t,
        steps: [
          ...t.steps,
          { key: `${ev.seq}`, name: ev.name, args: ev.arguments, dryRun: ev.dry_run, status: ev.needs_approval ? "waiting" : "running" },
        ],
      };
    case "approval_required":
      return { ...t, approval: { id: ev.approval_id, name: ev.name, args: ev.arguments, overwrites: ev.overwrites, sending: false } };
    case "approval_result":
      return {
        ...t,
        approval: undefined,
        steps: patchLast(t.steps, { approved: ev.approved, status: ev.approved ? "running" : "rejected" }),
      };
    case "tool_result":
      return ev.cancelled ? t : { ...t, steps: patchLast(t.steps, { status: ev.is_error ? "error" : "done", output: ev.output }) };
    case "final":
      return { ...t, source: ev.source, links: ev.links, final: ev.text || "Bu istek için bir yanıt oluşmadı. İsteği farklı biçimde yazmayı deneyin." };
    case "stopped": // a step that had not finished did not change anything
      return { ...t, approval: undefined, stopped: true, steps: t.steps.filter((s) => s.status !== "running" && s.status !== "waiting") };
    case "error":
      return { ...t, approval: undefined, error: ev.message };
  }
}

const newId = () => crypto.randomUUID().replaceAll("-", "");

/** A saved turn without an answer was cut off (page or server closed); it can no longer be approved. */
function restore(t: Turn): Turn {
  if (t.final || t.error || t.stopped) return t;
  return { ...t, approval: undefined, error: "Yanıt gelmeden sayfa kapandı. İsteği yeniden yazabilirsiniz." };
}

/** Connection, file list and conversation state of the local agent. */
export function useAgent() {
  const [info, setInfo] = useState<Info | null>(null);
  const [offline, setOffline] = useState(false);
  const [files, setFiles] = useState<FileEntry[]>([]);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [chatId, setChatId] = useState(newId);
  const [notice, setNotice] = useState<string | null>(null);

  const refreshFiles = useCallback(() => getFiles().then(setFiles).catch(() => undefined), []);

  const connect = useCallback(() => {
    getInfo()
      .then((i) => {
        setInfo(i);
        setOffline(false);
        return refreshFiles();
      })
      .catch(() => setOffline(true));
  }, [refreshFiles]);

  useEffect(connect, [connect]);

  const update = (id: string, fn: (t: Turn) => Turn) => setTurns((ts) => ts.map((t) => (t.id === id ? fn(t) : t)));

  const send = async (message: string, online: boolean) => {
    if (!message || busy) return;
    const history: HistoryMessage[] = turns.flatMap((t) =>
      t.final ? [{ role: "user" as const, content: t.user }, { role: "assistant" as const, content: t.final }] : [],
    );
    const id = newId();
    let current: Turn = { id, user: message, steps: [] };
    const apply = (fn: (t: Turn) => Turn) => {
      current = fn(current);
      update(id, fn);
    };
    const save = () =>
      saveChat(chatId, info?.workspace ?? "", [...turns, current])
        .then(() => setNotice(null))
        .catch(() => setNotice("Bu sohbet kaydedilemedi."));
    setTurns((ts) => [...ts, current]);
    setBusy(true);
    void save();
    try {
      const { task_id } = await sendMessage(message, history, online);
      apply((t) => ({ ...t, taskId: task_id }));
      await streamEvents(task_id, (ev) => apply((t) => reduce(t, ev)));
    } catch (e) {
      apply((t) => ({ ...t, error: (e as Error).message }));
    } finally {
      await save();
      setBusy(false);
      void refreshFiles();
    }
  };

  const answer = async (turn: Turn, approved: boolean) => {
    if (!turn.taskId || !turn.approval) return;
    const { id } = turn.approval;
    const sending = (value: boolean) =>
      update(turn.id, (t) => (t.approval?.id === id ? { ...t, approval: { ...t.approval, sending: value } } : t));
    sending(true);
    try {
      await decide(turn.taskId, id, approved);
    } catch {
      sending(false); // nothing was decided; the buttons become usable again
    }
  };

  const stop = () => {
    const taskId = turns.at(-1)?.taskId;
    if (busy && taskId) void stopTask(taskId).catch(() => setNotice("Yanıt durdurulamadı."));
  };

  const clear = () => {
    setTurns([]);
    setChatId(newId());
    setNotice(null);
  };

  const workspaceChanged = (next: Info) => {
    setInfo(next);
    clear();
    void refreshFiles();
  };

  /** Shows a saved chat and returns to the folder it was held in. */
  const openChat = async (id: string) => {
    const chat = await getChat<Turn>(id);
    setChatId(chat.id);
    setTurns(chat.turns.map(restore));
    setNotice(null);
    if (chat.workspace && chat.workspace !== info?.workspace) {
      try {
        setInfo(await changeWorkspace(chat.workspace));
        await refreshFiles();
      } catch {
        setNotice(`Bu sohbetin klasörü açılamadı: ${chat.workspace}. Yeni istekler aşağıda görünen klasörde çalışır.`);
      }
    }
  };

  return { info, offline, files, turns, busy, connect, refreshFiles, send, stop, answer, workspaceChanged, clear, chatId, openChat, notice };
}
