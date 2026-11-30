#!/usr/bin/env python3
"""Cep Depo - APK Klasor Tarayici ve Yayinlama Arayuzu (Tkinter)."""

import json
import shutil
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

REPO_DIR = Path(__file__).resolve().parent
INBOX_DIR = REPO_DIR / "inbox"
DEFAULT_APK_DIR = Path("/home/samuel/Belgeler/APKLAR")


def build_auto_meta(apk_file: Path) -> dict:
    """APK manifestinden kategori, kısa açıklama ve sürüm notu taslağı üretir."""
    try:
        from pyaxmlparser import APK

        apk = APK(str(apk_file))
        app_name = apk.get_app_name() or apk_file.stem
        pkg = (apk.package or "").lower()
        ver = apk.version_name or "1.0"
        perms = " ".join(apk.get_permissions() or []).lower()

        if any(k in pkg for k in ("video", "tv", "player", "iptv", "stream", "media")):
            cat = "Video"
        elif any(k in pkg for k in ("music", "audio", "radio", "mp3")):
            cat = "Müzik"
        elif any(k in pkg for k in ("game", "oyun")):
            cat = "Oyun"
        elif any(k in pkg for k in ("chat", "social", "msg")):
            cat = "Sosyal"
        else:
            cat = "Araçlar"

        traits = []
        if "leanback" in perms or "tv" in pkg:
            traits.append("Android TV uyumlu")
        if "camera" in perms:
            traits.append("kamera")
        if "record_audio" in perms:
            traits.append("ses")
        if "internet" in perms:
            traits.append("çevrimiçi")

        desc = (
            f"{app_name} ({', '.join(traits)} destekli uygulama)"
            if traits
            else f"{app_name} Android uygulaması"
        )
        return {
            "category": cat,
            "shortDescription": desc,
            "notes": f"v{ver} sürümü eklendi.",
        }
    except Exception:
        return {}


class ApkEkleApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Cep Depo - APK Yayınla")
        self.root.geometry("680x740")
        self.root.minsize(640, 680)

        self._setup_theme()

        self.apk_dir = tk.StringVar(value=str(DEFAULT_APK_DIR))
        self.tv_mode = tk.StringVar(value="auto")
        self.custom_cat = tk.StringVar(value="")
        self.custom_desc = tk.StringVar(value="")
        self.apk_vars: list[tuple[Path, tk.BooleanVar]] = []

        self._build_ui()
        self._scan_apks()

    def _setup_theme(self) -> None:
        self.bg = "#1e1e2e"
        self.card = "#2a2a3c"
        self.fg = "#cdd6f4"
        self.muted = "#a6adc8"
        self.accent = "#89b4fa"
        self.accent_fg = "#11111b"
        self.input_bg = "#313244"

        self.root.configure(bg=self.bg)
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure(".", background=self.bg, foreground=self.fg, font=("Sans", 10))
        style.configure("TFrame", background=self.bg)
        style.configure("Card.TFrame", background=self.card)
        style.configure(
            "TLabelframe",
            background=self.card,
            foreground=self.accent,
            bordercolor="#45475a",
            relief="solid",
            borderwidth=1,
        )
        style.configure(
            "TLabelframe.Label",
            background=self.card,
            foreground=self.accent,
            font=("Sans", 10, "bold"),
        )
        style.configure("TLabel", background=self.card, foreground=self.fg)
        style.configure(
            "Header.TLabel",
            background=self.bg,
            foreground=self.fg,
            font=("Sans", 14, "bold"),
        )
        style.configure(
            "TCheckbutton",
            background=self.card,
            foreground=self.fg,
            font=("Sans", 10),
        )
        style.map("TCheckbutton", background=[("active", self.card)])
        style.configure(
            "TRadiobutton",
            background=self.card,
            foreground=self.fg,
            font=("Sans", 10),
        )
        style.map("TRadiobutton", background=[("active", self.card)])
        style.configure(
            "TEntry",
            fieldbackground=self.input_bg,
            foreground=self.fg,
            insertcolor=self.fg,
            bordercolor="#45475a",
        )
        style.configure(
            "TCombobox",
            fieldbackground=self.input_bg,
            background=self.input_bg,
            foreground=self.fg,
            arrowcolor=self.fg,
        )
        style.configure(
            "TButton",
            background="#45475a",
            foreground=self.fg,
            padding=(10, 5),
            borderwidth=0,
        )
        style.map("TButton", background=[("active", "#585b70")])
        style.configure(
            "Primary.TButton",
            background=self.accent,
            foreground=self.accent_fg,
            font=("Sans", 10, "bold"),
            padding=(16, 9),
        )
        style.map("Primary.TButton", background=[("active", "#b4befe")])

    def _build_ui(self) -> None:
        pad = {"padx": 14, "pady": 6}

        ttk.Label(
            self.root, text="Cep Depo — APK Yayınlama Aracı", style="Header.TLabel"
        ).pack(anchor="w", padx=14, pady=(12, 4))

        # 1. Klasor secimi
        frame_dir = ttk.LabelFrame(self.root, text="1. APK Klasörü")
        frame_dir.pack(fill="x", **pad)
        ttk.Entry(frame_dir, textvariable=self.apk_dir, width=44).pack(
            side="left", padx=8, pady=8
        )
        ttk.Button(frame_dir, text="Tara / Yenile", command=self._scan_apks).pack(
            side="left", padx=4, pady=8
        )
        ttk.Button(frame_dir, text="Klasör...", command=self._pick_dir).pack(
            side="left", padx=4, pady=8
        )

        # 2. APK listesi (Tik isaretli)
        frame_list = ttk.LabelFrame(
            self.root, text="2. Yayınlanacak APK'ları Seç (Tik İşaretle)"
        )
        frame_list.pack(fill="both", expand=False, **pad)

        btn_row = ttk.Frame(frame_list)
        btn_row.pack(fill="x", padx=8, pady=(6, 2))
        ttk.Button(btn_row, text="Tümünü Seç", command=lambda: self._set_all(True)).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(btn_row, text="Temizle", command=lambda: self._set_all(False)).pack(
            side="left"
        )

        canvas_wrap = ttk.Frame(frame_list)
        canvas_wrap.pack(fill="x", padx=8, pady=6)
        self.canvas = tk.Canvas(
            canvas_wrap, height=130, highlightthickness=0, bg=self.card
        )
        scrollbar = ttk.Scrollbar(
            canvas_wrap, orient="vertical", command=self.canvas.yview
        )
        self.list_inner = ttk.Frame(self.canvas, style="Card.TFrame")
        self.list_inner.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.create_window((0, 0), window=self.list_inner, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(side="left", fill="x", expand=True)
        scrollbar.pack(side="right", fill="y")

        # 3. TV secenegi
        frame_tv = ttk.LabelFrame(self.root, text="3. TV Uyumluluğu (Seçilenler İçin)")
        frame_tv.pack(fill="x", **pad)
        options = [
            ("Otomatik (Manifest'ten algıla)", "auto"),
            ("TV Destekli (Telefon + TV)", "tv_supported"),
            ("Sadece TV (tvOnly)", "tv_only"),
            ("Sadece Telefon / Tablet", "mobile_only"),
        ]
        for text, val in options:
            ttk.Radiobutton(
                frame_tv, text=text, value=val, variable=self.tv_mode
            ).pack(anchor="w", padx=10, pady=2)

        # 4. Aciklama ve Kategori (Opsiyonel)
        frame_meta = ttk.LabelFrame(
            self.root, text="4. Açıklama ve Kategori (Boş bırakılırsa otomatik dolar)"
        )
        frame_meta.pack(fill="x", **pad)
        row_cat = ttk.Frame(frame_meta)
        row_cat.pack(fill="x", padx=8, pady=4)
        ttk.Label(row_cat, text="Kategori:", width=14).pack(side="left")
        ttk.Combobox(
            row_cat,
            textvariable=self.custom_cat,
            values=["", "Film / Dizi", "Video", "Müzik", "Araçlar", "Oyun", "Sosyal"],
            width=28,
        ).pack(side="left")

        row_desc = ttk.Frame(frame_meta)
        row_desc.pack(fill="x", padx=8, pady=(0, 6))
        ttk.Label(row_desc, text="Kısa Açıklama:", width=14).pack(side="left")
        ttk.Entry(row_desc, textvariable=self.custom_desc, width=46).pack(side="left")

        # 5. Gonder butonu
        self.btn_run = ttk.Button(
            self.root,
            text="Seçilen APK'ları İşle ve GitHub'a Gönder",
            style="Primary.TButton",
            command=self._start,
        )
        self.btn_run.pack(pady=10)

        # 6. Log alani
        self.log = scrolledtext.ScrolledText(
            self.root,
            height=8,
            state="disabled",
            bg="#11111b",
            fg="#a6e3a1",
            insertbackground="#cdd6f4",
            font=("Monospace", 9),
            relief="flat",
            padx=8,
            pady=8,
        )
        self.log.pack(fill="both", expand=True, padx=14, pady=(0, 14))

    def _pick_dir(self) -> None:
        chosen = filedialog.askdirectory(
            title="APK Klasörü Seç", initialdir=self.apk_dir.get()
        )
        if chosen:
            self.apk_dir.set(chosen)
            self._scan_apks()

    def _scan_apks(self) -> None:
        for widget in self.list_inner.winfo_children():
            widget.destroy()
        self.apk_vars.clear()

        folder = Path(self.apk_dir.get().strip())
        folder.mkdir(parents=True, exist_ok=True)
        apks = sorted(folder.glob("*.apk"), key=lambda p: p.name.lower())

        if not apks:
            ttk.Label(
                self.list_inner,
                text=f"Bu klasörde .apk dosyası bulunamadı: {folder}",
            ).pack(anchor="w", padx=6, pady=6)
            return

        for apk in apks:
            var = tk.BooleanVar(value=False)
            size_mb = apk.stat().st_size / (1024 * 1024)
            cb = ttk.Checkbutton(
                self.list_inner,
                text=f"{apk.name}  ({size_mb:.1f} MB)",
                variable=var,
            )
            cb.pack(anchor="w", padx=6, pady=2)
            self.apk_vars.append((apk, var))

        self._append_log(f"Tarandı: {len(apks)} APK bulundu ({folder})")

    def _set_all(self, value: bool) -> None:
        for _, var in self.apk_vars:
            var.set(value)

    def _append_log(self, text: str) -> None:
        def _do() -> None:
            self.log.configure(state="normal")
            self.log.insert("end", text + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")

        self.root.after(0, _do)

    def _start(self) -> None:
        selected = [apk for apk, var in self.apk_vars if var.get()]
        if not selected:
            messagebox.showwarning("Uyarı", "Lütfen en az bir APK işaretleyin.")
            return
        self.btn_run.configure(state="disabled")
        threading.Thread(
            target=self._run_pipeline, args=(selected,), daemon=True
        ).start()

    def _run_pipeline(self, selected: list[Path]) -> None:
        try:
            INBOX_DIR.mkdir(parents=True, exist_ok=True)
            for old_file in INBOX_DIR.glob("*"):
                if old_file.is_file() and old_file.suffix in (".apk", ".json"):
                    old_file.unlink()
            mode = self.tv_mode.get()

            for apk in selected:
                dest_apk = INBOX_DIR / apk.name
                shutil.copy2(apk, dest_apk)
                self._append_log(f"Kopyalandı: {apk.name} -> inbox/")

                sidecar = build_auto_meta(apk)
                if self.custom_cat.get().strip():
                    sidecar["category"] = self.custom_cat.get().strip()
                if self.custom_desc.get().strip():
                    sidecar["shortDescription"] = self.custom_desc.get().strip()
                if mode == "tv_supported":
                    sidecar["tvSupported"] = True
                    sidecar["tvOnly"] = False
                elif mode == "tv_only":
                    sidecar["tvSupported"] = True
                    sidecar["tvOnly"] = True
                elif mode == "mobile_only":
                    sidecar["tvSupported"] = False
                    sidecar["tvOnly"] = False

                if sidecar:
                    sidecar_path = dest_apk.with_suffix(".json")
                    sidecar_path.write_text(
                        json.dumps(sidecar, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )

            self._run_cmd(["python3", "tools/process_inbox.py"])
            self._run_cmd(["git", "add", "apk/", "icons/", "catalog.json"])

            diff = subprocess.run(
                ["git", "diff", "--cached", "--quiet"], cwd=REPO_DIR
            )
            if diff.returncode == 0:
                self._append_log("Değişiklik yok, commit atlandı.")
            else:
                names = ", ".join(p.name for p in selected)
                self._run_cmd(
                    ["git", "commit", "-m", f"Katalog güncellendi: {names}"]
                )
                self._run_cmd(["git", "push", "origin", "main"])
                self._append_log("Tamamlandı! Seçilen APK'lar GitHub'a gönderildi.")
        except Exception as exc:
            err_msg = str(exc)
            self._append_log(f"HATA: {err_msg}")
            self.root.after(0, lambda msg=err_msg: messagebox.showerror("Hata", msg))
        finally:
            self.root.after(0, lambda: self.btn_run.configure(state="normal"))

    def _run_cmd(self, cmd: list[str]) -> None:
        self._append_log(f"$ {' '.join(cmd)}")
        proc = subprocess.run(
            cmd, cwd=REPO_DIR, capture_output=True, text=True, check=False
        )
        if proc.stdout.strip():
            self._append_log(proc.stdout.strip())
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or f"Komut başarısız: {cmd[0]}")


if __name__ == "__main__":
    root = tk.Tk()
    ApkEkleApp(root)
    root.mainloop()
