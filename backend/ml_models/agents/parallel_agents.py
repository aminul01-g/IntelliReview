import asyncio
import json
import logging
from typing import Any, TypedDict

from backend.ml_models.generators.suggestion_generator import (
    SuggestionGenerator,
    delimit_untrusted_code,
)
from backend.ml_models.llm_client import LlmConfig

logger = logging.getLogger(__name__)


class AgentState(TypedDict):
    code: str
    language: str
    security_findings: list[dict[str, Any]]
    performance_findings: list[dict[str, Any]]
    style_findings: list[dict[str, Any]]


class MultiAgentOrchestrator:
    """Runs three specialist prompts (Security, Performance, Style) in parallel.

    Despite the historical name there is no LangGraph involved: three
    prompted LLM calls via asyncio.gather, findings merged by the caller.
    """

    def __init__(self, llm_config: LlmConfig | None = None):
        self.generator = SuggestionGenerator(llm_config)

    async def security_agent_node(self, state: AgentState) -> dict[str, Any]:
        """Node for reviewing security flaws."""
        prompt = f"""
Analyze the {state['language']} code below specifically for security vulnerabilities (CWE, secrets leakage, OWASP, SQL injections).
Code:
{delimit_untrusted_code(state['code'])}

Return findings as a JSON array where each object has:
"line": (line number),
"message": (vulnerability warning),
"severity": (critical, high, medium, low),
"type": (CWE identifier)
"""
        resp = await self.generator._call_gemini(prompt, "You are a senior security engineer. Return JSON only.")
        return {"security_findings": self._parse_findings(resp, "security", max_line=len(state["code"].splitlines()))}

    async def performance_agent_node(self, state: AgentState) -> dict[str, Any]:
        """Node for reviewing performance hotpaths, memory, and database optimization."""
        prompt = f"""
Analyze the {state['language']} code below specifically for performance problems (inefficient loops, memory leaks, slow DB queries).
Code:
{delimit_untrusted_code(state['code'])}

Return findings as a JSON array where each object has:
"line": (line number),
"message": (performance warning),
"severity": (high, medium, low),
"type": (performance_smell)
"""
        resp = await self.generator._call_gemini(prompt, "You are a senior database and performance engineer. Return JSON only.")
        return {"performance_findings": self._parse_findings(resp, "performance", max_line=len(state["code"].splitlines()))}

    async def style_agent_node(self, state: AgentState) -> dict[str, Any]:
        """Node for style, format, and naming conventions."""
        prompt = f"""
Analyze the {state['language']} code below specifically for code styling, naming formatting, lint violations, and documentation.
Code:
{delimit_untrusted_code(state['code'])}

Return findings as a JSON array where each object has:
"line": (line number),
"message": (styling warning),
"severity": (low, info),
"type": (style_issue)
"""
        resp = await self.generator._call_gemini(prompt, "You are a senior linter architect. Return JSON only.")
        return {"style_findings": self._parse_findings(resp, "style", max_line=len(state["code"].splitlines()))}

    def _parse_findings(self, text: str, category: str, max_line: int | None = None) -> list[dict[str, Any]]:
        try:
            clean = text.strip()
            clean = clean.removeprefix("```json")
            clean = clean.removesuffix("```")
            parsed = json.loads(clean.strip())
        except (ValueError, TypeError, AttributeError):
            # LLM output is untrusted text; unparseable JSON just means no
            # findings from this agent.
            logger.debug("Could not parse agent findings as JSON", exc_info=True)
            return []
        if not isinstance(parsed, list):
            return []
        findings: list[dict[str, Any]] = []
        for issue in parsed:
            # One malformed item must not discard the agent's other findings.
            if not isinstance(issue, dict) or not str(issue.get("message") or "").strip():
                continue
            try:
                line = int(issue.get("line", 0))
            except (TypeError, ValueError):
                continue
            # Line references are validated against the submitted code:
            # hallucinated lines are dropped, not displayed.
            if line < 1 or (max_line is not None and line > max_line):
                logger.debug("Dropping AI finding with out-of-range line %s", line)
                continue
            issue = dict(issue)
            issue["line"] = line
            issue["category"] = category
            issue["source"] = "ai"
            if not issue.get("suggestion"):
                issue["suggestion"] = f"Refactor to optimize {category}"
            findings.append(issue)
        return findings

    async def run_parallel_analysis(self, code: str, language: str) -> list[dict[str, Any]]:
        """Invokes agents in parallel and merges findings."""
        state: AgentState = {
            "code": code,
            "language": language,
            "security_findings": [],
            "performance_findings": [],
            "style_findings": []
        }

        # Run tasks in parallel via asyncio
        tasks = [
            self.security_agent_node(state),
            self.performance_agent_node(state),
            self.style_agent_node(state)
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        all_findings = []
        for res in results:
            if isinstance(res, Exception):
                logger.error(f"Agent failed with exception: {res}")
                continue
                
            if "security_findings" in res:
                all_findings.extend(res["security_findings"])
            if "performance_findings" in res:
                all_findings.extend(res["performance_findings"])
            if "style_findings" in res:
                all_findings.extend(res["style_findings"])

        return all_findings
