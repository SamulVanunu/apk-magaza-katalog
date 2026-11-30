#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "Kullanım: $0 <uygulama.apk> [uygulama2.apk ...]"
  exit 1
fi

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO_DIR"

mkdir -p inbox

for apk_path in "$@"; do
  if [ ! -f "$apk_path" ]; then
    echo "Hata: Dosya bulunamadı -> $apk_path"
    exit 1
  fi
  cp "$apk_path" inbox/
  echo "Kopyalandı: $(basename "$apk_path") -> inbox/"
done

echo "APK işleniyor (tools/process_inbox.py)..."
python3 tools/process_inbox.py

git add apk/ icons/ catalog.json

if git diff --cached --quiet; then
  echo "Değişiklik yok, commit atlanıyor."
  exit 0
fi

git commit -m "Katalog güncellendi: yeni APK eklendi"
git push origin main

echo "Tamamlandı! APK ve güncellenmiş catalog.json GitHub'a gönderildi."
