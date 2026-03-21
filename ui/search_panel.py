import os
import threading
import customtkinter as ctk
from search.search_engine import SearchEngine

class SearchFrame(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.config_path = "config.yaml"
        # We instantiate it on demand or lazily to avoid holding too much memory here
        self.search_engine = None

        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.lbl_title = ctk.CTkLabel(self, text="Semantic Search", font=ctk.CTkFont(size=24, weight="bold"))
        self.lbl_title.grid(row=0, column=0, padx=20, pady=20, sticky="w")

        # Search bar
        self.search_bar_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.search_bar_frame.grid(row=1, column=0, padx=20, pady=(0, 10), sticky="ew")
        self.search_bar_frame.grid_columnconfigure(0, weight=1)

        self.entry_query = ctk.CTkEntry(self.search_bar_frame, placeholder_text="e.g. Find my tax documents from last year...")
        self.entry_query.grid(row=0, column=0, ipady=5, sticky="ew")
        
        self.btn_search = ctk.CTkButton(self.search_bar_frame, text="Search", command=self.run_search)
        self.btn_search.grid(row=0, column=1, padx=10)

        # Results area
        self.results_frame = ctk.CTkScrollableFrame(self)
        self.results_frame.grid(row=2, column=0, padx=20, pady=10, sticky="nsew")

    def run_search(self):
        query = self.entry_query.get().strip()
        if not query:
            return
            
        self.btn_search.configure(state="disabled", text="Searching...")
        
        for widget in self.results_frame.winfo_children():
            widget.destroy()
            
        lbl_status = ctk.CTkLabel(self.results_frame, text="Running AI search (this may take a few seconds)...")
        lbl_status.pack(pady=20)

        def background_search():
            try:
                if self.search_engine is None:
                    self.search_engine = SearchEngine(self.config_path)
                    
                results = self.search_engine.search(query)
                self.show_results(results, lbl_status)
            except Exception as e:
                lbl_status.configure(text=f"Error executing search: {e}")
            finally:
                self.btn_search.configure(state="normal", text="Search")

        threading.Thread(target=background_search, daemon=True).start()

    def show_results(self, results, status_label):
        status_label.destroy()
        
        if not results:
            lbl = ctk.CTkLabel(self.results_frame, text="No matches found.")
            lbl.pack(pady=20)
            return
            
        for r in results:
            card = ctk.CTkFrame(self.results_frame)
            card.pack(fill="x", padx=10, pady=10)
            
            lbl_name = ctk.CTkLabel(card, text=r['filename'], font=ctk.CTkFont(weight="bold"))
            lbl_name.pack(anchor="w", padx=10, pady=(5, 0))
            
            lbl_path = ctk.CTkLabel(card, text=r['absolute_path'], text_color="gray")
            lbl_path.pack(anchor="w", padx=10)
            
            summary = r.get('ai_summary', 'No summary available.')
            lbl_sum = ctk.CTkLabel(card, text=summary, wraplength=700, justify="left")
            lbl_sum.pack(anchor="w", padx=10, pady=(5, 10))
            
            btn_open = ctk.CTkButton(card, text="Open File", width=100,
                                     command=lambda path=r['absolute_path']: os.startfile(path))
            btn_open.pack(side="right", padx=10, pady=10)
