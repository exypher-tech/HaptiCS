import asyncio
import ipaddress
import queue
from pathlib import Path
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import profiles
from server import Hub, adapters, configure, locate

BG, PANEL, FG = "#000000", "#121212", "#ffffff"
AMBER, BLUE = "#ffb32c", "#68baff"
MONO = "Consolas"


def action_button(parent, text, command, primary=False, compact=False):
    return tk.Button(parent, text=text, command=command, font=(MONO, 10, "bold"),
                     bg=AMBER if primary else BLUE, fg=BG, activeforeground=BG,
                     activebackground="#ffd07a" if primary else "#a3d6ff",
                     disabledforeground="#414141", relief="flat", cursor="hand2",
                     padx=7 if compact else 12, pady=4 if compact else 7)


class App:
    def __init__(self, root):
        self.root = root
        root.title("HaptiCS")
        icon = tk.PhotoImage(file=str(Path(__file__).resolve().parents[1] / "HaptiCS.png"))
        self.logo = icon.subsample(18)
        root.iconphoto(True, icon.subsample(4), icon.subsample(16), icon.subsample(32))
        root.configure(bg=BG, padx=24, pady=18)
        root.geometry("740x730")
        root.minsize(680, 660)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(10, weight=1)
        root.option_add("*Font", f"{MONO} 10")
        root.option_add("*TCombobox*Listbox.background", PANEL)
        root.option_add("*TCombobox*Listbox.foreground", FG)
        root.option_add("*TCombobox*Listbox.selectBackground", "#363636")
        root.option_add("*TCombobox*Listbox.selectForeground", FG)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground=PANEL, foreground=FG, arrowcolor=FG, selectbackground=PANEL, selectforeground=FG,
                        background=PANEL, padding=6, bordercolor="#363636",
                        lightcolor=PANEL, darkcolor=PANEL)
        style.configure("Vertical.TScrollbar", background="#464646", troughcolor=BG,
                        arrowcolor=FG, bordercolor=BG, darkcolor=BG, lightcolor=BG)
        style.configure("TSeparator", background="#383838")
        style.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", FG)])
        self.events = queue.SimpleQueue()
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.hub = None
        self.seen = 0

        def row(n):
            f = tk.Frame(root, bg=BG)
            f.grid(row=n, sticky="ew", pady=6)
            return f

        def label(parent, title, color=FG, size=10):
            widget = tk.Label(parent, text=title, bg=BG, fg=color, padx=0, font=(MONO, size, "bold"))
            widget.pack(side="left", padx=(0, 10))
            return widget

        def button(parent, text, command, primary=False):
            b = action_button(parent, text, command, primary)
            b.pack(side="left", padx=(0, 8))
            return b

        def entry(parent, initial, width):
            v = tk.Entry(parent, bg=PANEL, fg=FG, insertbackground=FG, relief="flat", width=width)
            v.insert(0, initial)
            v.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 10))
            return v

        header = row(0)
        tk.Label(header, image=self.logo, bg=BG).pack(side="left", padx=(0, 10))
        label(header, "Hapti", AMBER, 23).pack_configure(padx=0)
        label(header, "CS", BLUE, 23).pack_configure(padx=(0, 20))
        self.status = label(header, "Stopped")
        network = row(1)
        label(network, "Adapter")
        self.addresses = adapters()
        box = ttk.Combobox(network, font=(MONO, 10), state="readonly", values=list(self.addresses))
        self.box = box
        box.pack(side="left", expand=True, fill="x")
        self.port = entry(network, "8765", 6)
        self.port.pack_configure(expand=False)
        label(network, "Port").pack_configure(before=self.port, padx=10)
        if self.addresses:
            box.current(0)
        controls = row(3)
        self.start = button(controls, "Start Server", self.run, True)
        self.stop = button(controls, "Stop Server", self.halt)
        self.test = button(controls, "Test Vibration", self.pulse)
        self.stop.config(state="disabled")
        self.test.config(state="disabled")
        feedback = row(4)
        self.gsi = label(feedback, "GSI   •   Waiting")
        self.gsi.config(width=18, anchor="w")
        self.values = profiles.load()
        self.editor = None
        self.position = False
        button(feedback, "Weapon & jump settings", self.settings, True)
        self.jump_status = label(feedback, "Jump • Waiting for position")
        self.devices = label(row(5), "Android   •   None")
        label(row(6), "CS2 INSTALLATION")
        directory = row(7)
        try:
            path = locate()
        except (OSError, ImportError, ValueError):
            path = ""
        self.folder = entry(directory, path, 40)
        button(directory, "Browse", self.browse)
        cfg = row(8)
        self.auto = tk.BooleanVar(value=True)
        tk.Checkbutton(cfg, text="Install on start", variable=self.auto, bg=BG, fg=FG,
                       selectcolor=PANEL, activebackground=BG, activeforeground=FG).pack(side="left")
        button(cfg, "Regenerate", self.install)
        button(cfg, "Remove", lambda: self.install(True))
        label(row(9), "EVENT LOG")
        self.log = tk.Text(root, height=6, bg=PANEL, fg=FG, state="disabled", relief="flat",
                           padx=12, pady=8, font=(MONO, 10), wrap="word")
        self.log.grid(row=10, sticky="nsew")
        self.write("Use the same private network on both devices.")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.closing = False
        self.poll()

    def settings(self):
        if self.editor and self.editor.winfo_exists():
            self.editor.lift()
            return
        win = self.editor = tk.Toplevel(self.root, bg=BG, padx=20, pady=18)
        win.title("HaptiCS   /   Feedback")
        win.transient(self.root)
        win.columnconfigure(1, weight=1)
        win.rowconfigure(1, weight=1)

        def title(parent, text, size=11):
            return tk.Label(parent, text=text, fg=FG, bg=BG, anchor="w",
                            font=(MONO, size, "bold"))

        title(win, "Search weapons").grid(row=0, column=0, sticky="w")
        heading = title(win, "Feedback profiles", 16)
        heading.config(fg=AMBER)
        heading.grid(row=0, column=1, sticky="w", padx=20)
        left = tk.Frame(win, bg=BG)
        left.grid(row=1, column=0, sticky="nsew", pady=10)
        query = tk.StringVar()
        search = tk.Entry(left, textvariable=query, bg=PANEL, fg=FG, insertbackground=FG,
                          relief="flat", width=26)
        search.pack(fill="x", ipady=8, pady=(0, 8))
        scroll = ttk.Scrollbar(left)
        scroll.pack(side="right", fill="y")
        choices = tk.Listbox(left, bg=PANEL, fg=FG, selectbackground="#393939",
                             selectforeground=FG, relief="flat", height=17,
                             exportselection=False, yscrollcommand=scroll.set)
        choices.pack(fill="both", expand=True)
        scroll.config(command=choices.yview)
        panel = tk.Frame(win, bg=BG, width=440, height=395)
        panel.grid(row=1, column=1, sticky="nsew", padx=(20, 0), pady=10)
        panel.pack_propagate(False)
        keys = []
        note = title(win, "Changes save automatically. Start the server and connect a phone to preview.", 10)
        note.grid(row=2, columnspan=2, sticky="w")

        def commit():
            if self.hub:
                self.loop.call_soon_threadsafe(setattr, self.hub, "profiles", self.values.copy())
            try:
                profiles.save(self.values)
                note.config(text="Saved locally   •   Changes apply to the next vibration.")
            except OSError as exc:
                note.config(text=f"Unable to save: {exc}", wraplength=600)

        def control(key, kind, caption):
            line = tk.Frame(panel, bg=BG)
            line.pack(fill="x", pady=9)
            title(line, caption).pack(side="left")
            value = tk.IntVar(value=profiles.strength(self.values, key, kind))
            readout = title(line, f"{value.get()}%")
            readout.config(width=5)
            token = f"{key}.{kind}"

            def change(*_):
                readout.config(text=f"{value.get()}%")
                if value.get() == profiles.DEFAULT[kind]:
                    self.values.pop(token, None)
                else:
                    self.values[token] = value.get()
                commit()

            def preview():
                if not self.hub or self.test["state"] != "normal" or not self.hub.clients:
                    note.config(text="Start the server and connect a phone to preview.")
                    return
                ms = 50 if kind == "jump" else profiles.duration(key)
                event = dict(kind="test", count=1, ms=ms, preview=value.get())
                self.submit(self.hub.broadcast(event), "pulse")
                note.config(text=f"Preview sent   •   {caption} at {value.get()}%")

            value.trace_add("write", change)
            for name, action in [("Reset", lambda: value.set(profiles.DEFAULT[kind])),
                                 ("Test", preview)]:
                action_button(line, name, action, primary=name == "Test",
                              compact=True).pack(side="right", padx=3)
            readout.pack(side="right")
            tk.Scale(line, variable=value, from_=70, to=100, orient="horizontal",
                     bg=FG, troughcolor="#343434", activebackground="#dddddd", highlightthickness=0,
                     showvalue=False).pack(side="left", expand=True, fill="x", padx=6)

        def render(*_):
            for child in panel.winfo_children():
                child.destroy()
            if choices.curselection():
                key = keys[choices.curselection()[0]]
                title(panel, profiles.ITEMS[key], 14).pack(fill="x")
                if key in profiles.GUNS:
                    control(key, "fire", "Single shot")
                    title(panel, "Sustained fire   100%  (fixed)").pack(fill="x", pady=4)
                title(panel, "Damage           100%  (fixed)").pack(fill="x", pady=4)
                tk.Label(panel, text="Damage feedback applies regardless of the item held.",
                         bg=BG, fg=FG, wraplength=385, justify="left").pack(anchor="w")
            else:
                title(panel, "No matching items").pack(fill="x")
            ttk.Separator(panel).pack(fill="x", pady=14)
            title(panel, "Movement   /   All items").pack(fill="x")
            control("", "jump", "Jump")
            tk.Label(panel, text="Estimated from rapid ascent. Requires local position data from GSI.",
                     wraplength=380, justify="left", fg=FG, bg=BG).pack(anchor="w")

        def filter_items(*_):
            keys[:] = profiles.matches(query.get())
            choices.delete(0, "end")
            choices.insert("end", *(profiles.ITEMS[k] for k in keys))
            if keys:
                choices.selection_set(0)
            render()

        query.trace_add("write", filter_items)
        choices.bind("<<ListboxSelect>>", render)
        filter_items()
        search.focus_set()

    def browse(self):
        path = filedialog.askdirectory(title="Select Counter-Strike Global Offensive")
        if path:
            self.folder.delete(0, "end")
            self.folder.insert(0, path)

    def number(self):
        port = int(self.port.get())
        if not 1 <= port <= 65535:
            raise ValueError("Port must be 1–65535.")
        return port

    def install(self, remove=False):
        if remove and not messagebox.askyesno("Remove configuration", "Remove HaptiCS GSI config?"):
            return
        try:
            path = configure(self.folder.get(), self.number() if not remove else None, remove)
            if remove:
                self.auto.set(False)
            self.write(("Removed " if remove else "Installed ") + path + " • Restart CS2.")
        except (ValueError, OSError) as e:
            self.write(f"GSI setup: {e}")

    def write(self, msg):
        self.log.config(state="normal")
        self.log.insert("end", time.strftime("%H:%M:%S  ") + msg + "\n")
        if int(self.log.index("end").split(".")[0]) > 500:
            self.log.delete("1.0", "51.0")
        self.log.see("end")
        self.log.config(state="disabled")

    def submit(self, task, action):
        def done(f):
            self.events.put((action, f.exception()))
        asyncio.run_coroutine_threadsafe(task, self.loop).add_done_callback(done)

    def run(self):
        try:
            address = self.addresses.get(self.box.get())
            if not address:
                raise ValueError("Connect to Wi-Fi or Ethernet and reopen HaptiCS.")
            ip = ipaddress.IPv4Address(address)
            if ip.is_loopback or ip.is_unspecified or ip.is_multicast:
                raise ValueError("Choose a Wi-Fi or Ethernet adapter.")
            port = self.number()
        except ValueError as e:
            return self.write(str(e))
        self.endpoint = f"{ip}:{port}"
        self.start.config(state="disabled")
        self.box.config(state="disabled")
        self.port.config(state="readonly", readonlybackground=PANEL)
        self.status.config(text="Starting…")
        self.hub = Hub(lambda k, v: self.events.put((k, v)), self.values.copy())
        self.submit(self.hub.start(str(ip), port), "started")

    def halt(self):
        self.stop.config(state="disabled")
        self.test.config(state="disabled")
        self.status.config(text="Stopping…")
        self.submit(self.hub.stop(), "stopped")

    def pulse(self):
        self.submit(self.hub.broadcast(dict(kind="test", ms=100, count=2)), "pulse")

    def close(self):
        self.closing = True
        if self.hub and self.stop["state"] == "normal":
            self.halt()

    def poll(self):
        while not self.events.empty():
            key, value = self.events.get()
            if key == "log":
                self.write(value)
            elif key == "devices":
                names = ", ".join(value) or "None"
                self.devices.config(text=f"Android ({len(value)})   •   {names}")
                self.write("Devices: " + names)
            elif key == "position":
                self.position = value
            elif key == "gsi":
                self.seen = value
            elif key == "started" and not value:
                self.status.config(text="Running   •   " + self.endpoint)
                self.write("Listening on " + self.endpoint)
                self.stop.config(state="normal")
                self.test.config(state="normal")
                if self.closing:
                    self.halt()
                elif self.auto.get():
                    self.install()
            elif key in ("started", "stopped"):
                self.hub = None
                self.seen = 0
                self.start.config(state="normal")
                self.box.config(state="readonly")
                self.port.config(state="normal")
                self.status.config(text="Stopped")
                self.write(f"{value} • Check adapter, port and firewall." if value else "Stopped")
            elif value:
                self.write(str(value))
        ready = self.position and self.seen and time.monotonic() - self.seen < 6
        self.jump_status.config(text="Jump • Position available" if ready else "Jump • No position data")
        self.gsi.config(text="GSI   •   " + ("Connected" if time.monotonic()-self.seen < 6 and self.seen else "Waiting"))
        if self.closing and not self.hub:
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.root.destroy()
        else:
            self.root.after(100, self.poll)


if __name__ == "__main__":
    window = tk.Tk()
    App(window)
    window.mainloop()
