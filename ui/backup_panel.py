import customtkinter as ctk
import yaml
from core.backup import BackupTracker

class BackupFrame(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.config_path = "config.yaml"
        self.tracker = BackupTracker(self.config_path)
        
        with open(self.config_path, "r") as f:
            config = yaml.safe_load(f)
        self.dest_path = config.get('backup', {}).get('default_destination_path', "D:\\AI_File_Organiser_Backup")
        self.pending_file_ids = []
        
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        self.lbl_title = ctk.CTkLabel(self, text="Backup & Sync", font=ctk.CTkFont(size=24, weight="bold"))
        self.lbl_title.grid(row=0, column=0, padx=20, pady=20, sticky="w")
        
        # Top controls
        self.control_frame = ctk.CTkFrame(self)
        self.control_frame.grid(row=1, column=0, padx=20, sticky="ew")
        
        self.btn_generate = ctk.CTkButton(self.control_frame, text="Generate Backup Command", command=self.generate_cmd)
        self.btn_generate.pack(side="left", padx=10, pady=10)
        
        self.btn_mark = ctk.CTkButton(self.control_frame, text="Mark as Backed Up", fg_color="green", command=self.mark_done)
        self.btn_mark.pack(side="left", padx=10, pady=10)
        
        self.cmd_textbox = ctk.CTkTextbox(self.control_frame, height=80, width=500)
        self.cmd_textbox.pack(side="left", padx=10, pady=10, fill="x", expand=True)
        self.cmd_textbox.insert("0.0", "Click 'Generate' to see the robocopy command here...")
        self.cmd_textbox.configure(state="disabled")
        
        # Details list
        self.scroll_frame = ctk.CTkScrollableFrame(self)
        self.scroll_frame.grid(row=2, column=0, padx=20, pady=20, sticky="nsew")
        
    def on_show(self):
        self.refresh_list()
        
    def refresh_list(self):
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
            
        report = self.tracker.get_backup_report()
        needs_backup = report.get('not_backed_up', []) + report.get('modified_since_backup', [])
        self.pending_file_ids = [f['file_id'] for f in needs_backup]
        
        lbl_info = ctk.CTkLabel(self.scroll_frame, text=f"Files needing backup: {len(needs_backup)}", font=ctk.CTkFont(weight="bold"))
        lbl_info.pack(anchor="w", pady=10)
        
        for f in needs_backup:
            lbl = ctk.CTkLabel(self.scroll_frame, text=f"{f['absolute_path']} (Last modified: {f['modified_at']})")
            lbl.pack(anchor="w")

    def generate_cmd(self):
        report = self.tracker.get_backup_report()
        needs_backup = report.get('not_backed_up', []) + report.get('modified_since_backup', [])
        
        # Extract unique directories
        import os
        source_dirs = set(os.path.dirname(f['absolute_path']) for f in needs_backup)
        cmd = self.tracker.generate_backup_command(self.dest_path, source_dirs)
        
        self.cmd_textbox.configure(state="normal")
        self.cmd_textbox.delete("0.0", "end")
        self.cmd_textbox.insert("0.0", cmd)
        self.cmd_textbox.configure(state="disabled")

    def mark_done(self):
        if not self.pending_file_ids:
            return
        self.tracker.mark_backup_complete(self.pending_file_ids, self.dest_path)
        self.cmd_textbox.configure(state="normal")
        self.cmd_textbox.delete("0.0", "end")
        self.cmd_textbox.insert("0.0", "Database updated successfully.")
        self.cmd_textbox.configure(state="disabled")
        self.refresh_list()
