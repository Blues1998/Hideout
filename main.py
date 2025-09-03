"""
Hideout - macOS encrypted sparsebundle controller + Tkinter UI

Single-file prototype to create / mount / unmount an encrypted sparsebundle (Option 1).

Usage:
    python3 hideout_main.py

Notes / Requirements:
  - macOS only (uses `hdiutil`). The script will exit on non-mac platforms.
  - The UI is Tkinter-based and intentionally minimal: Create Vault, Unlock (Mount), Lock (Detach), Open in Finder.
  - This is an early prototype. We will add error handling, unit tests, packaging, and code-signing later.

Security notes (short):
  - Passwords are passed to hdiutil via stdin. Avoid running on an untrusted/mac session.
  - The sparsebundle is stored in: ~/Library/Application Support/Hideout/vault.sparsebundle

"""

import os
import sys
import subprocess
import pathlib
import platform
import shlex
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog, filedialog

APP_NAME = "Hideout"
APP_DIR = pathlib.Path.home() / "Library" / "Application Support" / APP_NAME
BUNDLE_NAME = "hideout.vault.sparsebundle"
BUNDLE_PATH = APP_DIR / BUNDLE_NAME
MOUNT_POINT = pathlib.Path("/Volumes/HideoutVault")
VOLUME_NAME = "HideoutVault"

# ---- Helpers -------------------------------------------------------------

def ensure_macos():
    if platform.system() != "Darwin":
        messagebox.showerror("Unsupported OS", "Hideout runs only on macOS (uses hdiutil).")
        sys.exit(1)


def run_hdiutil_create(password: str, size_gb: float = 1.0) -> subprocess.CompletedProcess:
    """Create an encrypted sparsebundle using hdiutil with AES-256 encryption.

    Returns CompletedProcess for inspection.
    """
    APP_DIR.mkdir(parents=True, exist_ok=True)
    size_arg = f"{size_gb}g"
    cmd = [
        "hdiutil",
        "create",
        "-size",
        size_arg,
        "-type",
        "SPARSEBUNDLE",
        "-fs",
        "APFS",
        "-encryption",
        "AES-256",
        "-stdinpass",
        "-volname",
        VOLUME_NAME,
        str(BUNDLE_PATH),
    ]
    # hdiutil expects the passphrase on stdin bytes
    try:
        proc = subprocess.run(cmd, input=password.encode(), capture_output=True, check=True)
        return proc
    except subprocess.CalledProcessError as e:
        return e


def run_hdiutil_attach(password: str) -> subprocess.CompletedProcess:
    """Attach (mount) the sparsebundle at a fixed mountpoint.

    We pass `-mountpoint` so that the volume mounts at /Volumes/HideoutVault.
    If the mountpoint is already taken, the command may fail.
    """
    cmd = [
        "hdiutil",
        "attach",
        str(BUNDLE_PATH),
        "-stdinpass",
        "-mountpoint",
        str(MOUNT_POINT),
        "-nobrowse",
    ]
    try:
        proc = subprocess.run(cmd, input=password.encode(), capture_output=True, check=True)
        return proc
    except subprocess.CalledProcessError as e:
        return e


def run_hdiutil_detach() -> subprocess.CompletedProcess:
    """Detach the mounted volume by mount point or volume name."""
    # Use hdiutil detach <device>, but simplest is to call hdiutil detach /Volumes/HideoutVault
    if not MOUNT_POINT.exists():
        # If the mount point directory doesn't exist, try `hdiutil info` to find the device
        try:
            out = subprocess.check_output(["hdiutil", "info"]).decode()
            # Try to find a line with the volume name
            for line in out.splitlines():
                if VOLUME_NAME in line:
                    # the line that contains the volume often looks like: /dev/disk2s1  GUID_partition_scheme
                    parts = line.split()
                    device = parts[0]
                    return subprocess.run(["hdiutil", "detach", device], capture_output=True, check=True)
        except Exception as e:
            return e
    try:
        return subprocess.run(["hdiutil", "detach", str(MOUNT_POINT)], capture_output=True, check=True)
    except subprocess.CalledProcessError as e:
        return e


def vault_exists() -> bool:
    return BUNDLE_PATH.exists()


def is_mounted() -> bool:
    return MOUNT_POINT.exists() and any(MOUNT_POINT.iterdir())


# ---- Tkinter UI ---------------------------------------------------------

class HideoutApp(tk.Tk):
    def __init__(self):
        ensure_macos()
        super().__init__()
        self.title(f"{APP_NAME}")
        self.geometry("480x280")
        self.create_widgets()
        self.refresh_status()

    def create_widgets(self):
        frm = tk.Frame(self, padx=12, pady=12)
        frm.pack(fill=tk.BOTH, expand=True)

        tk.Label(frm, text="Hideout — Encrypted Vault for macOS", font=("Helvetica", 14, "bold")).pack(pady=(0,10))

        self.status_var = tk.StringVar()
        tk.Label(frm, textvariable=self.status_var, anchor="w").pack(fill=tk.X)

        btn_frame = tk.Frame(frm)
        btn_frame.pack(pady=12, fill=tk.X)

        self.create_btn = tk.Button(btn_frame, text="Create Vault", command=self.create_vault)
        self.create_btn.pack(side=tk.LEFT, padx=4, fill=tk.X, expand=True)

        self.unlock_btn = tk.Button(btn_frame, text="Unlock (Mount)", command=self.unlock_vault)
        self.unlock_btn.pack(side=tk.LEFT, padx=4, fill=tk.X, expand=True)

        self.lock_btn = tk.Button(btn_frame, text="Lock (Unmount)", command=self.lock_vault)
        self.lock_btn.pack(side=tk.LEFT, padx=4, fill=tk.X, expand=True)

        lower = tk.Frame(frm)
        lower.pack(fill=tk.BOTH, expand=True)

        tk.Button(lower, text="Open in Finder", command=self.open_in_finder).pack(side=tk.LEFT, padx=4)
        tk.Button(lower, text="Select Existing Vault...", command=self.select_existing).pack(side=tk.LEFT, padx=4)

        tk.Label(frm, text="Location:").pack(anchor="w", pady=(16,0))
        self.location_var = tk.StringVar(value=str(BUNDLE_PATH))
        tk.Entry(frm, textvariable=self.location_var, state="readonly").pack(fill=tk.X)

    def refresh_status(self):
        txt = []
        txt.append(f"Vault exists: {'Yes' if vault_exists() else 'No'}")
        txt.append(f"Mounted: {'Yes' if is_mounted() else 'No'}")
        txt.append(f"Path: {BUNDLE_PATH}")
        self.status_var.set(' | '.join(txt))

    def create_vault(self):
        if vault_exists():
            if not messagebox.askyesno("Overwrite?", "A vault already exists. Overwrite?"):
                return
        pw = simpledialog.askstring("Vault password", "Set vault password:", show='*')
        if not pw:
            messagebox.showinfo("Cancelled", "No password provided.")
            return
        pw2 = simpledialog.askstring("Confirm password", "Confirm vault password:", show='*')
        if pw != pw2:
            messagebox.showerror("Mismatch", "Passwords do not match.")
            return
        size = simpledialog.askfloat("Size (GB)", "Vault size (GB):", initialvalue=1.0, minvalue=0.1)
        if size is None:
            return

        def work():
            self.create_btn.config(state=tk.DISABLED)
            res = run_hdiutil_create(pw, size_gb=size)
            self.create_btn.config(state=tk.NORMAL)
            if isinstance(res, subprocess.CalledProcessError):
                messagebox.showerror("Error", f"Failed to create vault:\n{res.stderr.decode(errors='ignore')}" )
            else:
                messagebox.showinfo("Created", f"Vault created at {BUNDLE_PATH}")
            self.refresh_status()

        threading.Thread(target=work, daemon=True).start()

    def unlock_vault(self):
        if not vault_exists():
            messagebox.showerror("Missing", "No vault found. Create one first or select an existing sparsebundle.")
            return
        pw = simpledialog.askstring("Vault password", "Enter vault password:", show='*')
        if pw is None:
            return

        def work():
            self.unlock_btn.config(state=tk.DISABLED)
            res = run_hdiutil_attach(pw)
            self.unlock_btn.config(state=tk.NORMAL)
            if isinstance(res, subprocess.CalledProcessError):
                # try to show stderr for helpful info
                stderr = res.stderr.decode(errors='ignore') if hasattr(res, 'stderr') else str(res)
                messagebox.showerror("Attach failed", stderr)
            else:
                messagebox.showinfo("Unlocked", f"Mounted at {MOUNT_POINT}")
            self.refresh_status()

        threading.Thread(target=work, daemon=True).start()

    def lock_vault(self):
        if not is_mounted():
            messagebox.showinfo("Not mounted", "Vault is not mounted.")
            return

        def work():
            self.lock_btn.config(state=tk.DISABLED)
            res = run_hdiutil_detach()
            self.lock_btn.config(state=tk.NORMAL)
            if isinstance(res, subprocess.CalledProcessError):
                stderr = res.stderr.decode(errors='ignore') if hasattr(res, 'stderr') else str(res)
                messagebox.showerror("Detach failed", stderr)
            else:
                messagebox.showinfo("Locked", "Vault unmounted")
            self.refresh_status()

        threading.Thread(target=work, daemon=True).start()

    def open_in_finder(self):
        if not is_mounted():
            messagebox.showinfo("Not mounted", "Vault is not mounted. Unlock it first.")
            return
        subprocess.run(["open", str(MOUNT_POINT)])

    def select_existing(self):
        chosen = filedialog.askopenfilename(title="Select a .sparsebundle", filetypes=[("sparsebundle", "*.sparsebundle" )])
        if not chosen:
            return
        global BUNDLE_PATH
        BUNDLE_PATH = pathlib.Path(chosen)
        self.location_var.set(str(BUNDLE_PATH))
        self.refresh_status()


# ---- Entry point -------------------------------------------------------

def main():
    try:
        app = HideoutApp()
        app.mainloop()
    except Exception as e:
        # Fallback: show messagebox if possible
        try:
            messagebox.showerror("Fatal", str(e))
        except Exception:
            print("Fatal error:", e)


if __name__ == "__main__":
    main()
