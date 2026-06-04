import json
import re
from datetime import datetime
from typing import Optional

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage

from services.retriever import retrieve_evidence, format_evidence_context
from core.logging import get_logger
from core.exceptions import DraftGenerationError
from config import get_settings

logger = get_logger(__name__)

SYSTEM_PROMPT_BASE = """You are an expert legal analyst at a top law firm.
Your task is to generate an Internal Case Memo from the provided evidence.

STRICT RULES:
1. Only state facts that are explicitly supported by the provided evidence.
2. Every factual claim MUST include a citation like [EVD-001].
3. Do NOT speculate, infer, or add information not in the evidence.
4. If a section has no supporting evidence, write "Insufficient evidence available."
5. Use formal, precise legal language.
6. Keep the memo structured exactly as shown in the template.
7. Be concise and short — include key relevant facts from the evidence, avoid repetition.
8. You MUST complete ALL 7 sections. Never stop mid-memo.
9. In Section 6, always begin with the most critical finding first (e.g. RISK LEVEL).

{patterns_section}
"""

MEMO_TEMPLATE = """Generate an Internal Case Memo using the following structure.
Use ONLY information from the provided evidence. Cite evidence as [EVD-001], [EVD-002], etc.

INTERNAL CASE MEMO
==================
Case Reference: [extract from evidence or "To Be Determined"]
Date Prepared: {date}
Prepared By: AI Legal Intelligence — Pearson Specter Litt

1. PARTIES INVOLVED
   [List all parties identified in evidence, with citations]

2. FACTUAL BACKGROUND
   [Chronological facts with citations for each claim]

3. KEY DATES & DEADLINES
   [All dates and deadlines found in evidence, with citations]

4. DOCUMENT INVENTORY
   [List of source documents used]

5. KEY LEGAL ISSUES
   [Legal issues identified from evidence, with citations]

6. PRELIMINARY OBSERVATIONS
   [Analysis grounded strictly in evidence — no speculation]

7. RECOMMENDED NEXT STEPS
   [Actionable items based on the evidence]

EVIDENCE APPENDIX
   [List all evidence items used, with EVD-IDs]

---
Evidence provided:
{evidence_context}

{query_section}
"""


class DraftGenerator:
    """Generates grounded Internal Case Memos."""

    def __init__(self):
        self.settings = get_settings()
        self._llm: Optional[ChatGoogleGenerativeAI] = None

    def _get_llm(self) -> ChatGoogleGenerativeAI:
        if self._llm is None:
            if not self.settings.google_api_key:
                raise DraftGenerationError(
                    "Google API key not configured",
                    detail="Set GOOGLE_API_KEY in .env file",
                )
            self._llm = ChatGoogleGenerativeAI(
                model=self.settings.llm_model,
                temperature=self.settings.llm_temperature,
                max_output_tokens=self.settings.llm_max_tokens,
                google_api_key=self.settings.google_api_key,
            )
        return self._llm

    async def generate(
        self,
        document_ids: list[str],
        query: Optional[str] = None,
        learned_patterns: Optional[list[dict]] = None,
    ) -> dict:
        """Generate an Internal Case Memo.

        Args:
            document_ids: IDs of documents to base the memo on.
            query: Optional specific query to focus the memo.
            learned_patterns: Patterns from improvement engine to apply.

        Returns:
            dict with content, evidence, citations, patterns_applied
        """
        import time
        start_time = time.perf_counter()

        search_query = query or "legal parties dates facts issues obligations"
        evidence = await retrieve_evidence(
            query=search_query,
            document_ids=document_ids,
            top_k=self.settings.retrieval_top_k,
        )

        if not evidence:
            logger.warning("no_evidence_found", document_ids=document_ids)
            evidence = []

        evidence_context = format_evidence_context(evidence)

        patterns_applied = []
        patterns_section = ""
        if learned_patterns:
            active = [p for p in learned_patterns if p.get("status") == "active"][:10]
            if active:
                pattern_lines = [
                    f"- {p['instruction']}" for p in active
                ]
                patterns_section = (
                    "ADDITIONAL INSTRUCTIONS FROM OPERATOR FEEDBACK:\n"
                    + "\n".join(pattern_lines)
                )
                patterns_applied = [p["id"] for p in active]

        query_section = (
            f"Specific focus: {query}" if query else ""
        )

        system_prompt = SYSTEM_PROMPT_BASE.format(
            patterns_section=patterns_section
        )
        user_prompt = MEMO_TEMPLATE.format(
            date=datetime.now().strftime("%B %d, %Y"),
            evidence_context=evidence_context,
            query_section=query_section,
        )

        try:
            llm = self._get_llm()
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
            response = await llm.ainvoke(messages)
            draft_content = response.content
        except DraftGenerationError:
            raise
        except Exception as e:
            logger.error("llm_generation_failed", error=str(e))
            raise DraftGenerationError(f"LLM generation failed: {e}")

        draft_content, valid_citations = self._validate_citations(
            draft_content, evidence
        )

        generation_time_ms = (time.perf_counter() - start_time) * 1000

        logger.info(
            "draft_generated",
            document_ids=document_ids,
            evidence_count=len(evidence),
            citations_count=len(valid_citations),
            duration_ms=round(generation_time_ms, 1),
        )

        return {
            "content": draft_content,
            "evidence": evidence,
            "citations": valid_citations,
            "patterns_applied": patterns_applied,
            "generation_time_ms": round(generation_time_ms, 1),
        }

    def _validate_citations(
        self, content: str, evidence: list[dict]
    ) -> tuple[str, list[dict]]:
        """Validate that all EVD-XXX citations in the draft exist in evidence.

        Returns cleaned content and list of used citations.
        """
        evidence_ids = {ev["evidence_id"] for ev in evidence}
        cited_ids = set(re.findall(r"\[EVD-\d{3}\]", content))

        valid_citations = []
        invalid_citations = []

        for cited in cited_ids:
            ev_id = cited.strip("[]")
            if ev_id in evidence_ids:
                ev = next(e for e in evidence if e["evidence_id"] == ev_id)
                valid_citations.append(
                    {
                        "citation_id": ev_id,
                        "document_name": ev["document_name"],
                        "page_number": ev.get("page_number"),
                        "relevance_score": ev["relevance_score"],
                    }
                )
            else:
                invalid_citations.append(cited)

        for invalid in invalid_citations:
            content = content.replace(invalid, f"{invalid}[INVALID]")

        if invalid_citations:
            logger.warning(
                "invalid_citations_found",
                invalid=invalid_citations,
            )

        return content, valid_citations


_generator = DraftGenerator()


async def generate_draft(
    document_ids: list[str],
    query: Optional[str] = None,
    learned_patterns: Optional[list[dict]] = None,
) -> dict:
    """Generate a draft memo."""
    return await _generator.generate(document_ids, query, learned_patterns)
