import customtkinter as ctk
from core.registry import Registry

class RegistryFrame(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.registry = Registry()
        
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # Header
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
        
        self.lbl_title = ctk.CTkLabel(self.header_frame, text="File Registry", font=ctk.CTkFont(size=24, weight="bold"))
        self.lbl_title.pack(side="left")
        
        self.btn_refresh = ctk.CTkButton(self.header_frame, text="Refresh", width=100, command=self.load_registry)
        self.btn_refresh.pack(side="right")
        
        # Scrollable area for rows
        self.scroll_frame = ctk.CTkScrollableFrame(self)
        self.scroll_frame.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        
    def on_show(self):
        self.load_registry()
        
    def format_size(self, size_bytes):
        if not size_bytes:
            return "0 B"
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} PB"

    def load_registry(self):
        # Clear existing
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
            
        records = self.registry.get_all_records()
        if not records:
            lbl = ctk.CTkLabel(self.scroll_frame, text="Registry is currently empty. Run a scan from the dashboard.")
            lbl.pack(pady=20)
            return

        # Simple count label
        lbl_count = ctk.CTkLabel(self.scroll_frame, text=f"Showing {len(records)} tracked files", font=ctk.CTkFont(weight="bold"))
        lbl_count.pack(anchor="w", pady=(0, 10))

        # We will create rows of cards for files
        for i, file_rec in enumerate(records):
            row_frame = ctk.CTkFrame(self.scroll_frame)
            row_frame.pack(fill="x", padx=5, pady=5)
            
            # Left side content: Name and Path
            left_inner = ctk.CTkFrame(row_frame, fg_color="transparent")
            left_inner.pack(side="left", fill="both", expand=True, padx=10, pady=5)
            
            filename = file_rec.get('filename', 'Unknown')
            lbl_name = ctk.CTkLabel(left_inner, text=filename, font=ctk.CTkFont(weight="bold"))
            lbl_name.pack(anchor="w")
            
            abs_path = file_rec.get('absolute_path', 'Unknown Path')
            lbl_path = ctk.CTkLabel(left_inner, text=abs_path, text_color="gray", justify="left")
            lbl_path.pack(anchor="w")
            
            # Right side content: size and status
            right_inner = ctk.CTkFrame(row_frame, fg_color="transparent")
            right_inner.pack(side="right", padx=10, pady=5)
            
            size_str = self.format_size(file_rec.get('size_bytes', 0))
            lbl_size = ctk.CTkLabel(right_inner, text=size_str, width=80, anchor="e")
            lbl_size.pack(side="top", anchor="e")
            
            status = file_rec.get('suggestion_status', 'none')
            if status == "none":
                status_text = "Tracked"
            else:
                status_text = status.capitalize()
                
            lbl_status = ctk.CTkLabel(right_inner, text=status_text, text_color="green" if status == "moved" else "orange")
            lbl_status.pack(side="bottom", anchor="e")
