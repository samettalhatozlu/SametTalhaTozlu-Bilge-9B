#!/usr/bin/env bash
# macOS and Linux launcher. Needs Python 3.11+; the model runs in oMLX on Apple Silicon Macs
# and in Ollama elsewhere. No extra Python packages. ASSISTANT_BACKEND=ollama forces Ollama.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODEL="${ASSISTANT_OLLAMA_MODEL:-samettalhatozlu-bilge-9b}"
# macOS'un eski Python'u (3.9) güncel TLS'i desteklemez; varsa yenisini seç.
PY=""
for c in python3.14 python3.13 python3.12 python3.11 python3 python; do
  p="$(command -v "$c" || true)"
  if [ -n "$p" ] && "$p" -c 'import ssl, sys; sys.exit(not (sys.version_info >= (3, 11) and ssl.HAS_TLSv1_3))' 2>/dev/null; then PY="$p"; break; fi
done
[ -n "$PY" ] || { echo "Python 3.11 veya üstü bulunamadı. https://www.python.org adresinden kurun."; exit 1; }
mkdir -p "$ROOT/sandbox_workspace"
cd "$ROOT"
BACKEND="${ASSISTANT_BACKEND:-}"
if [ -z "$BACKEND" ]; then
  if [ "$(uname -s)-$(uname -m)" = "Darwin-arm64" ]; then BACKEND=omlx; else BACKEND=ollama; fi
fi
if [ "$BACKEND" = "omlx" ]; then
  MLX_MODEL="${ASSISTANT_MLX_MODEL:-$ROOT/model/mlx}"
  MLX_LORA="${ASSISTANT_MLX_LORA:-}"
  [ -d /Applications/oMLX.app ] || command -v omlx >/dev/null || { echo "oMLX bulunamadı. https://omlx.ai adresinden kurun."; exit 1; }
  [ -f "$MLX_MODEL/config.json" ] || { echo "Mac modeli bulunamadı: Hugging Face sayfasındaki 'mlx' klasörünü '$ROOT/model/mlx' olarak koyun."; exit 1; }
  export PYTHONPATH="$ROOT/src"
  exec "$PY" -m assistant.web --backend omlx --model "$MLX_MODEL" ${MLX_LORA:+--adapter "$MLX_LORA"} --workspace "$ROOT/sandbox_workspace" --open "$@"
fi
command -v ollama >/dev/null || { echo "Ollama bulunamadı. https://ollama.com adresinden kurun."; exit 1; }
if ! ollama list | awk '{print $1}' | grep -qx "$MODEL\(:latest\)\?"; then
  MF="$(ls "$ROOT"/model/Modelfile 2>/dev/null || true)"
  [ -n "$MF" ] || { echo "Model bulunamadı: GGUF dosyasını ve Modelfile'ı '$ROOT/model/' klasörüne koyun."; exit 1; }
  echo "Ollama modeli oluşturuluyor ($MODEL)..."
  (cd "$ROOT/model" && ollama create "$MODEL" -f Modelfile)
fi
PYTHONPATH="$ROOT/src" exec "$PY" -m assistant.web --backend ollama --ollama-model "$MODEL" --workspace "$ROOT/sandbox_workspace" --open "$@"
