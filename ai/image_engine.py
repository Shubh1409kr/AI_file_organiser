import yaml
import ollama

class ImageEngine:
    def __init__(self, config_path: str = "config.yaml"):
        # Load configuration
        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)
            
        self.vision_model = self.config['models']['vision_vlm']
        self.host = self.config['models']['ollama_base_url']

        # Initialize the ollama client pointing to the specific host
        self.client = ollama.Client(host=self.host)

    def describe_image(self, file_path: str) -> str:
        """
        Uses the vision-language model to generate a 1-3 sentence description of an image.
        """
        try:
            prompt = "Describe this image in detail in 1 to 3 sentences. What does it contain?"
            
            # Ollama's generate takes an optional 'images' list containing byte streams or paths
            response = self.client.generate(
                model=self.vision_model, 
                prompt=prompt, 
                images=[file_path]
            )
            return response['response'].strip()
        except Exception as e:
            print(f"Failed to describe image {file_path}: {e}")
            return ""
