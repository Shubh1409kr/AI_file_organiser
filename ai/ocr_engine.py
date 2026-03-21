import fitz  # PyMuPDF
import pytesseract
from PIL import Image

# Configure tesseract executable path for Windows
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

class OCREngine:
    def __init__(self):
        """Initializes the OCR engine. Expects Tesseract to be in system PATH."""
        pass

    def extract_text_from_pdf(self, file_path: str) -> str:
        """
        Extracts text from a PDF. 
        If a page yields < 50 chars of text, it rasterizes the page and runs Tesseract OCR.
        """
        text = ""
        try:
            doc = fitz.open(file_path)
            for page in doc:
                page_text = page.get_text()
                
                # If page is mostly empty or scanned, fallback to OCR
                if len(page_text.strip()) < 50:
                    try:
                        pix = page.get_pixmap(dpi=150) # 150 DPI is decent for OCR
                        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                        page_text = pytesseract.image_to_string(img)
                    except Exception as e:
                        # Tesseract may not be installed or configured properly
                        print(f"OCR failed for {file_path}, page {page.number}: {e}")
                        
                text += page_text + "\n"
        except Exception as e:
            print(f"Failed to read PDF {file_path}: {e}")
            
        return text.strip()

    def extract_text_from_image_doc(self, file_path: str) -> str:
        """
        Extracts text directly from an image file (e.g. scanned receipt).
        """
        try:
            img = Image.open(file_path)
            return pytesseract.image_to_string(img).strip()
        except Exception as e:
            print(f"Failed to run OCR on image document {file_path}: {e}")
            return ""
