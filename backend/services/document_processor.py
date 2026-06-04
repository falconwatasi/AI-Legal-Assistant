import os
import re
import json
import uuid
from pathlib import Path
from io import BytesIO

import fitz
from PIL import Image, ImageFilter, ImageEnhance

from core.logging import get_logger
from core.exceptions import DocumentProcessingError

logger = get_logger(__name__)

try:
    import pytesseract
    HAS_TESSERACT = True
except ImportError:
    HAS_TESSERACT = False
    logger.warning("pytesseract not available — OCR disabled")

try:
    from pdf2image import convert_from_path
    HAS_PDF2IMAGE = True
except ImportError:
    HAS_PDF2IMAGE = False
    logger.warning("pdf2image not available — scanned PDF OCR disabled")


SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp", ".txt"}


class DocumentProcessor:
    """Processes messy legal documents into clean, structured output."""

    def __init__(self):
        self.tesseract_available = HAS_TESSERACT
        self.pdf2image_available = HAS_PDF2IMAGE

    async def process_document(self, file_path: str, document_id: str) -> dict:
        """Main entry point: process a document and return extracted data.

        Returns:
            dict with keys: raw_text, cleaned_text, structured_fields,
                           page_count, avg_confidence, errors
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise DocumentProcessingError(f"File not found: {file_path}")

        ext = file_path.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise DocumentProcessingError(
                f"Unsupported file type: {ext}",
                detail=f"Supported types: {', '.join(SUPPORTED_EXTENSIONS)}"
            )

        logger.info("processing_document", document_id=document_id, file_type=ext)

        errors = []
        try:
            if ext == ".pdf":
                result = await self._process_pdf(file_path)
            elif ext == ".txt":
                result = await self._process_text(file_path)
            else:
                result = await self._process_image(file_path)
        except Exception as e:
            logger.error("extraction_failed", error=str(e))
            errors.append(f"Extraction error: {str(e)}")
            result = {"raw_text": "", "page_count": 0, "confidence_scores": []}

        raw_text = result.get("raw_text", "")
        page_count = result.get("page_count", 1)
        confidence_scores = result.get("confidence_scores", [])

        cleaned_text = self._clean_text(raw_text)

        structured_fields = self._extract_structured_fields(cleaned_text)

        avg_confidence = (
            sum(confidence_scores) / len(confidence_scores)
            if confidence_scores else 0.0
        )

        return {
            "raw_text": raw_text,
            "cleaned_text": cleaned_text,
            "structured_fields": structured_fields,
            "page_count": page_count,
            "avg_confidence": round(avg_confidence, 2),
            "errors": errors,
        }

    async def _process_pdf(self, file_path: Path) -> dict:
        """Process a PDF file — try text extraction first, OCR as fallback."""
        doc = fitz.open(str(file_path))
        pages_text = []
        confidence_scores = []
        used_ocr = False

        for page_num in range(len(doc)):
            page = doc[page_num]

            text = page.get_text("text").strip()

            if len(text) > 50:
                pages_text.append(f"--- Page {page_num + 1} ---\n{text}")
                confidence_scores.append(0.95)
            else:
                used_ocr = True
                ocr_result = self._ocr_pdf_page(page, page_num)
                pages_text.append(f"--- Page {page_num + 1} ---\n{ocr_result['text']}")
                confidence_scores.append(ocr_result["confidence"])

        doc.close()

        raw_text = "\n\n".join(pages_text)
        if used_ocr:
            logger.info("pdf_ocr_used", pages=len(pages_text))

        return {
            "raw_text": raw_text,
            "page_count": len(pages_text),
            "confidence_scores": confidence_scores,
        }

    def _ocr_pdf_page(self, page, page_num: int) -> dict:
        """OCR a single PDF page."""
        if not self.tesseract_available:
            return {"text": "[OCR unavailable — install pytesseract]", "confidence": 0.0}

        try:
            pix = page.get_pixmap(dpi=300)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

            img = self._preprocess_image(img)

            ocr_data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)

            words = []
            confidences = []
            for i, word in enumerate(ocr_data["text"]):
                if word.strip():
                    words.append(word)
                    conf = int(ocr_data["conf"][i])
                    if conf > 0:
                        confidences.append(conf / 100.0)

            text = " ".join(words)
            avg_conf = sum(confidences) / len(confidences) if confidences else 0.0

            text = self._mark_unclear_sections(ocr_data)

            return {"text": text, "confidence": round(avg_conf, 2)}

        except Exception as e:
            logger.error("ocr_page_failed", page=page_num, error=str(e))
            return {"text": f"[OCR failed for page {page_num + 1}]", "confidence": 0.0}

    async def _process_text(self, file_path: Path) -> dict:
        """Process a plain text file directly — no OCR needed."""
        try:
            text = file_path.read_text(encoding="utf-8", errors="replace")
            return {
                "raw_text": text,
                "page_count": max(1, text.count("\f") + 1),
                "confidence_scores": [1.0],
            }
        except Exception as e:
            logger.error("text_file_read_failed", error=str(e))
            return {
                "raw_text": f"[Text read failed: {str(e)}]",
                "page_count": 1,
                "confidence_scores": [0.0],
            }

    async def _process_image(self, file_path: Path) -> dict:
        """Process an image file with OCR."""
        if not self.tesseract_available:
            return {
                "raw_text": "[OCR unavailable — install pytesseract]",
                "page_count": 1,
                "confidence_scores": [0.0],
            }

        try:
            img = Image.open(file_path)

            if img.size[0] < 1000 or img.size[1] < 1000:
                scale = max(2000 / img.size[0], 2000 / img.size[1])
                new_size = (int(img.size[0] * scale), int(img.size[1] * scale))
                img = img.resize(new_size, Image.LANCZOS)

            img = self._preprocess_image(img)

            ocr_data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            text = self._mark_unclear_sections(ocr_data)

            confidences = [
                int(c) / 100.0
                for c, w in zip(ocr_data["conf"], ocr_data["text"])
                if w.strip() and int(c) > 0
            ]
            avg_conf = sum(confidences) / len(confidences) if confidences else 0.0

            return {
                "raw_text": text,
                "page_count": 1,
                "confidence_scores": [round(avg_conf, 2)],
            }
        except Exception as e:
            logger.error("image_processing_failed", error=str(e))
            return {
                "raw_text": f"[Image processing failed: {str(e)}]",
                "page_count": 1,
                "confidence_scores": [0.0],
            }

    def _preprocess_image(self, img: Image.Image) -> Image.Image:
        """Preprocess image for better OCR: grayscale, binarize, denoise."""
        if img.mode != "L":
            img = img.convert("L")

        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(2.0)

        img = img.filter(ImageFilter.SHARPEN)

        img = img.point(lambda x: 0 if x < 140 else 255, "1")

        return img

    def _mark_unclear_sections(self, ocr_data: dict) -> str:
        """Build text from OCR data, marking low-confidence words as [UNCLEAR]."""
        lines = {}
        for i, word in enumerate(ocr_data["text"]):
            if not word.strip():
                continue
            line_num = ocr_data["line_num"][i]
            block_num = ocr_data["block_num"][i]
            key = (block_num, line_num)

            conf = int(ocr_data["conf"][i])
            if conf < 30:
                word = f"[UNCLEAR:{word}]"
            elif conf < 50:
                word = f"[LOW_CONF:{word}]"

            if key not in lines:
                lines[key] = []
            lines[key].append(word)

        result = []
        for key in sorted(lines.keys()):
            result.append(" ".join(lines[key]))

        return "\n".join(result)

    def _clean_text(self, text: str) -> str:
        """Clean extracted text: normalize whitespace, fix common OCR errors."""
        if not text:
            return ""

        text = text.replace("\r\n", "\n").replace("\r", "\n")

        text = re.sub(r"\n{4,}", "\n\n\n", text)

        replacements = {
            "rn ": "m ",
            " l ": " I ",
            "0f ": "of ",
            "tbe ": "the ",
            "witb ": "with ",
        }
        for old, new in replacements.items():
            text = text.replace(old, new)

        text = text.replace("\u201c", '"').replace("\u201d", '"')
        text = text.replace("\u2018", "'").replace("\u2019", "'")

        text = "".join(c for c in text if c.isprintable() or c in "\n\t")

        return text.strip()

    def _extract_structured_fields(self, text: str) -> dict:
        """Extract structured fields from text using regex patterns."""
        fields = {
            "document_type": self._classify_document(text),
            "parties": self._extract_parties(text),
            "dates": self._extract_dates(text),
            "case_numbers": self._extract_case_numbers(text),
            "key_clauses": self._extract_key_clauses(text),
            "summary": text[:500] + "..." if len(text) > 500 else text,
        }
        return fields

    def _classify_document(self, text: str) -> str:
        """Classify document type based on content."""
        text_lower = text.lower()
        if any(w in text_lower for w in ["lease", "tenant", "landlord", "rent"]):
            return "lease_agreement"
        if any(w in text_lower for w in ["contract", "agreement", "parties agree"]):
            return "contract"
        if any(w in text_lower for w in ["court", "plaintiff", "defendant", "verdict"]):
            return "court_document"
        if any(w in text_lower for w in ["memo", "memorandum", "re:", "from:", "to:"]):
            return "memorandum"
        if any(w in text_lower for w in ["notice", "hereby notified"]):
            return "notice"
        if any(w in text_lower for w in ["deed", "property", "conveyance"]):
            return "deed"
        return "general_legal_document"

    def _extract_parties(self, text: str) -> list[str]:
        """Extract party names from text."""
        parties = []
        patterns = [
            r"(?:between|by and between)\s+(.+?)\s+(?:and|,)\s+(.+?)(?:\.|,|\n)",
            r"(?:Plaintiff|PLAINTIFF)[:\s]+(.+?)(?:\n|,)",
            r"(?:Defendant|DEFENDANT)[:\s]+(.+?)(?:\n|,)",
            r"(?:Landlord|LANDLORD)[:\s]+(.+?)(?:\n|,)",
            r"(?:Tenant|TENANT)[:\s]+(.+?)(?:\n|,)",
            r"(?:Party A|PARTY A)[:\s]+(.+?)(?:\n|,)",
            r"(?:Party B|PARTY B)[:\s]+(.+?)(?:\n|,)",
        ]
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    parties.extend([m.strip() for m in match if m.strip()])
                else:
                    parties.append(match.strip())
        seen = set()
        unique = []
        for p in parties:
            if p.lower() not in seen and len(p) > 2:
                seen.add(p.lower())
                unique.append(p)
        return unique[:10]  # Limit to 10 parties

    def _extract_dates(self, text: str) -> list[dict]:
        """Extract dates with context from text."""
        dates = []
        patterns = [
            (r"(\w+\s+\d{1,2},?\s+\d{4})", "full_date"),
            (r"(\d{1,2}/\d{1,2}/\d{2,4})", "numeric_date"),
            (r"(\d{1,2}-\d{1,2}-\d{2,4})", "numeric_date"),
            (r"(\d{4}-\d{2}-\d{2})", "iso_date"),
        ]
        for pattern, date_type in patterns:
            for match in re.finditer(pattern, text):
                start = max(0, match.start() - 50)
                end = min(len(text), match.end() + 50)
                context = text[start:end].replace("\n", " ").strip()
                dates.append({
                    "date": match.group(1),
                    "type": date_type,
                    "context": context,
                })
        return dates[:20]

    def _extract_case_numbers(self, text: str) -> list[str]:
        """Extract case/reference numbers."""
        patterns = [
            r"(?:Case|Cause|Docket)\s*(?:No\.?|Number|#)\s*[:\s]*([A-Z0-9\-/]+)",
            r"(?:File|Ref|Reference)\s*(?:No\.?|Number|#)\s*[:\s]*([A-Z0-9\-/]+)",
        ]
        numbers = []
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            numbers.extend(matches)
        return list(set(numbers))[:10]

    def _extract_key_clauses(self, text: str) -> list[dict]:
        """Extract key clauses/sections from text."""
        clauses = []
        pattern = r"(?:^|\n)\s*(?:(?:Section|Article|Clause)\s+\d+[.:]\s*|(?:\d+\.)+\s*)(.+?)(?:\n|$)"
        matches = re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE)
        for i, match in enumerate(matches):
            if i >= 15:
                break
            title = match.group(1).strip()
            if len(title) > 5:
                start = match.end()
                content = text[start:start + 200].strip()
                clauses.append({
                    "title": title[:100],
                    "preview": content[:200],
                })
        return clauses


_processor = DocumentProcessor()


async def process_document(file_path: str, document_id: str) -> dict:
    """Process a document and return extracted data."""
    return await _processor.process_document(file_path, document_id)
