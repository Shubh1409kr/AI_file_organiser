import os
import sys

# Add the project root to sys.path so modules like 'ui' and 'core' can be found
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import customtkinter as ctk

from ui.dashboard import DashboardFrame
from ui.suggestions import SuggestionsFrame
from ui.search_panel import SearchFrame
from ui.backup_panel import BackupFrame
from ui.registry_panel import RegistryFrame

ctk.set_appearance_mode("System")  # Modes: "System" (standard), "Dark", "Light"
ctk.set_default_color_theme("blue")  # Themes: "blue" (standard), "green", "dark-blue"

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        # configure window
        self.title("AI File Organiser")
        self.geometry(f"{1100}x{700}")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # configure sidebar
        self.sidebar_frame = ctk.CTkFrame(self, width=200, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(5, weight=1)

        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="AI Organiser", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10))

        self.btn_dashboard = ctk.CTkButton(self.sidebar_frame, text="Dashboard", command=self.show_dashboard)
        self.btn_dashboard.grid(row=1, column=0, padx=20, pady=10)

        self.btn_suggestions = ctk.CTkButton(self.sidebar_frame, text="Suggestions", command=self.show_suggestions)
        self.btn_suggestions.grid(row=2, column=0, padx=20, pady=10)

        self.btn_search = ctk.CTkButton(self.sidebar_frame, text="Search Engine", command=self.show_search)
        self.btn_search.grid(row=3, column=0, padx=20, pady=10)

        self.btn_registry = ctk.CTkButton(self.sidebar_frame, text="Registry View", command=self.show_registry)
        self.btn_registry.grid(row=4, column=0, padx=20, pady=10)

        self.btn_backup = ctk.CTkButton(self.sidebar_frame, text="Backup / Sync", command=self.show_backup)
        self.btn_backup.grid(row=5, column=0, padx=20, pady=10)

        # configure main body frames
        self.frames = {}
        
        self.frames["dashboard"] = DashboardFrame(self)
        self.frames["suggestions"] = SuggestionsFrame(self)
        self.frames["search"] = SearchFrame(self)
        self.frames["registry"] = RegistryFrame(self)
        self.frames["backup"] = BackupFrame(self)
        
        # Select default view
        self.show_dashboard()

    def select_frame_by_name(self, name):
        # hide all frames
        for frame_name, frame in self.frames.items():
            if frame_name == name:
                frame.grid(row=0, column=1, sticky="nsew")
                if hasattr(frame, "on_show"):
                    frame.on_show() # Refresh data when shown
            else:
                frame.grid_forget()

    def show_dashboard(self):
        self.select_frame_by_name("dashboard")

    def show_suggestions(self):
        self.select_frame_by_name("suggestions")

    def show_search(self):
        self.select_frame_by_name("search")

    def show_registry(self):
        self.select_frame_by_name("registry")

    def show_backup(self):
        self.select_frame_by_name("backup")

if __name__ == "__main__":
    app = App()
    app.mainloop()
