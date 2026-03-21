import sqlite3
import os
import json
import uuid
import datetime
import numpy as np
from typing import List, Dict, Any, Optional, Tuple

class Registry:
    def __init__(self, db_path: str = "data/registry.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self.init_db()

    def get_connection(self):
        return sqlite3.connect(self.db_path)

    def init_db(self):
        """Initialize the SQLite database schema."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Groups table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS groups (
                    group_id TEXT PRIMARY KEY,
                    label TEXT,
                    suggested_folder_path TEXT,
                    created_at DATETIME
                )
            ''')

            # Files table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS files (
                    file_id TEXT PRIMARY KEY,
                    absolute_path TEXT UNIQUE,
                    filename TEXT,
                    extension TEXT,
                    size_bytes INTEGER,
                    created_at DATETIME,
                    modified_at DATETIME,
                    last_scanned_at DATETIME,
                    is_deleted BOOLEAN,
                    raw_text_extract TEXT,
                    ai_summary TEXT,
                    ai_tags TEXT,
                    ai_embedding BLOB,
                    group_id TEXT,
                    suggested_folder TEXT,
                    suggestion_status TEXT,
                    backup_status TEXT,
                    last_backed_up_at DATETIME,
                    backup_destination_path TEXT,
                    FOREIGN KEY(group_id) REFERENCES groups(group_id)
                )
            ''')

            # Scan runs table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS scan_runs (
                    run_id TEXT PRIMARY KEY,
                    started_at DATETIME,
                    completed_at DATETIME,
                    trigger TEXT,
                    files_added INTEGER,
                    files_updated INTEGER,
                    files_deleted INTEGER,
                    errors TEXT
                )
            ''')
            
            conn.commit()

    def upsert_file(self, metadata: Dict[str, Any]) -> str:
        """Insert or update a file record. Returns the file_id."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Check if file exists by absolute_path
            cursor.execute("SELECT file_id FROM files WHERE absolute_path = ?", (metadata['absolute_path'],))
            row = cursor.fetchone()
            
            if row:
                file_id = row[0]
                # Update existing
                fields_to_update = []
                values = []
                for k, v in metadata.items():
                    if k == 'absolute_path':
                        continue
                    if k == 'ai_tags':
                        v = json.dumps(v)
                    elif k == 'ai_embedding' and v is not None:
                        v = np.array(v, dtype=np.float32).tobytes()
                        
                    fields_to_update.append(f"{k} = ?")
                    values.append(v)
                
                if fields_to_update:
                    query = f"UPDATE files SET {', '.join(fields_to_update)} WHERE file_id = ?"
                    values.append(file_id)
                    cursor.execute(query, values)
            else:
                # Insert new
                file_id = str(uuid.uuid4())
                metadata['file_id'] = file_id
                
                # Default status fields if not present
                metadata.setdefault('is_deleted', False)
                metadata.setdefault('suggestion_status', 'none')
                metadata.setdefault('backup_status', 'not_backed_up')
                metadata.setdefault('last_scanned_at', datetime.datetime.now().isoformat())
                
                columns = []
                values = []
                placeholders = []
                for k, v in metadata.items():
                    columns.append(k)
                    if k == 'ai_tags':
                        values.append(json.dumps(v))
                    elif k == 'ai_embedding' and v is not None:
                        values.append(np.array(v, dtype=np.float32).tobytes())
                    else:
                        values.append(v)
                    placeholders.append("?")
                    
                query = f"INSERT INTO files ({', '.join(columns)}) VALUES ({', '.join(placeholders)})"
                cursor.execute(query, values)
            
            conn.commit()
            return file_id

    def mark_deleted(self, file_id: str):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE files SET is_deleted = True WHERE file_id = ?", (file_id,))
            conn.commit()

    def get_pending_suggestions(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM files 
                WHERE suggestion_status = 'pending' AND is_deleted = False
            ''')
            return [dict(row) for row in cursor.fetchall()]

    def approve_move(self, file_id: str):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE files SET suggestion_status = 'approved' WHERE file_id = ?", (file_id,))
            conn.commit()

    def reject_move(self, file_id: str):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE files SET suggestion_status = 'rejected' WHERE file_id = ?", (file_id,))
            conn.commit()
            
    def update_file_path_moved(self, file_id: str, new_path: str):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE files SET absolute_path = ?, suggestion_status = 'moved' WHERE file_id = ?", (new_path, file_id))
            conn.commit()

    def search_by_embedding(self, query_vector: List[float], top_k: int = 20) -> List[Dict[str, Any]]:
        query_np = np.array(query_vector, dtype=np.float32)
        query_norm = np.linalg.norm(query_np)
        if query_norm == 0:
            return []
            
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            # Fetch all non-deleted files that have embeddings
            cursor.execute('''
                SELECT file_id, absolute_path, filename, ai_summary, ai_embedding 
                FROM files 
                WHERE is_deleted = False AND ai_embedding IS NOT NULL
            ''')
            
            results = []
            for row in cursor.fetchall():
                emb_bytes = row['ai_embedding']
                if not emb_bytes:
                    continue
                emb_np = np.frombuffer(emb_bytes, dtype=np.float32)
                
                # Cosine similarity
                emb_norm = np.linalg.norm(emb_np)
                if emb_norm == 0:
                    continue
                    
                similarity = np.dot(query_np, emb_np) / (query_norm * emb_norm)
                results.append((similarity, dict(row)))
                
            # Sort by similarity descending
            results.sort(key=lambda x: x[0], reverse=True)
            
            # Return top_k
            top_results = []
            for sim, row_dict in results[:top_k]:
                row_dict['similarity_score'] = float(sim)
                del row_dict['ai_embedding'] # omit binary data from result
                top_results.append(row_dict)
                
            return top_results

    def get_backup_report(self) -> Dict[str, List[Dict[str, Any]]]:
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM files WHERE is_deleted = False")
            
            report = {
                'backed_up': [],
                'modified_since_backup': [],
                'not_backed_up': []
            }
            
            for row in cursor.fetchall():
                status = row['backup_status']
                if status in report:
                    report[status].append(dict(row))
                else:
                    report['not_backed_up'].append(dict(row))
                    
            return report

    def update_backup_status(self, file_id: str, status: str, timestamp: str, destination: str):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE files 
                SET backup_status = ?, last_backed_up_at = ?, backup_destination_path = ?
                WHERE file_id = ?
            ''', (status, timestamp, destination, file_id))
            conn.commit()

    def get_all_records(self) -> List[Dict[str, Any]]:
        """Used by clustering engine"""
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM files WHERE is_deleted = False")
            return [dict(row) for row in cursor.fetchall()]

    def upsert_group(self, group_id: str, label: str, suggested_folder_path: str):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO groups (group_id, label, suggested_folder_path, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(group_id) DO UPDATE SET 
                label=excluded.label, suggested_folder_path=excluded.suggested_folder_path
            ''', (group_id, label, suggested_folder_path, datetime.datetime.now().isoformat()))
            conn.commit()

    def log_scan_run(self, run_id: str, started_at: str, completed_at: str, trigger: str, added: int, updated: int, deleted: int, errors: List[str]):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO scan_runs (run_id, started_at, completed_at, trigger, files_added, files_updated, files_deleted, errors)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (run_id, started_at, completed_at, trigger, added, updated, deleted, json.dumps(errors)))
            conn.commit()
