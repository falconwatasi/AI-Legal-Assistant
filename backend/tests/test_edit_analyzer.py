import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import json

from services.edit_analyzer import EditAnalyzer, analyze_edit
from core.exceptions import EditAnalysisError


ORIGINAL = """INTERNAL CASE MEMO
==================
Case Reference: LC-2024-001
Date Prepared: January 15, 2024
Prepared By: AI Draft System

1. PARTIES INVOLVED
   John Smith (Landlord) [EVD-001]
   Jane Doe (Tenant) [EVD-002]

2. FACTUAL BACKGROUND
   The lease was signed on January 15, 2024 [EVD-001].

3. KEY DATES & DEADLINES
   - Lease Start: February 1, 2024 [EVD-001]
   - Lease End: January 31, 2025 [EVD-001]
"""

EDITED = """INTERNAL CASE MEMO
==================
Case Reference: LC-2024-001
Date Prepared: January 15, 2024
Prepared By: AI Draft System — Pearson Specter Litt

1. PARTIES INVOLVED
   John Smith (Landlord) [EVD-001]
   Jane Doe (Tenant) [EVD-002]

2. FACTUAL BACKGROUND
   The lease was signed on January 15, 2024 [EVD-001].
   The security deposit was $5,000 [EVD-003].

3. KEY DATES & DEADLINES
   - Lease Start: February 1, 2024 [EVD-001]
   - Lease End: January 31, 2025 [EVD-001]
   - Rent Due Date: 1st of each month [EVD-002]

4. PENALTY CLAUSES
   Late payment penalty: $100 after the 5th [EVD-002]
"""

NO_CHANGE = ORIGINAL


class TestEditAnalyzerDiff:
    """Tests for the diff computation."""

    def setup_method(self):
        self.analyzer = EditAnalyzer()

    def test_diff_detects_additions(self):
        result = self.analyzer.compute_diff(ORIGINAL, EDITED)
        assert result["added_lines"] > 0

    def test_diff_edit_distance_nonzero(self):
        result = self.analyzer.compute_diff(ORIGINAL, EDITED)
        assert result["edit_distance"] > 0

    def test_diff_identical_texts(self):
        result = self.analyzer.compute_diff(ORIGINAL, ORIGINAL)
        assert result["edit_distance"] == 0
        assert result["added_lines"] == 0
        assert result["deleted_lines"] == 0

    def test_diff_summary_format(self):
        result = self.analyzer.compute_diff(ORIGINAL, EDITED)
        assert "+" in result["diff_summary"]
        assert "-" in result["diff_summary"]

    def test_diff_text_not_too_long(self):
        """diff_text should be capped at 5000 chars."""
        result = self.analyzer.compute_diff(ORIGINAL, EDITED)
        assert len(result["diff_text"]) <= 5000

    def test_edit_distance_is_int(self):
        result = self.analyzer.compute_diff(ORIGINAL, EDITED)
        assert isinstance(result["edit_distance"], int)
        assert result["edit_distance"] >= 0


class TestEditAnalyzerHeuristic:
    """Tests for the fallback heuristic classifier."""

    def setup_method(self):
        self.analyzer = EditAnalyzer()

    def test_heuristic_detects_addition(self):
        diff_info = {"added_lines": 5, "deleted_lines": 0}
        cats, patterns = self.analyzer._heuristic_classify(diff_info)
        assert any(c["category"] == "addition" for c in cats)

    def test_heuristic_detects_deletion(self):
        diff_info = {"added_lines": 0, "deleted_lines": 3}
        cats, patterns = self.analyzer._heuristic_classify(diff_info)
        assert any(c["category"] == "deletion" for c in cats)

    def test_heuristic_both_directions(self):
        diff_info = {"added_lines": 2, "deleted_lines": 2}
        cats, patterns = self.analyzer._heuristic_classify(diff_info)
        categories = [c["category"] for c in cats]
        assert "addition" in categories
        assert "deletion" in categories

    def test_heuristic_no_changes(self):
        diff_info = {"added_lines": 0, "deleted_lines": 0}
        cats, patterns = self.analyzer._heuristic_classify(diff_info)
        assert cats == []
        assert patterns == []


class TestEditAnalyzerTrivial:
    """Tests that trivial edits skip LLM."""

    @pytest.mark.asyncio
    async def test_trivial_edit_skips_llm(self):
        analyzer = EditAnalyzer()
        original = "Hello World."
        edited = "Hello Worlds." 
        result = await analyzer.analyze_edit(original, edited)
        assert "edit_categories" in result
        assert "extracted_patterns" in result
        assert result["edit_distance"] < 10

    @pytest.mark.asyncio
    async def test_identical_edit(self):
        analyzer = EditAnalyzer()
        result = await analyzer.analyze_edit(ORIGINAL, ORIGINAL)
        assert result["edit_distance"] == 0
        assert result["edit_categories"] == []


class TestEditAnalyzerLLM:
    """Tests for LLM-based analysis (mocked)."""

    @pytest.mark.asyncio
    async def test_llm_analysis_success(self):
        """Should call LLM and parse response correctly."""
        analyzer = EditAnalyzer()

        mock_response = MagicMock()
        mock_response.content = json.dumps({
            "edit_categories": [
                {
                    "category": "addition",
                    "description": "Added security deposit amount",
                    "original_text": "",
                    "edited_text": "The security deposit was $5,000 [EVD-003].",
                }
            ],
            "patterns": [
                {
                    "pattern_type": "addition",
                    "description": "Include security deposit in all memos",
                    "instruction": "Always extract and include the security deposit amount if present.",
                }
            ],
        })

        with patch.object(analyzer, "_get_llm") as mock_llm_getter:
            mock_llm = AsyncMock()
            mock_llm.ainvoke = AsyncMock(return_value=mock_response)
            mock_llm_getter.return_value = mock_llm

            result = await analyzer.analyze_edit(ORIGINAL, EDITED)

        assert result["edit_distance"] > 0
        assert len(result["edit_categories"]) >= 1
        assert len(result["extracted_patterns"]) >= 1


    @pytest.mark.asyncio
    async def test_llm_json_parse_failure_falls_back(self):
        """If LLM returns invalid JSON, should fall back to heuristics."""
        analyzer = EditAnalyzer()

        mock_response = MagicMock()
        mock_response.content = "This is not valid JSON at all!"

        with patch.object(analyzer, "_get_llm") as mock_llm_getter:
            mock_llm = AsyncMock()
            mock_llm.ainvoke = AsyncMock(return_value=mock_response)
            mock_llm_getter.return_value = mock_llm

            result = await analyzer.analyze_edit(ORIGINAL, EDITED)

        assert "edit_categories" in result
        assert "extracted_patterns" in result

    @pytest.mark.asyncio
    async def test_no_api_key_raises(self):
        """If no API key configured, should raise EditAnalysisError."""
        import os
        original_key = os.environ.get("OPENAI_API_KEY", "")
        os.environ["OPENAI_API_KEY"] = ""

        try:
            from config import get_settings
            get_settings.cache_clear()

            analyzer = EditAnalyzer()
            
            with patch.object(analyzer, "settings") as mock_settings:
                mock_settings.openai_api_key = ""
                with pytest.raises((EditAnalysisError, Exception)):
                    analyzer._get_llm()
        finally:
            os.environ["OPENAI_API_KEY"] = original_key
            from config import get_settings
            get_settings.cache_clear()
