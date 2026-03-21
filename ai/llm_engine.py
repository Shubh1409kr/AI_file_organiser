import json
import yaml
import ollama
from typing import List, Dict, Any, Optional

class LLMEngine:
    def __init__(self, config_path: str = "config.yaml"):
        # Load configuration
        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)
            
        self.text_model = self.config['models']['text_llm']
        self.embedding_model = self.config['models']['embedding_model']
        self.host = self.config['models']['ollama_base_url']

        # Initialize the ollama client pointing to the specific host
        self.client = ollama.Client(host=self.host)

    def summarise_file(self, text: str) -> str:
        """Generates a 2-4 sentence summary of the given text."""
        # Truncate text if it's excessively long (e.g. over 8000 tokens proxy)
        truncated_text = text[:30000]
        
        prompt = (
            "You are an AI file assistant. Summarize the following file contents "
            "in 2 to 4 sentences. Focus on the core topic and purpose of the document.\n\n"
            f"CONTENT:\n{truncated_text}\n\nSUMMARY:"
        )
        
        response = self.client.generate(model=self.text_model, prompt=prompt)
        return response['response'].strip()

    def generate_tags(self, text: str, summary: str) -> List[str]:
        """Generates semantic topic/category tags based on text and summary."""
        truncated_text = text[:15000]
        prompt = (
            "Based on the following document content and summary, generate a JSON array "
            "of 3 to 6 short semantic tags categorizing it (e.g. [\"finance\", \"invoice\", \"2024\"]). "
            "Respond ONLY with a valid JSON array of strings.\n\n"
            f"SUMMARY:\n{summary}\n\nCONTENT:\n{truncated_text}\n\nJSON TAGS:"
        )
        
        response = self.client.generate(model=self.text_model, prompt=prompt, format="json")
        try:
            tags = json.loads(response['response'])
            if isinstance(tags, list):
                return [str(t).lower() for t in tags]
        except Exception:
            pass
        return ["untagged"]

    def generate_embedding(self, text: str) -> List[float]:
        """Generates a dense vector embedding for the text using the embedding model."""
        # The embedding model usually has a ~8k token limit; we truncate to ensure it succeeds
        truncated_text = text[:25000]
        if not truncated_text.strip():
            # If text is empty, return a zero embedding of expected dim (1024 for bge-m3)
            return [0.0] * 1024
            
        response = self.client.embeddings(model=self.embedding_model, prompt=truncated_text)
        return response['embedding']

    def suggest_group(self, file_summaries_batch: List[Dict[str, str]]) -> Dict[str, str]:
        """Groups a batch of files under a topic label with a rationale."""
        batch_json = json.dumps(file_summaries_batch, indent=2)
        prompt = (
            "You are an organizer determining the best folder category for these files. "
            "Given this list of files and their summaries, suggest a single broad topic/folder name that fits all of them. "
            "Respond in JSON format with two keys: 'group_label' and 'rationale'.\n\n"
            f"FILES:\n{batch_json}\n\n"
            "JSON RESPONSE:"
        )
        
        response = self.client.generate(model=self.text_model, prompt=prompt, format="json")
        try:
            result = json.loads(response['response'])
            return {
                "group_label": result.get("group_label", "Miscellaneous"),
                "rationale": result.get("rationale", "Automatically grouped.")
            }
        except Exception:
            return {"group_label": "Miscellaneous", "rationale": "Fallback grouping due to parsing failure."}

    def parse_search_query(self, natural_language_query: str) -> Dict[str, Any]:
        """Understands the user search intent."""
        prompt = (
            "Analyze the following search query from a user searching their local files. "
            "Extract keywords, underlying intent, and any hints about file extension or file type. "
            "Respond in JSON format with keys: 'keywords' (list of strings), 'intent' (string), "
            "'file_type_hint' (string, e.g. 'pdf', 'image', 'spreadsheet', or null).\n\n"
            f"QUERY: \"{natural_language_query}\"\n\nJSON:"
        )
        
        response = self.client.generate(model=self.text_model, prompt=prompt, format="json")
        try:
            return json.loads(response['response'])
        except Exception:
            return {"keywords": [natural_language_query], "intent": natural_language_query, "file_type_hint": None}

    def rank_search_results(self, query: str, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Re-ranks candidate search results based on the query."""
        if not candidates:
            return []
            
        prompt = (
            f"Rank the following files based on their relevance to this query: \"{query}\"\n"
            "Return a JSON array of the file IDs ordered from most relevant (index 0) to least relevant.\n"
            "Assume all provided candidates are somewhat biologically relevant to the query but need exact sorting.\n\n"
        )
        
        for cand in candidates:
            prompt += f"- ID: {cand['file_id']} | File: {cand['filename']} | Summary: {cand['ai_summary']}\n"
            
        prompt += "\nJSON ARRAY OF FILE IDs:"
        
        response = self.client.generate(model=self.text_model, prompt=prompt, format="json")
        try:
            ranked_ids = json.loads(response['response'])
            if not isinstance(ranked_ids, list):
                return candidates
                
            # Create a sorting map
            rank_map = {fid: i for i, fid in enumerate(ranked_ids)}
            
            # Sort candidates. Items not in rank_map are put at the end
            candidates.sort(key=lambda x: rank_map.get(x['file_id'], 999))
            return candidates
        except Exception:
            return candidates
