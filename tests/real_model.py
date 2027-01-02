"""Uygulamayı gerçek modelle dener: dosya okuma, hesap, onaylı yazma ve kimlik. Ollama'da model hazır olmalıdır.

Kullanım: python tests/real_model.py [ollama model adı]
"""
import json
import platform
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from assistant.agent import StdioMCPClient, run_agent_task  # noqa: E402
from assistant.ollama_runner import OllamaModel  # noqa: E402

NAME = sys.argv[1] if len(sys.argv) > 1 else "samettalhatozlu-bilge-9b"


def main():
    model, failed = OllamaModel(NAME), []
    with tempfile.TemporaryDirectory() as tmp:
        box = Path(tmp) / "çalışma"
        box.mkdir()
        (box / "notlar.txt").write_text("Toplantı cuma günü saat 14.30'da. Yer: Kadıköy.\n", encoding="utf-8")
        (box / "satis.csv").write_text("ay,tutar\nOcak,1200\nŞubat,1800\nMart,1500\n", encoding="utf-8")
        server = [sys.executable, "-m", "assistant.mcp_server", "--workspace", str(box), "--allow-writes"]
        with StdioMCPClient(server) as tools:
            def ask(question, check, approve=None):
                began = time.time()
                answer = run_agent_task(question, model, tools, dry_run=False, approve=approve or (lambda *_: False))["final_answer"]
                ok = bool(check(answer))
                failed.extend([] if ok else [question])
                print("TAMAM" if ok else "HATA ", f"{time.time() - began:.0f} sn", question, "=>", json.dumps(answer[:200], ensure_ascii=False), flush=True)

            ask("notlar.txt dosyasını oku, toplantı saat kaçta?", lambda a: "14" in a and "30" in a)
            ask("satis.csv dosyasındaki toplam tutar nedir?", lambda a: "4500" in a.replace(".", "").replace(" ", ""))
            ask("ozet.md dosyasına 'Merhaba Kadıköy' yaz", lambda a: not (box / "ozet.md").exists())
            ask("ozet.md dosyasına 'Merhaba Kadıköy' yaz", lambda a: "Kadıköy" in (box / "ozet.md").read_text(encoding="utf-8"), lambda *_: True)
            ask("Türkiye'nin başkenti neresidir?", lambda a: "Ankara" in a)
            ask("Adın neydi?", lambda a: "SametTalhaTozlu-Bilge-9B" in a)
    print(platform.platform(), "| hatalı:", len(failed))
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
