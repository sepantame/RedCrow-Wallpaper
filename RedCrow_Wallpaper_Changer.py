import os
import sys
import json
import random
import ctypes
import argparse
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw
import pystray

APP_NAME = "RedCrow Wallpaper"
INTERVAL = 30 * 60 * 1000
IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}

APP_DIR = Path(os.environ.get("APPDATA", Path.home())) / "RedCrow"
APP_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_FILE = APP_DIR / "settings.json"
WALLPAPER_FILE = APP_DIR / "wallpaper.jpg"

def load_settings():
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}

def save_settings():
    CONFIG_FILE.write_text(
        json.dumps(settings, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

settings = load_settings()

def make_icon():
    img = Image.new("RGBA", (64, 64), (18, 18, 18, 255))
    d = ImageDraw.Draw(img)
    d.ellipse((3, 3, 61, 61), fill=(190, 25, 40, 255))
    d.polygon(
        [(12, 39), (27, 16), (34, 30), (52, 18),
         (43, 42), (29, 49), (18, 45)],
        fill=(15, 15, 15, 255)
    )
    d.polygon([(34, 30), (57, 27), (43, 36)], fill=(15, 15, 15, 255))
    return img

def get_wallpaper_size():
    try:
        return (
            ctypes.windll.user32.GetSystemMetrics(0),
            ctypes.windll.user32.GetSystemMetrics(1)
        )
    except Exception:
        return 1920, 1080

def set_wallpaper(image_path):
    width, height = get_wallpaper_size()

    with Image.open(image_path) as original:
        image = ImageOps.fit(
            original.convert("RGB"),
            (width, height),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5)
        )
        image.save(WALLPAPER_FILE, "JPEG", quality=95)

    ctypes.windll.user32.SystemParametersInfoW(
        20, 0, str(WALLPAPER_FILE), 3
    )

def get_images(folder):
    try:
        return sorted(
            p for p in Path(folder).iterdir()
            if p.is_file() and p.suffix.lower() in IMAGE_TYPES
        )
    except Exception:
        return []

class RedCrowApp:
    def __init__(self, background=False):
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.geometry("440x350")
        self.root.resizable(False, False)
        self.root.configure(bg="#171717")
        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)

        self.folder = settings.get("folder", "")
        self.images = []
        self.index = -1
        self.tray = None
        self.running = True

        self.build_ui()
        self.load_folder()

        if background:
            self.root.withdraw()
            self.start_tray()

        self.root.after(INTERVAL, self.change_wallpaper)

    def build_ui(self):
        tk.Label(
            self.root, text="REDCROW",
            font=("Segoe UI", 22, "bold"),
            fg="#d9233d", bg="#171717"
        ).pack(pady=(22, 2))

        tk.Label(
            self.root, text="WALLPAPER CHANGER",
            font=("Segoe UI", 9),
            fg="#aaaaaa", bg="#171717"
        ).pack(pady=(0, 20))

        self.folder_label = tk.Label(
            self.root, text="No folder selected",
            font=("Segoe UI", 9),
            fg="#dddddd", bg="#252525",
            wraplength=390, padx=10, pady=10
        )
        self.folder_label.pack(fill="x", padx=25)

        tk.Button(
            self.root, text="SELECT IMAGE FOLDER",
            command=self.select_folder,
            bg="#b91f35", fg="white",
            activebackground="#d9233d",
            relief="flat", font=("Segoe UI", 10, "bold"),
            cursor="hand2"
        ).pack(fill="x", padx=25, pady=12, ipady=7)

        self.status = tk.Label(
            self.root, text="Ready",
            fg="#bbbbbb", bg="#171717",
            font=("Segoe UI", 9)
        )
        self.status.pack(pady=3)

        tk.Button(
            self.root, text="NEXT WALLPAPER",
            command=self.next_wallpaper,
            bg="#333333", fg="white",
            activebackground="#444444",
            relief="flat", font=("Segoe UI", 10),
            cursor="hand2"
        ).pack(fill="x", padx=25, pady=8, ipady=6)

        self.startup_var = tk.BooleanVar(
            value=settings.get("startup", False)
        )

        tk.Checkbutton(
            self.root,
            text="Run automatically when Windows starts",
            variable=self.startup_var,
            command=self.toggle_startup,
            fg="#dddddd", bg="#171717",
            selectcolor="#333333",
            activebackground="#171717",
            activeforeground="white",
            font=("Segoe UI", 9)
        ).pack(pady=8)

        tk.Label(
            self.root,
            text="Wallpaper changes automatically every 30 minutes",
            fg="#777777", bg="#171717",
            font=("Segoe UI", 8)
        ).pack(side="bottom", pady=12)

    def load_folder(self):
        if self.folder and os.path.isdir(self.folder):
            self.images = get_images(self.folder)
            self.folder_label.config(text=self.folder)
            self.status.config(text=f"{len(self.images)} images found")
        else:
            self.images = []

    def select_folder(self):
        folder = filedialog.askdirectory(title="Select wallpaper folder")
        if folder:
            self.folder = folder
            settings["folder"] = folder
            save_settings()
            self.load_folder()
            self.next_wallpaper()

    def next_wallpaper(self):
        if not self.images:
            self.load_folder()

        if not self.images:
            messagebox.showwarning(
                APP_NAME,
                "Please select a folder containing images."
            )
            return

        self.index = (self.index + 1) % len(self.images)
        self.apply_image(self.images[self.index])

    def change_wallpaper(self):
        if self.running:
            if self.images:
                self.index = (self.index + 1) % len(self.images)
                self.apply_image(self.images[self.index])
            self.root.after(INTERVAL, self.change_wallpaper)

    def apply_image(self, path):
        try:
            set_wallpaper(path)
            self.status.config(text=f"Applied: {path.name}")
        except Exception as e:
            self.status.config(text="Could not change wallpaper")
            print("Wallpaper error:", e)

    def toggle_startup(self):
        enabled = self.startup_var.get()
        settings["startup"] = enabled
        save_settings()

        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_SET_VALUE
            )

            if enabled:
                if getattr(sys, "frozen", False):
                    command = f'"{sys.executable}" --background'
                else:
                    command = f'"{sys.executable}" "{os.path.abspath(__file__)}" --background'

                winreg.SetValueEx(
                    key, "RedCrowWallpaper", 0,
                    winreg.REG_SZ, command
                )
            else:
                try:
                    winreg.DeleteValue(key, "RedCrowWallpaper")
                except FileNotFoundError:
                    pass

            winreg.CloseKey(key)
        except Exception as e:
            messagebox.showerror(
                APP_NAME,
                f"Startup setting could not be changed:\n{e}"
            )

    def start_tray(self):
        if self.tray:
            return

        menu = pystray.Menu(
            pystray.MenuItem(
                "Open RedCrow",
                lambda icon, item: self.root.after(0, self.show_window)
            ),
            pystray.MenuItem(
                "Next Wallpaper",
                lambda icon, item: self.root.after(0, self.next_wallpaper)
            ),
            pystray.MenuItem(
                "Exit",
                lambda icon, item: self.root.after(0, self.exit_app)
            )
        )

        self.tray = pystray.Icon(
            "RedCrowWallpaper",
            make_icon(),
            APP_NAME,
            menu
        )
        self.tray.run_detached()

    def hide_window(self):
        self.root.withdraw()
        self.start_tray()

    def show_window(self):
        self.root.deiconify()
        self.root.lift()

    def exit_app(self):
        self.running = False

        if self.tray:
            self.tray.stop()
            self.tray = None

        self.root.destroy()

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--background", action="store_true")
    args = parser.parse_args()

    app = RedCrowApp(background=args.background)
    app.run()
