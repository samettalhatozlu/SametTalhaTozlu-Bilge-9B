import { Calculator, FileText, Files, Folder, History, Lightbulb, Moon, PenLine, Route, SquarePen, Sun } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { AboutDialog, acceptTerms, termsAccepted } from "./components/AboutDialog";
import { BrandMark } from "./components/BrandMark";
import { Button } from "./components/Button";
import { Composer } from "./components/Composer";
import { FilesPanel } from "./components/FilesPanel";
import { FolderPicker } from "./components/FolderPicker";
import { Footer } from "./components/Footer";
import { HistoryPanel } from "./components/HistoryPanel";
import { TurnView } from "./components/TurnView";
import { folderName } from "./format";
import { useAgent } from "./hooks/useAgent";
import { useTheme } from "./hooks/useTheme";

const ONLINE_KEY = "assistant_online";

/** Off unless the user switched it on in this browser. */
function readOnline(): boolean {
  try {
    return localStorage.getItem(ONLINE_KEY) === "1";
  } catch {
    return false;
  }
}

export default function App() {
  const agent = useAgent();
  const { theme, toggle } = useTheme();
  const [input, setInput] = useState("");
  const [panel, setPanel] = useState<"files" | "folder" | "history" | "about" | null>(null);
  const [accepted, setAccepted] = useState(termsAccepted);
  const [online, setOnline] = useState(readOnline);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const { info, files, turns, busy, offline } = agent;
  const started = turns.length > 0;

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [turns]);

  const suggestions = useMemo(() => {
    const readable = files.find((f) => f.type === "file" && /\.(md|txt)$/i.test(f.path));
    return [
      { icon: PenLine, title: "Yazı hazırla", prompt: "Müdürüme cuma günü için izin isteyen kısa bir e-posta yaz." },
      { icon: Lightbulb, title: "Bir konuyu öğren", prompt: "Enflasyonun ne olduğunu basitçe açıkla." },
      readable
        ? { icon: FileText, title: "Dosyanı sor", prompt: `${readable.path} dosyasında ne yazıyor?` }
        : { icon: Folder, title: "Klasörüne bak", prompt: "Bu klasörde hangi dosyalar var?" },
      online
        ? { icon: Route, title: "Yol tarifi al", prompt: "Esenyurt'tan Kadıköy'e nasıl giderim?" }
        : { icon: Calculator, title: "Hesap yap", prompt: "1250 liranın yüzde 18'i kaç eder?" },
    ];
  }, [files, online]);

  const send = (message: string) => {
    if (busy || offline || !message.trim()) return;
    setInput("");
    void agent.send(message.trim(), online);
  };

  const toggleOnline = () => {
    setOnline(!online);
    try {
      localStorage.setItem(ONLINE_KEY, online ? "0" : "1");
    } catch {
      // the choice then lasts until the page is closed
    }
  };

  const addToMessage = (path: string) => {
    setInput((v) => (v.trim() ? `${v.trimEnd()} ${path} ` : `${path} `));
    setPanel(null);
    window.setTimeout(() => inputRef.current?.focus(), 0);
  };

  const composer = (
    <Composer
      value={input}
      onChange={setInput}
      onSend={() => send(input)}
      onStop={agent.stop}
      inputRef={inputRef}
      folder={info ? folderName(info.workspace) : null}
      folderPath={info?.workspace}
      onPickFolder={() => setPanel("folder")}
      online={online}
      onToggleOnline={toggleOnline}
      busy={busy}
      disabled={offline}
    />
  );

  return (
    <div className="flex h-dvh flex-col">
      <header className="flex h-14 shrink-0 items-center justify-between gap-2 px-3 sm:px-5">
        <h1 className="flex min-w-0 items-center gap-2 font-semibold max-sm:text-sm sm:gap-2.5">
          <BrandMark />
          <span className="grid min-w-0 leading-tight sm:whitespace-nowrap">
            Türkçe Sohbet Asistanı
            <small className="max-[359px]:hidden text-[11.5px] font-normal text-ink-muted">Bilge tabanlı, bağımsız proje</small>
          </span>
        </h1>
        <div className="flex shrink-0 items-center gap-1 max-sm:gap-0 max-sm:[&>button]:px-2.5">
          {started && (
            <Button onClick={agent.clear} disabled={busy} aria-label="Yeni sohbet" title="Yeni sohbet">
              <SquarePen size={16} />
              <span className="max-sm:hidden">Yeni sohbet</span>
            </Button>
          )}
          <Button onClick={() => setPanel("history")} disabled={busy || !info} aria-label="Geçmiş sohbetler" title="Geçmiş sohbetler">
            <History size={16} />
            <span className="max-sm:hidden">Geçmiş</span>
          </Button>
          <Button onClick={() => setPanel("files")} disabled={!info} aria-label="Dosyalar" title="Dosyalar">
            <Files size={16} />
            <span className="max-sm:hidden">Dosyalar</span>
          </Button>
          <Button size="icon" onClick={toggle} aria-label={theme === "light" ? "Koyu tema" : "Açık tema"} title={theme === "light" ? "Koyu tema" : "Açık tema"}>
            {theme === "light" ? <Moon size={16} /> : <Sun size={16} />}
          </Button>
        </div>
      </header>

      {offline && (
        <div role="alert" className="mx-auto mb-2 flex w-[calc(100%-2rem)] max-w-180 items-center justify-between gap-3 rounded-lg bg-critical-soft px-4 py-2 text-sm text-critical">
          <span>Asistan sunucusuna ulaşılamıyor. Terminalde çalıştığından emin olun.</span>
          <Button variant="outline" onClick={agent.connect}>
            Yeniden dene
          </Button>
        </div>
      )}

      {agent.notice && (
        <p role="status" className="mx-auto mb-2 w-[calc(100%-2rem)] max-w-180 rounded-lg bg-caution-soft px-4 py-2 text-sm text-caution wrap-anywhere">
          {agent.notice}
        </p>
      )}

      {started ? (
        <>
          <main className="min-h-0 flex-1 overflow-y-auto px-4">
            <div className="mx-auto max-w-180 space-y-9 py-6" aria-live="polite">
              {turns.map((t) => (
                <TurnView key={t.id} turn={t} onDecide={(ok) => void agent.answer(t, ok)} />
              ))}
              <div ref={endRef} />
            </div>
          </main>
          <div className="mx-auto w-full max-w-188 shrink-0 px-4 pb-4">{composer}</div>
        </>
      ) : (
        <main className="flex min-h-0 flex-1 flex-col overflow-y-auto px-4">
          <div className="m-auto w-full max-w-160 py-6">
            <h2 className="mb-5 text-2xl font-semibold tracking-tight text-balance sm:text-[28px]">Size nasıl yardımcı olabilirim?</h2>
            {composer}
            <ul className="mt-4 grid gap-2.5 sm:grid-cols-2">
              {suggestions.map(({ icon: Icon, title, prompt }) => (
                <li key={title}>
                  <button
                    type="button"
                    disabled={offline || !info}
                    onClick={() => send(prompt)}
                    className="flex h-full w-full gap-3 rounded-xl border border-line bg-surface p-3.5 text-left transition-colors hover:border-line-strong hover:bg-subtle disabled:opacity-50"
                  >
                    <Icon size={17} className="mt-0.5 shrink-0 text-brand" aria-hidden="true" />
                    <span className="min-w-0">
                      <span className="block text-sm font-medium">{title}</span>
                      <span className="mt-0.5 block text-sm text-ink-muted wrap-anywhere">{prompt}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
            <p className="mt-5 text-sm text-ink-muted">
              {info && !info.writes_enabled ? "Salt okunur mod: dosyalarınızda değişiklik yapılmaz." : "Dosyalarınız, siz onaylamadan değiştirilmez."}
            </p>
          </div>
        </main>
      )}

      {panel === "files" && info && <FilesPanel files={files} info={info} onPick={addToMessage} onClose={() => setPanel(null)} />}
      {panel === "history" && (
        <HistoryPanel
          currentId={agent.chatId}
          onOpen={(id) => agent.openChat(id).then(() => setPanel(null))}
          onDeleted={(id) => id === agent.chatId && agent.clear()}
          onClose={() => setPanel(null)}
        />
      )}
      {panel === "folder" && (
        <FolderPicker
          current={info?.workspace}
          onClose={() => setPanel(null)}
          onChanged={(next) => {
            agent.workspaceChanged(next);
            setPanel(null);
          }}
        />
      )}

      {!accepted ? (
        <AboutDialog
          model={info?.model}
          onClose={() => undefined}
          onAccept={() => {
            acceptTerms();
            setAccepted(true);
          }}
        />
      ) : (
        panel === "about" && <AboutDialog model={info?.model} onClose={() => setPanel(null)} />
      )}

      <Footer onAbout={() => setPanel("about")} />
    </div>
  );
}
