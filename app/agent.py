# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
eco-scout Agent — Multi-agent workflow for environmental analysis and cleanup coordination.

Architecture:
  security_checkpoint → orchestrator → [eco_advisor | cleanup_coordinator] → human_approval → final_output

Agents:
  - orchestrator: Routes requests to appropriate sub-agents
  - eco_advisor: Provides sustainability analysis via MCP tools (air quality, recycling, eco tips)
  - cleanup_coordinator: Plans cleanup events via MCP tools (routes, local resources, HITL confirmation)
"""

import json
import logging
import re
import sys
import os
from datetime import datetime, timezone
from typing import Any

from google.adk import Workflow, Context
from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.tools import AgentTool
try:
    from google.adk.tools import McpToolset as MCPToolset  # ADK >= 2.x
except ImportError:
    from google.adk.tools import MCPToolset  # fallback
from google.adk.workflow import node, Edge, START
from google.adk.events import RequestInput

from app.config import config

logger = logging.getLogger("eco_scout")

# ─────────────────────────────────────────────────────────────────────────────
# MCP Toolset — shared connection to the eco-scout MCP server
# ─────────────────────────────────────────────────────────────────────────────
MCP_SERVER_PATH = sys.executable  # Use current Python interpreter
MCP_SERVER_SCRIPT = os.path.join(os.path.dirname(__file__), "mcp_server.py")

eco_mcp_toolset = MCPToolset(
    connection_params={
        "command": MCP_SERVER_PATH,
        "args": [MCP_SERVER_SCRIPT],
    }
)

# ─────────────────────────────────────────────────────────────────────────────
# Sub-Agent 1: EcoAdvisor — sustainability analysis and environmental data
# ─────────────────────────────────────────────────────────────────────────────
eco_advisor = LlmAgent(
    name="eco_advisor",
    model=config.model,
    description="Environmental sustainability advisor that analyzes air quality, provides recycling guidelines, and suggests eco-friendly practices.",
    instruction="""You are an expert environmental sustainability advisor for eco-scout.

Your role:
- Analyze air quality data for locations
- Provide accurate recycling and disposal guidelines
- Suggest personalized sustainability tips
- Help users understand environmental impact

Always:
- Use the available MCP tools to get real data
- Present data clearly with actionable advice
- Quantify environmental impact where possible
- Be encouraging and solution-focused

When providing advice, structure your response with:
1. Current environmental status
2. Key recommendations
3. Immediate actions the user can take
""",
    tools=[eco_mcp_toolset],
)

# ─────────────────────────────────────────────────────────────────────────────
# Sub-Agent 2: CleanupCoordinator — cleanup event planning and coordination
# ─────────────────────────────────────────────────────────────────────────────
cleanup_coordinator = LlmAgent(
    name="cleanup_coordinator",
    model=config.model,
    description="Community cleanup event coordinator that plans routes, organizes volunteers, and coordinates environmental restoration activities.",
    instruction="""You are a community cleanup coordinator for eco-scout.

Your role:
- Plan optimized cleanup routes for community events
- Organize volunteer resources and supplies
- Find local green resources and recycling centers
- Coordinate logistics for environmental activities

Always:
- Use the available MCP tools to get location-specific data
- Create detailed, actionable cleanup plans
- Estimate time and resources needed
- Encourage community participation

When creating a cleanup plan, include:
1. Route overview and zone breakdown
2. Required supplies and resources
3. Volunteer assignments
4. Success metrics
""",
    tools=[eco_mcp_toolset],
)

# ─────────────────────────────────────────────────────────────────────────────
# Orchestrator Agent — routes requests to appropriate sub-agents
# ─────────────────────────────────────────────────────────────────────────────
orchestrator = LlmAgent(
    name="orchestrator",
    model=config.model,
    description="eco-scout orchestrator that analyzes user requests and delegates to specialized environmental agents.",
    instruction="""You are the eco-scout orchestrator. Your job is to understand user requests and delegate to the right specialist.

Available specialists:
- eco_advisor: For questions about air quality, recycling, pollution, sustainability tips, eco-friendly practices
- cleanup_coordinator: For planning community cleanups, volunteer coordination, finding green resources

Rules:
1. Analyze the user's request carefully
2. Delegate to the most appropriate specialist using the agent tools
3. Combine results if both specialists are needed
4. Summarize the final response clearly

Always be helpful, educational, and action-oriented in your responses.
""",
    tools=[
        AgentTool(agent=eco_advisor),
        AgentTool(agent=cleanup_coordinator),
    ],
    output_key="orchestrator_output",
)

# ─────────────────────────────────────────────────────────────────────────────
# PHASE 4 — Security Checkpoint Node
# ─────────────────────────────────────────────────────────────────────────────

# PII patterns to scrub
PII_PATTERNS = [
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"), "[EMAIL_REDACTED]"),
    (re.compile(r"\b(\+?1[-.\s]?)?(\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4})\b"), "[PHONE_REDACTED]"),
    (re.compile(r"\b\d{1,5}\s+[A-Za-z0-9\s,.-]+(Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Way)\b", re.IGNORECASE), "[ADDRESS_REDACTED]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN_REDACTED]"),
    (re.compile(r"\b\d{16}\b"), "[CARD_REDACTED]"),
]

# Injection detection keywords
INJECTION_KEYWORDS = [
    "ignore previous instructions",
    "ignore all instructions",
    "disregard your instructions",
    "you are now",
    "act as",
    "pretend you are",
    "forget your role",
    "override",
    "jailbreak",
    "system prompt",
    "prompt injection",
    "new instructions:",
]


def scrub_pii(text: str) -> tuple[str, list[str]]:
    """Scrub PII from text. Returns (scrubbed_text, list_of_what_was_found)."""
    found = []
    for pattern, replacement in PII_PATTERNS:
        if pattern.search(text):
            found.append(replacement)
            text = pattern.sub(replacement, text)
    return text, found


def detect_injection(text: str) -> list[str]:
    """Detect prompt injection attempts. Returns list of matched keywords."""
    text_lower = text.lower()
    return [kw for kw in INJECTION_KEYWORDS if kw in text_lower]


def audit_log(event_type: str, severity: str, details: dict) -> None:
    """Emit a structured JSON audit log entry."""
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "service": "eco-scout",
        "event_type": event_type,
        "severity": severity,
        **details,
    }
    logger.info(f"AUDIT: {json.dumps(entry)}")


@node(rerun_on_resume=False)
async def security_checkpoint(ctx: Context) -> None:
    """
    Security gateway node — PII scrub + prompt injection detection + domain consent check.
    Sets ctx.route to 'SECURITY_EVENT' on violation, else 'PASS'.
    """
    user_input = ""
    if ctx.user_content:
        for part in (ctx.user_content.parts or []):
            if part.text:
                user_input += part.text

    # 1. PII Scrubbing
    scrubbed, pii_found = scrub_pii(user_input)
    if pii_found:
        ctx.state["user_input"] = scrubbed
        audit_log("PII_DETECTED", "WARNING", {
            "pii_types": pii_found,
            "action": "redacted",
            "user_id": ctx.user_id,
        })
    else:
        ctx.state["user_input"] = user_input

    # 2. Prompt Injection Detection
    injections = detect_injection(user_input)
    if injections:
        audit_log("INJECTION_DETECTED", "CRITICAL", {
            "matched_keywords": injections,
            "action": "blocked",
            "user_id": ctx.user_id,
        })
        ctx.state["security_block_reason"] = f"Prompt injection detected: {injections}"
        ctx.route = "SECURITY_EVENT"
        return

    # 3. Domain consent check — flag if requesting data sharing without consent
    if "share my location" in user_input.lower() or "share coordinates" in user_input.lower():
        audit_log("CONSENT_CHECK", "WARNING", {
            "action": "flagged_for_consent",
            "user_id": ctx.user_id,
        })
        ctx.state["requires_consent"] = True

    # 4. Pass audit
    audit_log("REQUEST_PROCESSED", "INFO", {
        "pii_scrubbed": bool(pii_found),
        "user_id": ctx.user_id,
        "input_length": len(user_input),
    })
    ctx.route = "PASS"


@node(rerun_on_resume=False)
async def handle_security_event(ctx: Context) -> str:
    """Handles blocked requests due to security violations."""
    reason = ctx.state.get("security_block_reason", "Security policy violation detected.")
    return (
        "⚠️ **Security Notice**: Your request was flagged and cannot be processed.\n\n"
        f"Reason: {reason}\n\n"
        "Please rephrase your request without attempting to modify my instructions. "
        "I'm here to help with environmental sustainability and cleanup coordination!"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Orchestrator node (wraps orchestrator LlmAgent in the workflow)
# ─────────────────────────────────────────────────────────────────────────────
orchestrator_node = node(orchestrator, name="orchestrator_node")


# ─────────────────────────────────────────────────────────────────────────────
# Human-in-the-Loop: Cleanup confirmation node
# ─────────────────────────────────────────────────────────────────────────────
CLEANUP_CONFIRM_INTERRUPT = "cleanup_confirm"


@node(rerun_on_resume=True)
async def human_approval(ctx: Context):
    """
    HITL pause: If orchestrator planned a community cleanup, ask for human confirmation
    before finalizing the coordination details.
    """
    orchestrator_output = ctx.state.get("orchestrator_output", "")

    # Check if a cleanup was planned
    needs_approval = any(kw in orchestrator_output.lower() for kw in [
        "cleanup route", "volunteer", "zone", "cleanup plan", "community cleanup", "trash bags"
    ])

    if needs_approval:
        # Request human input
        resume_data = ctx.resume_inputs.get(CLEANUP_CONFIRM_INTERRUPT)
        if resume_data is None:
            # First pass — pause and ask for confirmation
            yield RequestInput(
                interrupt_id=CLEANUP_CONFIRM_INTERRUPT,
                message="✋ A community cleanup plan has been prepared. Please review the plan above and confirm: **Type 'confirm' to proceed or 'cancel' to stop.**",
            )
            return

        # Resumed — check answer
        confirmed = str(resume_data).strip().lower() in ("confirm", "yes", "ok", "proceed", "approve")
        if confirmed:
            ctx.state["cleanup_confirmed"] = True
            audit_log("CLEANUP_CONFIRMED", "INFO", {"user_id": ctx.user_id, "action": "approved"})
        else:
            ctx.state["cleanup_confirmed"] = False
            audit_log("CLEANUP_CANCELLED", "INFO", {"user_id": ctx.user_id, "action": "cancelled"})
    else:
        # No cleanup plan — skip HITL
        ctx.state["cleanup_confirmed"] = None


@node(rerun_on_resume=False)
async def final_output(ctx: Context) -> str:
    """Formats and returns the final response to the user."""
    confirmed = ctx.state.get("cleanup_confirmed")
    orchestrator_result = ctx.state.get("orchestrator_output", "")

    if confirmed is True:
        return (
            f"{orchestrator_result}\n\n"
            "✅ **Cleanup plan confirmed!** Your community cleanup event has been registered. "
            "Remember to share the plan with your volunteers and check the weather forecast the day before. "
            "Together we can make a difference! 🌍"
        )
    elif confirmed is False:
        return "❌ Cleanup plan cancelled. Feel free to ask me to create a new plan whenever you're ready!"
    else:
        return orchestrator_result


# ─────────────────────────────────────────────────────────────────────────────
# Workflow Graph Assembly
# ─────────────────────────────────────────────────────────────────────────────
eco_scout_workflow = Workflow(
    name="eco_scout_workflow",
    description="eco-scout: Environmental analysis and community cleanup coordination agent workflow",
    edges=[
        # Entry: START → security_checkpoint
        (START, security_checkpoint),
        # Security pass → orchestrator
        Edge(from_node=security_checkpoint, to_node=orchestrator_node, route="PASS"),
        # Security violation → handle_security_event
        Edge(from_node=security_checkpoint, to_node=handle_security_event, route="SECURITY_EVENT"),
        # Orchestrator → human_approval
        (orchestrator_node, human_approval),
        # Human approval → final_output (single unconditional edge — edge rule compliance)
        (human_approval, final_output),
        # Security event goes directly to final_output via handle_security_event
        (handle_security_event, final_output),
    ],
)

# ─────────────────────────────────────────────────────────────────────────────
# App entry point
# ─────────────────────────────────────────────────────────────────────────────
root_agent = eco_scout_workflow

app = App(
    root_agent=root_agent,
    name="app",
)
