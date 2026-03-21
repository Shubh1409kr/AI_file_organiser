import os
import shutil
import customtkinter as ctk
from core.registry import Registry

class SuggestionsFrame(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.registry = Registry()
        
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        self.lbl_title = ctk.CTkLabel(self, text="Move Suggestions", font=ctk.CTkFont(size=24, weight="bold"))
        self.lbl_title.grid(row=0, column=0, padx=20, pady=20, sticky="w")
        
        # Scrollable frame for list of suggestions
        self.scroll_frame = ctk.CTkScrollableFrame(self)
        self.scroll_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        
        self.btn_refresh = ctk.CTkButton(self, text="Refresh List", command=self.load_suggestions)
        self.btn_refresh.grid(row=2, column=0, padx=20, pady=10, sticky="e")
        
    def on_show(self):
        self.load_suggestions()
        
    def load_suggestions(self):
        # Clear existing
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
            
        pending = self.registry.get_pending_suggestions()
        if not pending:
            lbl = ctk.CTkLabel(self.scroll_frame, text="No pending suggestions at the moment. Run a scan!")
            lbl.pack(pady=20)
            return
            
        for i, file_rec in enumerate(pending):
            row_frame = ctk.CTkFrame(self.scroll_frame)
            row_frame.pack(fill="x", padx=10, pady=5)
            
            lbl_name = ctk.CTkLabel(row_frame, text=file_rec['filename'], font=ctk.CTkFont(weight="bold"))
            lbl_name.pack(side="top", anchor="w", padx=10, pady=(5, 0))
            
            lbl_paths = ctk.CTkLabel(row_frame, text=f"From: {file_rec['absolute_path']}\n  To: {file_rec['suggested_folder']}", justify="left")
            lbl_paths.pack(side="left", anchor="w", padx=10, pady=5)
            
            btn_reject = ctk.CTkButton(row_frame, text="Reject", fg_color="red", width=80, 
                                       command=lambda f=file_rec['file_id']: self.reject_suggestion(f))
            btn_reject.pack(side="right", padx=10, pady=5)
            
            btn_approve = ctk.CTkButton(row_frame, text="Approve Move", fg_color="green", width=120,
                                        command=lambda f=file_rec['file_id'], src=file_rec['absolute_path'], dst=file_rec['suggested_folder']: self.approve_suggestion(f, src, dst))
            btn_approve.pack(side="right", padx=10, pady=5)
            
    def approve_suggestion(self, file_id, src, dst):
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.exists(src):
                shutil.move(src, dst)
            self.registry.approve_move(file_id)
            self.registry.update_file_path_moved(file_id, dst)
            self.load_suggestions()
        except Exception as e:
            print(f"Failed to move file: {e}")
            
    def reject_suggestion(self, file_id):
        self.registry.reject_move(file_id)
        self.load_suggestions()
