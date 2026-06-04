import difflib
import json
import re
from typing import Optional

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage

from core.logging import get_logger
from core.exceptions import EditAnalysisError
from config import get_settings
from pydantic import BaseModel, Field

class EditCategory(BaseModel):
    category: str
    description: str
    original_text: str
    edited_text: str

class Pattern(BaseModel):
    pattern_type: str
    description: str
    instruction: str

class EditAnalysis(BaseModel):
    edit_categories: list[EditCategory]
    patterns: list[Pattern]


logger = get_logger(__name__)

EDIT_CLASSIFICATION_PROMPT = """You are an expert legal document analyst.
Analyze the following diff between an AI-generated legal memo (original) and the operator's edited version.

Diff:
{diff}

Classify the edits into these categories:
- factual_correction: Wrong fact corrected
- structural_change: Section reordered, added, or removed
- tone_adjustment: Formality, wording, or style changed
- addition: New content the AI missed
- deletion: Content that should not be included
- citation_fix: Wrong or missing citation corrected

Also extract 1-5 reusable improvement rules/patterns from these edits.
Each pattern should be a general instruction that would help the AI avoid this mistake in the future.
"""


class EditAnalyzer:
    """Analyzes operator edits to extract patterns for improvement."""

    def __init__(self):
        self.settings = get_settings()
        self._llm: Optional[ChatGoogleGenerativeAI] = None

    def _get_llm(self) -> ChatGoogleGenerativeAI:
        if self._llm is None:
            if not self.settings.google_api_key:
                raise EditAnalysisError(
                    "Google API key not configured",
                    detail="Set GOOGLE_API_KEY in .env file",
                )
            self._llm = ChatGoogleGenerativeAI(
                model=self.settings.llm_model,
                temperature=0.1,
                max_output_tokens=4096,
                google_api_key=self.settings.google_api_key,
            )
        return self._llm

    def compute_diff(self, original: str, edited: str) -> dict:
        """Compute unified diff and edit statistics between two texts."""
        original_lines = original.splitlines(keepends=True)
        edited_lines = edited.splitlines(keepends=True)

        diff_lines = list(
            difflib.unified_diff(
                original_lines,
                edited_lines,
                fromfile="original",
                tofile="edited",
                n=3,
            )
        )

        diff_text = "".join(diff_lines)

        added = sum(1 for l in diff_lines if l.startswith("+") and not l.startswith("+++"))
        deleted = sum(1 for l in diff_lines if l.startswith("-") and not l.startswith("---"))

        edit_distance = self._compute_edit_distance_estimate(original, edited)

        return {
            "diff_text": diff_text[:5000],
            "added_lines": added,
            "deleted_lines": deleted,
            "edit_distance": edit_distance,
            "diff_summary": f"+{added} lines added, -{deleted} lines removed, ~{edit_distance} chars changed",
        }

    def _compute_edit_distance_estimate(self, a: str, b: str) -> int:
        """Estimate character-level edit distance (fast approximation)."""
        matcher = difflib.SequenceMatcher(None, a, b)
        return sum(
            max(len(a[i1:i2]), len(b[j1:j2]))
            for op, i1, i2, j1, j2 in matcher.get_opcodes()
            if op != "equal"
        )

    async def analyze_edit(self, original: str, edited: str) -> dict:
        """Full edit analysis pipeline.

        Returns:
            dict with diff_info, edit_categories, extracted_patterns
        """
        diff_info = self.compute_diff(original, edited)

        if diff_info["edit_distance"] < 5:
            logger.info("trivial_edit_skipped")
            return {
                **diff_info,
                "edit_categories": [],
                "extracted_patterns": [],
            }

        try:
            categories, patterns = await self._classify_with_llm(
                diff_info["diff_text"]
            )
        except Exception as e:
            print("FULL ERROR:", repr(e))
            logger.error("llm_classification_failed", error=str(e))
            categories, patterns = self._heuristic_classify(diff_info)

        return {
            **diff_info,
            "edit_categories": categories,
            "extracted_patterns": patterns,
        }

    async def _classify_with_llm(
        self, diff_text: str
    ) -> tuple[list[dict], list[dict]]:
        """Use LLM with structured output to classify edits and extract patterns."""
        llm = self._get_llm()
        structured_llm = llm.with_structured_output(EditAnalysis)
        

        prompt = EDIT_CLASSIFICATION_PROMPT.format(diff=diff_text[:3000])

        result: EditAnalysis = await structured_llm.ainvoke(
            [
                SystemMessage(content="You are a legal document analysis expert."),
                HumanMessage(content=prompt),
            ]
        )

        categories = [c.model_dump() for c in result.edit_categories]
        patterns = [p.model_dump() for p in result.patterns]
        return categories, patterns

    def _heuristic_classify(self, diff_info: dict) -> tuple[list[dict], list[dict]]:
        """Fallback heuristic classification without LLM."""
        categories = []
        if diff_info["added_lines"] > 0:
            categories.append(
                {
                    "category": "addition",
                    "description": f"{diff_info['added_lines']} lines added",
                    "original_text": "",
                    "edited_text": "",
                }
            )
        if diff_info["deleted_lines"] > 0:
            categories.append(
                {
                    "category": "deletion",
                    "description": f"{diff_info['deleted_lines']} lines removed",
                    "original_text": "",
                    "edited_text": "",
                }
            )
        return categories, []


_analyzer = EditAnalyzer()


async def analyze_edit(original: str, edited: str) -> dict:
    """Analyze an operator edit."""
    return await _analyzer.analyze_edit(original, edited)
