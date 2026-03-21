from core.registry import Registry
from ai.llm_engine import LLMEngine
from typing import List, Dict, Any

class SearchEngine:
    def __init__(self, config_path: str = "config.yaml"):
        self.registry = Registry()
        self.llm = LLMEngine(config_path)

    def search(self, query_string: str) -> List[Dict[str, Any]]:
        """Executes a natural language search against the local file registry."""
        print(f"Searching for: '{query_string}'")
        
        # 1. Parse intent
        parsed = self.llm.parse_search_query(query_string)
        print(f"Parsed Intent: {parsed}")
        
        # 2. Create embedding for the query
        query_vector = self.llm.generate_embedding(query_string)
        
        # 3. Fetch similar files from registry
        results = self.registry.search_by_embedding(query_vector, top_k=20)
        if not results:
            print("No matching results found in the database.")
            return []
            
        # Optional Hybrid Filtering: filter by file type hint if found
        type_hint = parsed.get("file_type_hint")
        if type_hint and isinstance(type_hint, str):
            hint = type_hint.lower()
            filtered = []
            for r in results:
                ext = r.get("extension", "").lower()
                # Basic heuristics for filtering
                if "pdf" in hint and ext == ".pdf":
                    filtered.append(r)
                elif ("image" in hint or "photo" in hint) and ext in [".jpg", ".png", ".jpeg", ".webp"]:
                    filtered.append(r)
                elif "spreadsheet" in hint and ext in [".xlsx", ".csv"]:
                    filtered.append(r)
                else:
                    filtered.append(r) # fallback is to keep it if unsure
            if filtered:
                results = filtered

        # 4. LLM-based re-ranking for highest precision
        final_results = self.llm.rank_search_results(query_string, results[:10]) # Only rerank top 10 for speed
        
        return final_results
