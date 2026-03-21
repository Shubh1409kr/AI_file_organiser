import os
import uuid
import numpy as np
from sklearn.cluster import KMeans
from typing import List, Dict, Any
from core.registry import Registry
from ai.llm_engine import LLMEngine

class Organiser:
    def __init__(self, config_path: str = "config.yaml"):
        self.registry = Registry()
        self.llm = LLMEngine(config_path)
        # Using a dummy default destination for organized files, can be configured later
        self.organised_base_path = "C:\\AI_Organised_Files"

    def cluster_files(self, n_clusters: int = 5) -> Dict[str, List[Dict[str, Any]]]:
        """
        Clusters files based on embedding similarities.
        Assigns an AI-generated group name and proposes file moves.
        """
        records = self.registry.get_all_records()
        # Only cluster files that haven't been moved yet
        valid_records = [r for r in records if r['ai_embedding'] is not None and r['suggestion_status'] not in ('moved', 'approved')]
        
        if not valid_records:
            print("No files eligible for clustering.")
            return {}
            
        embeddings = []
        for r in valid_records:
            emb_np = np.frombuffer(r['ai_embedding'], dtype=np.float32)
            embeddings.append(emb_np)
            
        n_clusters = min(n_clusters, len(valid_records))
        print(f"Clustering {len(valid_records)} files into {n_clusters} clusters...")
        
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init="auto")
        labels = kmeans.fit_predict(embeddings)
        
        clusters = {i: [] for i in range(n_clusters)}
        for label, record in zip(labels, valid_records):
            clusters[label].append(record)
            
        group_mapping = {}
        for cluster_id, files in clusters.items():
            if not files:
                continue
            
            # Ask LLM for naming this group
            sample = [{"filename": f["filename"], "summary": f["ai_summary"]} for f in files[:10]]
            group_suggestion = self.llm.suggest_group(sample)
            
            group_id = str(uuid.uuid4())
            label = group_suggestion.get("group_label", f"Category_{cluster_id}")
            suggested_path = os.path.join(self.organised_base_path, label.replace("/", "-"))
            
            self.registry.upsert_group(group_id, label, suggested_path)
            print(f"Created group '{label}' with {len(files)} files.")
            
            for f in files:
                # Propose new path
                file_dest = os.path.join(suggested_path, f["filename"])
                f["group_id"] = group_id
                f["suggested_folder"] = file_dest
                f["suggestion_status"] = "pending"
                if "ai_embedding" in f:
                    del f["ai_embedding"] # don't resend blob
                if "ai_tags" in f and isinstance(f["ai_tags"], str):
                    # It's a string from DB, we can skip updating tags or parse it
                    del f["ai_tags"]
                    
                self.registry.upsert_file(f)
                
            group_mapping[label] = files
            
        return group_mapping

    def diff_with_current_structure(self) -> List[Dict[str, Any]]:
        """Identify if any file has drifted from its assigned organized folder manually by user."""
        out_of_place = []
        records = self.registry.get_all_records()
        for r in records:
            if r['suggestion_status'] == 'moved':
                # File was supposed to be at r['absolute_path']. Let's check.
                if not os.path.exists(r['absolute_path']):
                    out_of_place.append(r)
        return out_of_place
