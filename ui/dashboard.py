import customtkinter as ctk
import threading
import queue
from collections import deque
from core.registry import Registry
from core.scanner import FileScanner
from core.organiser import Organiser

class DashboardFrame(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.registry = Registry()
        self.config_path = "config.yaml"
        self.scanner = FileScanner(self.config_path)
        self.organiser = Organiser(self.config_path)

        # Layout
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=3)
        self.grid_columnconfigure((0, 1), weight=1)
        
        # Stats pane
        self.stats_frame = ctk.CTkFrame(self)
        self.stats_frame.grid(row=0, column=0, columnspan=2, padx=20, pady=20, sticky="new")
        
        self.lbl_title = ctk.CTkLabel(self.stats_frame, text="Dashboard", font=ctk.CTkFont(size=24, weight="bold"))
        self.lbl_title.pack(pady=10)
        
        self.lbl_total_files = ctk.CTkLabel(self.stats_frame, text="Total Files Tracked: 0")
        self.lbl_total_files.pack(pady=5)
        
        self.lbl_pending = ctk.CTkLabel(self.stats_frame, text="Pending Suggestions: 0")
        self.lbl_pending.pack(pady=5)

        # Action Pane
        self.action_frame = ctk.CTkFrame(self)
        self.action_frame.grid(row=1, column=0, columnspan=2, padx=20, pady=20, sticky="nsew")
        
        self.btn_scan = ctk.CTkButton(self.action_frame, text="Scan Now", width=200, height=50, command=self.run_scan)
        self.btn_scan.pack(pady=20)
        
        self.progress_bar = ctk.CTkProgressBar(self.action_frame, width=400)
        self.progress_bar.pack(pady=10)
        self.progress_bar.set(0)
        
        self.lbl_status = ctk.CTkLabel(self.action_frame, text="Ready.")
        self.lbl_status.pack(pady=5)
        
        self.log_frame = ctk.CTkFrame(self.action_frame, fg_color="#1e1e1e", corner_radius=5)
        self.log_frame.pack(pady=10, fill="x", padx=40)
        
        self.log_labels = []
        for _ in range(4):
            lbl = ctk.CTkLabel(self.log_frame, text="", text_color="#00ff00", font=ctk.CTkFont(family="Courier", size=12), anchor="w")
            lbl.pack(fill="x", padx=10, pady=2)
            self.log_labels.append(lbl)
            
        self.log_messages = deque(maxlen=4)
        self.log_queue = queue.Queue()
        self.check_queue()
        
    def check_queue(self):
        try:
            while True:
                msg_type, data = self.log_queue.get_nowait()
                if msg_type == "log":
                    self.log_messages.append(data)
                    for i, lbl in enumerate(self.log_labels):
                        if i < len(self.log_messages):
                            lbl.configure(text=f"> {self.log_messages[i]}")
                        else:
                            lbl.configure(text="")
                elif msg_type == "progress":
                    current, total = data
                    if total > 0:
                        self.progress_bar.set(current / total)
                    self.lbl_status.configure(text=f"Processed {current}/{total} files")
        except queue.Empty:
            pass
        self.after(100, self.check_queue)
        
    def on_show(self):
        self.refresh_stats()
        
    def refresh_stats(self):
        records = self.registry.get_all_records()
        self.lbl_total_files.configure(text=f"Total Files Tracked: {len(records)}")
        
        pending = self.registry.get_pending_suggestions()
        self.lbl_pending.configure(text=f"Pending Suggestions: {len(pending)}")
        
    def run_scan(self):
        self.btn_scan.configure(state="disabled", text="Scanning & Clustering...")
        self.lbl_status.configure(text="Scanning file system and running AI models in background...")
        self.progress_bar.set(0)
        self.log_messages.clear()
        for lbl in self.log_labels:
            lbl.configure(text="")
            
        def progress_cb(current, total):
            self.log_queue.put(("progress", (current, total)))
            
        def log_cb(msg):
            self.log_queue.put(("log", msg))
        
        # Run in thread so UI doesn't freeze
        def background_task():
            try:
                stats = self.scanner.scan(progress_callback=progress_cb, log_callback=log_cb)
                log_cb("Starting clustering logic for newly parsed files...")
                self.organiser.cluster_files()
                log_cb("Analysis and Clustering complete.")
                
                # We schedule the final updates on main thread
                # but we can just use queue for final status texts
                self.log_queue.put(("log", f"Finished! {stats.get('added', 0)} added, {stats.get('updated', 0)} updated."))
                
                # Using lambda with after to safely execute on main thread
                def update_stats_final():
                    self.lbl_status.configure(text=f"Scan complete. Found {stats.get('added', 0)} new, {stats.get('updated', 0)} updated.")
                    self.refresh_stats()
                    self.btn_scan.configure(state="normal", text="Scan Now")
                self.after(0, update_stats_final)
                
            except Exception as e:
                log_cb(f"Critical error: {e}")
                def error_final():
                    self.lbl_status.configure(text=f"Error: {e}")
                    self.btn_scan.configure(state="normal", text="Scan Now")
                self.after(0, error_final)
                
        threading.Thread(target=background_task, daemon=True).start()
