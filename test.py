import multiprocessing as mp
import threading
import psutil
import tkinter as tk
from tkinter import ttk
import time
import os

# ---------------- TAB PROCESS ---------------- #
def tab_process(tab_id, queue):
    print(f"[Tab {tab_id}] Started (PID {os.getpid()})")

    while True:
        if not queue.empty():
            msg = queue.get()

            if msg == "close":
                print(f"[Tab {tab_id}] Closing")
                break

            elif msg.startswith("load"):
                url = msg.split(" ", 1)[1]
                print(f"[Tab {tab_id}] Loading {url}")

        time.sleep(0.5)


# ---------------- GUI + SCHEDULER ---------------- #
class BrowserGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Browser Simulator (OS Project)")

        self.tabs = {}
        self.tab_count = 1

        self.root.protocol("WM_DELETE_WINDOW", self.close_browser)

        # Notebook
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(expand=True, fill="both")

        # Buttons
        frame = tk.Frame(root)
        frame.pack()

        tk.Button(frame, text="Open Tab", command=self.open_tab).pack(side=tk.LEFT, padx=5)
        tk.Button(frame, text="Close Tab", command=self.close_tab).pack(side=tk.LEFT, padx=5)
        tk.Button(frame, text="Task Manager", command=self.open_task_manager).pack(side=tk.LEFT, padx=5)
        tk.Button(frame, text="Close Browser", command=self.close_browser).pack(side=tk.LEFT, padx=5)

        # Start Scheduler
        threading.Thread(target=self.scheduler, daemon=True).start()

    # ---------------- SCHEDULER ---------------- #
    def scheduler(self):
        quantum = 2

        while True:
            if not self.tabs:
                time.sleep(1)
                continue

            sorted_tabs = sorted(self.tabs.values(), key=lambda x: x["priority"])

            for tab in sorted_tabs:
                if not tab["process"].is_alive():
                    tab["status"] = "Crashed"
                    continue

                tab["status"] = "Running"
                start = time.time()

                print(f"[Scheduler] Running Tab {tab['id']} (Priority {tab['priority']})")

                while time.time() - start < quantum:
                    time.sleep(0.1)

                tab["status"] = "Waiting"

    # ---------------- OPEN TAB ---------------- #
    def open_tab(self):
        tab_id = self.tab_count

        queue = mp.Queue()
        process = mp.Process(target=tab_process, args=(tab_id, queue))
        process.start()

        tab_frame = tk.Frame(self.notebook)
        self.notebook.add(tab_frame, text=f"Tab {tab_id}")

        # URL
        url_entry = tk.Entry(tab_frame, width=40)
        url_entry.pack(pady=5)

        def load_url():
            queue.put(f"load {url_entry.get()}")

        tk.Button(tab_frame, text="Load URL", command=load_url).pack()

        # Crash + Reload
        btn_frame = tk.Frame(tab_frame)
        btn_frame.pack(pady=5)

        tk.Button(btn_frame, text="💥 Crash",
                  command=lambda: self.crash_tab(tab_frame),
                  fg="red").pack(side=tk.LEFT, padx=5)

        tk.Button(btn_frame, text="🔄 Reload",
                  command=lambda: self.reload_tab(tab_frame)).pack(side=tk.LEFT, padx=5)

        # Priority
        priority_var = tk.StringVar(value="3")

        def update_priority():
            try:
                val = priority_var.get()
                if val == "":
                    return
                self.tabs[tab_frame]["priority"] = int(val)
            except:
                pass

        ttk.Label(tab_frame, text="Priority").pack()

        ttk.Spinbox(
            tab_frame,
            from_=1,
            to=10,
            textvariable=priority_var,
            command=update_priority
        ).pack()

        # Log
        log = tk.Text(tab_frame, height=6)
        log.pack()
        log.insert(tk.END, f"Tab {tab_id} started (PID {process.pid})\n")

        # Store
        self.tabs[tab_frame] = {
            "id": tab_id,
            "process": process,
            "queue": queue,
            "priority": 3,
            "status": "Ready",
            "start_time": time.time()
        }

        self.tab_count += 1

    # ---------------- CRASH TAB ---------------- #
    def crash_tab(self, tab_frame):
        tab = self.tabs[tab_frame]

        if tab["process"].is_alive():
            tab["process"].terminate()
            tab["status"] = "Crashed"

    # ---------------- RELOAD TAB ---------------- #
    def reload_tab(self, tab_frame):
        tab = self.tabs[tab_frame]

        if tab["process"].is_alive():
            tab["process"].terminate()

        queue = mp.Queue()
        process = mp.Process(target=tab_process, args=(tab["id"], queue))
        process.start()

        tab["process"] = process
        tab["queue"] = queue
        tab["status"] = "Running"
        tab["start_time"] = time.time()

    # ---------------- CLOSE TAB ---------------- #
    def close_tab(self):
        current = self.notebook.select()
        if not current:
            return

        tab_widget = self.root.nametowidget(current)

        if tab_widget in self.tabs:
            tab = self.tabs[tab_widget]

            tab["queue"].put("close")
            tab["process"].terminate()

            del self.tabs[tab_widget]

        self.notebook.forget(current)

    # ---------------- TASK MANAGER ---------------- #
    def open_task_manager(self):
        win = tk.Toplevel(self.root)
        win.title("Task Manager")

        tree = ttk.Treeview(
            win,
            columns=("PID", "Status", "CPU%", "Memory", "Threads", "Priority", "Uptime"),
            show="headings"
        )

        for col in ["PID", "Status", "CPU%", "Memory", "Threads", "Priority", "Uptime"]:
            tree.heading(col, text=col)

        tree.pack(fill="both", expand=True)

        def refresh():
            tree.delete(*tree.get_children())

            for tab in self.tabs.values():
                pid = tab["process"].pid

                try:
                    p = psutil.Process(pid)
                    cpu = p.cpu_percent(interval=None)
                    mem = p.memory_info().rss / (1024 * 1024)
                    threads = p.num_threads()
                except:
                    cpu = 0
                    mem = 0
                    threads = 0

                uptime = int(time.time() - tab["start_time"])

                tree.insert("", "end", values=(
                    pid,
                    tab["status"],
                    f"{cpu:.1f}%",
                    f"{mem:.1f} MB",
                    threads,
                    tab["priority"],
                    f"{uptime}s"
                ))

            win.after(1000, refresh)

        refresh()

    # ---------------- CLOSE BROWSER ---------------- #
    def close_browser(self):
        for tab in self.tabs.values():
            try:
                tab["queue"].put("close")
                tab["process"].terminate()
            except:
                pass

        self.root.destroy()


# ---------------- MAIN ---------------- #
if __name__ == "__main__":
    mp.freeze_support()

    try:
        mp.set_start_method("spawn")
    except:
        pass

    root = tk.Tk()
    app = BrowserGUI(root)
    root.mainloop()