import os
import yaml
import fnmatch
import datetime
import traceback
from typing import List, Dict, Any

from core.registry import Registry
from ai.llm_engine import LLMEngine
from ai.ocr_engine import OCREngine
from ai.image_engine import ImageEngine

class FileScanner:
    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)
            
        self.roots = self.config['scan']['root_directories']
        self.exclusions = self.config['scan']['exclusion_patterns']
        self.min_size = self.config['scan'].get('min_file_size_bytes', 1024)
        
        self.registry = Registry()
        self.llm = LLMEngine(config_path)
        self.ocr = OCREngine()
        self.image_engine = ImageEngine(config_path)
        
        # Define image extensions that should trigger the VLM
        self.image_exts = {'.jpg', '.jpeg', '.png', '.webp', '.bmp'}

    def is_excluded(self, path: str) -> bool:
        """Checks if a file path matches any exclusion pattern."""
        for pattern in self.exclusions:
            if fnmatch.fnmatch(path, pattern) or fnmatch.fnmatch(os.path.dirname(path), pattern):
                return True
        return False

    def process_file_content(self, filepath: str, ext: str, log_callback=None) -> Dict[str, Any]:
        """Extracts text, summary, tags, and embeddings for a single file."""
        raw_text = ""
        ai_summary = ""
        ai_tags = []
        ai_embedding = None
        
        try:
            # Check for executable/installation files first
            if ext == '.exe':
                if log_callback: log_callback(f"Identified {os.path.basename(filepath)} as executable.")
                raw_text = "Windows Executable / Installation File"
                ai_summary = "Installation executable."
                ai_tags = ["installation_files", "executable", "software"]
                embed_text = f"{ai_summary} {' '.join(ai_tags)}"
                ai_embedding = self.llm.generate_embedding(embed_text)
            else:
                # 1. Content Extraction
                if ext in {'.pdf'}:
                    if log_callback: log_callback(f"Running OCR on PDF: {os.path.basename(filepath)}")
                    raw_text = self.ocr.extract_text_from_pdf(filepath)
                elif ext in self.image_exts:
                    if log_callback: log_callback(f"Analyzing Image: {os.path.basename(filepath)}")
                    raw_text = self.ocr.extract_text_from_image_doc(filepath)
                    description = self.image_engine.describe_image(filepath)
                    raw_text = f"Image Description: {description}\n\nRecognized Text: {raw_text}".strip()
                else:
                    if log_callback: log_callback(f"Reading text from: {os.path.basename(filepath)}")
                    try:
                        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                            raw_text = f.read(150000)
                    except Exception:
                        raw_text = ""
                
                # 2. LLM Operations (Summarize, Tag, Embed)
                if raw_text:
                    if log_callback: log_callback(f"Generating AI metadata for: {os.path.basename(filepath)}")
                    ai_summary = self.llm.summarise_file(raw_text)
                    ai_tags = self.llm.generate_tags(raw_text, ai_summary)
                    embed_text = f"{ai_summary} {' '.join(ai_tags)}"
                    ai_embedding = self.llm.generate_embedding(embed_text)
                    if log_callback: log_callback(f"Generated AI metadata with {(len(ai_tags) if ai_tags else 0)} tags.")
                
        except Exception as e:
            if log_callback: log_callback(f"Error processing {os.path.basename(filepath)}")
            print(f"Error extracting content for {filepath}: {e}")
            traceback.print_exc()
            
        return {
            "raw_text_extract": raw_text,
            "ai_summary": ai_summary,
            "ai_tags": ai_tags,
            "ai_embedding": ai_embedding
        }

    def scan(self, progress_callback=None, log_callback=None) -> Dict[str, int]:
        """Crawls directories, discovers files, and processes new/changed files."""
        if log_callback: log_callback("Starting file scan run...")
        print("Starting file scan run...")
        stats = {"added": 0, "updated": 0, "deleted": 0, "errors": []}
        
        scanned_paths = set()
        valid_files_to_scan = []

        if log_callback: log_callback("Discovering files...")
        
        # Pre-scan: discover files
        for root_dir in self.roots:
            if not os.path.exists(root_dir):
                if log_callback: log_callback(f"Warning: Scan root {root_dir} does not exist.")
                continue
                
            for dirpath, dirnames, filenames in os.walk(root_dir):
                dirnames[:] = [d for d in dirnames if not self.is_excluded(os.path.join(dirpath, d))]
                
                for filename in filenames:
                    filepath = os.path.join(dirpath, filename)
                    
                    if self.is_excluded(filepath):
                        continue
                        
                    if filename.startswith('.') or filename.startswith('~'):
                        continue
                        
                    try:
                        file_stat = os.stat(filepath)
                        if file_stat.st_size < self.min_size:
                            continue
                        valid_files_to_scan.append((filepath, filename, file_stat))
                    except Exception:
                        pass
        
        total_files = len(valid_files_to_scan)
        if log_callback: log_callback(f"Found {total_files} files matching criteria.")
        
        # Process files
        for i, (filepath, filename, file_stat) in enumerate(valid_files_to_scan):
            scanned_paths.add(filepath)
            
            try:
                # Get existing record
                with self.registry.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT file_id, modified_at, size_bytes FROM files WHERE absolute_path = ?", (filepath,))
                    row = cursor.fetchone()
                    
                mtime = datetime.datetime.fromtimestamp(file_stat.st_mtime).isoformat()
                ctime = datetime.datetime.fromtimestamp(file_stat.st_ctime).isoformat()
                
                metadata = {
                    "absolute_path": filepath,
                    "filename": filename,
                    "extension": os.path.splitext(filename)[1].lower(),
                    "size_bytes": file_stat.st_size,
                    "created_at": ctime,
                    "modified_at": mtime,
                    "last_scanned_at": datetime.datetime.now().isoformat(),
                    "is_deleted": False
                }

                if row:
                    file_id, db_mtime, db_size = row
                    if mtime != db_mtime or file_stat.st_size != db_size:
                        if log_callback: log_callback(f"Updating changed file: {filename}")
                        insights = self.process_file_content(filepath, metadata["extension"], log_callback)
                        metadata.update(insights)
                        self.registry.upsert_file(metadata)
                        stats["updated"] += 1
                        if log_callback: log_callback(f"Successfully updated {filename}")
                    else:
                        # Just update last_scanned_at
                        self.registry.upsert_file(metadata)
                else:
                    if log_callback: log_callback(f"Indexing new file: {filename}")
                    insights = self.process_file_content(filepath, metadata["extension"], log_callback)
                    metadata.update(insights)
                    self.registry.upsert_file(metadata)
                    stats["added"] += 1
                    if log_callback: log_callback(f"Successfully indexed {filename}")
                    
            except Exception as e:
                msg = f"Error scanning file {filepath}: {e}"
                print(msg)
                if log_callback: log_callback(f"Error on {filename}: {e}")
                stats["errors"].append(msg)
            
            # Fire progress update
            if progress_callback:
                progress_callback(i + 1, total_files)
                
        # Detect Deletions
        if log_callback: log_callback("Checking for deleted files...")
        with self.registry.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT file_id, absolute_path FROM files WHERE is_deleted = False")
            all_db_files = cursor.fetchall()
            
        for file_id, abspath in all_db_files:
            if not os.path.exists(abspath):
                if log_callback: log_callback(f"Detected deletion: {os.path.basename(abspath)}")
                print(f"File deleted from disk: {abspath}")
                self.registry.mark_deleted(file_id)
                stats["deleted"] += 1
                
        print(f"Scan complete: {stats}")
        if log_callback: log_callback(f"Scan complete. Added: {stats['added']}, Updated: {stats['updated']}, Deleted: {stats['deleted']}")
        return stats
