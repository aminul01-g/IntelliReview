import asyncio
import json
import logging
from typing import Any, Dict, List, TypedDict
from backend.ml_models.generators.suggestion_generator import SuggestionGenerator

logger = logging.getLogger(__name__)


class AgentState(TypedDict):
    code: str
    language: str
    security_findings: List[Dict[str, Any]]
    performance_findings: List[Dict[str, Any]]
    style_findings: List[Dict[str, Any]]


class MultiAgentOrchestrator:
    """Orchestrates multiple LangGraph agents analyzing code for Security, Performance, and Style in parallel."""

    def __init__(self):
        self.generator = SuggestionGenerator()

    async def security_agent_node(self, state: AgentState) -> Dict[str, Any]:
        """Node for reviewing security flaws."""
        prompt = f"""
Analyze the {state['language']} code below specifically for security vulnerabilities (CWE, secrets leakage, OWASP, SQL injections).
Code:
```
{state['code']}
```

Return findings as a JSON array where each object has:
"line": (line number),
"message": (vulnerability warning),
"severity": (critical, high, medium, low),
"type": (CWE identifier)
"""
        resp = await self.generator._call_gemini(prompt, "You are a senior security engineer. Return JSON only.")
        return {"security_findings": self._parse_findings(resp, "security")}

    async def performance_agent_node(self, state: AgentState) -> Dict[str, Any]:
        """Node for reviewing performance hotpaths, memory, and database optimization."""
        prompt = f"""
Analyze the {state['language']} code below specifically for performance problems (inefficient loops, memory leaks, slow DB queries).
Code:
```
{state['code']}
```

Return findings as a JSON array where each object has:
"line": (line number),
"message": (performance warning),
"severity": (high, medium, low),
"type": (performance_smell)
"""
        resp = await self.generator._call_gemini(prompt, "You are a senior database and performance engineer. Return JSON only.")
        return {"performance_findings": self._parse_findings(resp, "performance")}

    async def style_agent_node(self, state: AgentState) -> Dict[str, Any]:
        """Node for style, format, and naming conventions."""
        prompt = f"""
Analyze the {state['language']} code below specifically for code styling, naming formatting, lint violations, and documentation.
Code:
```
{state['code']}
```

Return findings as a JSON array where each object has:
"line": (line number),
"message": (styling warning),
"severity": (low, info),
"type": (style_issue)
"""
        resp = await self.generator._call_gemini(prompt, "You are a senior linter architect. Return JSON only.")
        return {"style_findings": self._parse_findings(resp, "style")}

    def _parse_findings(self, text: str, category: str) -> List[Dict[str, Any]]:
        try:
            clean = text.strip()
            if clean.startswith("```json"):
                clean = clean[7:]
            if clean.endswith("```"):
                clean = clean[:-3]
            parsed = json.loads(clean.strip())
            if isinstance(parsed, list):
                # Ensure each issue has standard keys
                for issue in parsed:
                    issue["category"] = category
                    if not issue.get("suggestion"):
                        issue["suggestion"] = f"Refactor to optimize {category}"
                return parsed
        except Exception:
            pass
        return []

    async def run_parallel_analysis(self, code: str, language: str) -> List[Dict[str, Any]]:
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
