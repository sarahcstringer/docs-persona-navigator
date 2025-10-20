"""
Documentation Navigation Testing Module

Tests documentation usability by simulating real users (personas) navigating your docs
site to find answers. Uses Claude Agent SDK + Playwright MCP for browser automation.

This module is used by docs_persona.py to run navigation tests that reveal:
- Whether information is findable (FOUND or GIVEUP outcomes)
- Specific documentation gaps with context
- What questions users can vs. cannot answer

Usage: python docs_persona.py test <docs_url> <personas_file> [OPTIONS]
"""

import asyncio
import json
import os
import random
import re
import sys
from typing import Dict, List

from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions,
                              ClaudeSDKClient, HookMatcher, TextBlock,
                              ToolUseBlock)

from .navigation_logger import NavigationTestLogger


def load_sample_personas():
    """Load sample personas from sample_personas.json file"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    sample_path = os.path.join(script_dir, "sample_personas.json")

    try:
        with open(sample_path, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"⚠️  Warning: sample_personas.json not found at {sample_path}")
        # Fallback to minimal inline personas
        return [
            {
                "name": "API Developer",
                "context": "Building an application with the API",
                "questions": ["How do I authenticate with the API?"],
            }
        ]


async def only_allow_playwright_mcp(input_data, tool_use_id, context):
    """
    Security hook to restrict tool usage to ONLY Playwright MCP tools.

    This ensures the agent can only simulate browser navigation and cannot:
    - Access local files (Read, Write, Glob, etc.)
    - Execute code (Bash, Python, etc.)
    - Make direct web requests (WebFetch, WebSearch, etc.)

    The agent must navigate like a real user with a browser.
    """
    tool_name = input_data.get("tool_name", "")

    # List of allowed Playwright MCP tools (Microsoft's @playwright/mcp)
    # See: https://github.com/microsoft/playwright-mcp
    # Note: browser_take_screenshot excluded - screenshots are too large and
    # exceed JSON buffer limits. Use browser_snapshot for page content instead.
    allowed_playwright_tools = [
        "mcp__playwright__browser_navigate",
        "mcp__playwright__browser_snapshot",
        "mcp__playwright__browser_click",
        "mcp__playwright__browser_type",
        "mcp__playwright__browser_press_key",  # Press keys (Escape, Enter, etc.)
        "mcp__playwright__browser_tabs",  # Switch between tabs when links open new tabs
        "mcp__playwright__browser_go_back",  # Navigate back in browser history
        "mcp__playwright__browser_go_forward",  # Navigate forward in browser history
    ]

    # Check if the tool is in the allowed list
    if tool_name not in allowed_playwright_tools:
        print(f"🚫 BLOCKED: {tool_name} (not in allowed tools list)")
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": (
                f"Only Playwright MCP tools are allowed for navigation testing. "
                f"Tool '{tool_name}' is not permitted. "
                f"You must simulate a real user navigating with a browser - use only: "
                f"browser_navigate, browser_snapshot, browser_click, browser_type, "
                f"browser_tabs, browser_go_back, or browser_go_forward."
                ),
            }
        }

    # If it's a Playwright tool, allow it
    return {}


async def test_persona_navigation(
    persona: Dict,
    question: str,
    docs_url: str,
    timeout_seconds: int = 180,
) -> Dict:
    """
    Test if a persona can find an answer to their question by navigating the docs site

    Args:
        persona: Persona dict with name, context, questions
        question: Specific question to answer
        docs_url: Base URL of documentation site to test
        timeout_seconds: Timeout for the test

    Returns dict with test results including whether answer was found
    """
    print(f"\n{'='*80}")
    print(f"🧪 Testing: {persona['name']}")
    print(f"❓ Question: {question}")
    print(f"🌐 Docs URL: {docs_url}")
    print(f"{'='*80}\n")

    start_url = docs_url

    # Configure Playwright MCP
    # Microsoft's Playwright MCP Server: https://github.com/microsoft/playwright-mcp
    # Install with: npm install -g @playwright/mcp
    # Or: npx @playwright/mcp (will auto-install)
    playwright_config = {
        "type": "stdio",
        "command": "npx",
        "args": ["-y", "@playwright/mcp"],
    }

    print("🔧 Setting up Playwright MCP server...")
    print("   Using: @playwright/mcp (Microsoft)")
    print("   Command: npx -y @playwright/mcp")
    print("   Note: First run may take a moment to install...\n")

    # Load system prompt from file
    script_dir = os.path.dirname(os.path.abspath(__file__))
    prompt_path = os.path.join(script_dir, "system_prompt.txt")

    try:
        with open(prompt_path, "r") as f:
            prompt_template = f.read()
    except FileNotFoundError:
        print(f"⚠️  Warning: system_prompt.txt not found at {prompt_path}")
        print("   Using fallback inline prompt...")
        prompt_template = (
            "You are a real user navigating {start_url} to answer: {question}"
        )

    # Fill in the template variables
    system_prompt = prompt_template.format(
        persona_name=persona["name"],
        persona_context=persona["context"],
        question=question,
        start_url=start_url,
    )

    options = ClaudeAgentOptions(
        system_prompt=system_prompt,
        mcp_servers={"playwright": playwright_config},
        allowed_tools=[
            "mcp__playwright__browser_navigate",
            "mcp__playwright__browser_snapshot",
            "mcp__playwright__browser_click",
            "mcp__playwright__browser_type",
            "mcp__playwright__browser_press_key",
            "mcp__playwright__browser_tabs",
            "mcp__playwright__browser_go_back",
            "mcp__playwright__browser_go_forward",
            # Note: browser_take_screenshot excluded - screenshots are too large
            # and exceed JSON buffer limits. The agent can read page content
            # directly via browser_snapshot instead.
        ],
        permission_mode="bypassPermissions",  # Auto-approve tool uses
        hooks={
            "PreToolUse": [
                # Security hook: only allow Playwright MCP tools, deny everything else
                HookMatcher(matcher="*", hooks=[only_allow_playwright_mcp]),
            ],
        },
    )

    found_answer = False
    final_assessment = ""

    try:
        async with ClaudeSDKClient(options=options) as client:
            # Let the agent navigate freely until done
            print(f"\n{'='*80}")
            print("🔍 Agent Navigation")
            print(f"{'='*80}\n")
            
            await client.query(
                f"You need to find the answer to your question: '{question}'. "
                f"Start by using browser_navigate to go to {start_url}, "
                f"then use browser_snapshot to see the homepage. "
                f"Navigate the site naturally - search, click links, explore - until you either "
                f"find what you need or get frustrated and give up. "
                f"Think out loud as you go."
            )

            # Let agent navigate freely
            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            print(f"🤖 {block.text}")

                        elif isinstance(block, ToolUseBlock):
                            tool_name = block.name
                            print(f"🔧 Using: {tool_name}")

                            # Show details for all actions
                            if "navigate" in tool_name.lower():
                                if hasattr(block, "input") and isinstance(
                                    block.input, dict
                                ):
                                    url = block.input.get("url", "")
                                    print(f"   → Navigated to: {url}")

                            elif "click" in tool_name.lower():
                                if hasattr(block, "input") and isinstance(
                                    block.input, dict
                                ):
                                    # Try different ways to identify what was clicked
                                    target = (
                                        block.input.get("selector") or
                                        block.input.get("text") or
                                        block.input.get("role") or
                                        block.input.get("name") or
                                        "element"  # fallback
                                    )
                                    print(f"   → Clicked: {target}")

                            elif "type" in tool_name.lower():
                                if hasattr(block, "input") and isinstance(
                                    block.input, dict
                                ):
                                    text = block.input.get("text", "")
                                    print(f"   → Typed: {text}")

                            elif "press_key" in tool_name.lower():
                                if hasattr(block, "input") and isinstance(
                                    block.input, dict
                                ):
                                    key = block.input.get("key", "")
                                    print(f"   → Pressed: {key}")

                            elif "snapshot" in tool_name.lower():
                                print(f"   → Captured page content")

                            elif "tabs" in tool_name.lower():
                                print(f"   → Switched browser tab")

                            elif "go_back" in tool_name.lower():
                                print(f"   → Went back")

                            elif "go_forward" in tool_name.lower():
                                print(f"   → Went forward")
            
            # Final assessment - get explanation first, then structured response
            print("\n" + "="*80)
            print("📋 FINAL ASSESSMENT")
            print("="*80 + "\n")
            
            # First, get the agent's explanation
            await client.query(
                "Summarize your search: Did you find what you were looking for? "
                "If yes, explain what you found and where. "
                "If no, explain what you tried and why you couldn't find it. "
                "Write in plain text - don't use markdown headers (##) or formatting."
            )
            
            # Capture the explanation
            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            print(f"🤖 {block.text}\n")
                            # Clean up any markdown headers that might conflict with report structure
                            assessment_text = block.text
                            # Replace ## headers with bold text instead
                            assessment_text = re.sub(r'^##\s+(.+)$', r'**\1**', assessment_text, flags=re.MULTILINE)
                            final_assessment = assessment_text
            
            # Then get the structured YES/NO for reliable parsing
            await client.query(
                "Now respond with ONLY this JSON (no other text):\n\n"
                '{"status": "FOUND"} if you found a satisfactory answer\n'
                '{"status": "GIVEUP"} if you couldn\'t find the answer\n\n'
                "Your response (JSON only):"
            )
            
            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            print(f"🤖 {block.text}\n")
                            try:
                                # Try to parse as JSON
                                response_json = json.loads(block.text.strip())
                                status = response_json.get("status", "").upper()
                                
                                if status == "FOUND":
                                    found_answer = True
                                    print("✅ Result: FOUND")
                                elif status == "GIVEUP":
                                    found_answer = False
                                    print("❌ Result: GAVE UP")
                            except json.JSONDecodeError:
                                # Fallback to keyword search
                                response = block.text.strip().upper()
                                if "FOUND" in response:
                                    found_answer = True
                                    print("✅ Result: FOUND")
                                elif "GIVEUP" in response or "GIVE UP" in response:
                                    found_answer = False
                                    print("❌ Result: GAVE UP")

        return {
            "persona": persona["name"],
            "question": question,
            "found_answer": found_answer,
            "final_assessment": final_assessment
            or "Test completed without clear conclusion",
        }

    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrupted by user")
        return {
            "persona": persona["name"],
            "question": question,
            "found_answer": False,
            "final_assessment": "Test interrupted by user",
        }

    except Exception as e:
        print(f"\n\n❌ Error: {e}")
        import traceback

        traceback.print_exc()
        return {
            "persona": persona["name"],
            "question": question,
            "found_answer": False,
            "final_assessment": f"Test failed with error: {str(e)}",
        }


def load_personas_from_file(filepath: str) -> List[Dict]:
    """Load personas from JSON file generated by persona_extraction.py"""
    try:
        with open(filepath, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"⚠️  Personas file not found: {filepath}")
        print(
            "   Run 'python docs_persona.py extract <csv>' to generate personas, or use sample_personas.json."
        )
        return None
    except json.JSONDecodeError as e:
        print(f"⚠️  Error parsing personas file: {e}")
        return None


async def run_navigation_tests(
    docs_url: str,
    personas: List[Dict] = None,
    questions_per_persona: int = 1,
):
    """
    Run navigation tests for multiple personas/questions

    Args:
        docs_url: Base URL of documentation site to test
        personas: List of persona dicts with name, context, questions
        questions_per_persona: Number of questions to test per persona
    """
    if personas is None:
        personas = load_sample_personas()

    print("\n" + "=" * 80)
    print("🧭 DOCUMENTATION NAVIGATION TESTING")
    print("=" * 80)
    print(f"\n🌐 Docs URL: {docs_url}")
    print(f"👥 Testing {len(personas)} personas")
    print(f"❓ Max {questions_per_persona} question(s) per persona\n")

    logger = NavigationTestLogger()

    total_tests = 0
    for persona in personas:
        questions = persona["questions"][:questions_per_persona]

        for question in questions:
            total_tests += 1
            print(f"\n{'='*80}")
            print(f"TEST {total_tests}")
            print(f"{'='*80}")

            result = await test_persona_navigation(
                persona=persona,
                question=question,
                docs_url=docs_url,
            )

            logger.log_test(
                persona=result["persona"],
                question=result["question"],
                found_answer=result["found_answer"],
                final_assessment=result["final_assessment"],
            )

            # Brief pause between tests
            await asyncio.sleep(2)

    # Generate report
    print("\n" + "=" * 80)
    print("📊 GENERATING REPORT")
    print("=" * 80 + "\n")

    report_path = logger.save_report()

    # Print detailed summary
    logger.print_summary()

    print("=" * 80)
    print("✅ TESTING COMPLETE")
    print("=" * 80)
    print(f"\n📄 Full detailed report: {report_path}\n")


async def run_testing(args):
    """
    Run documentation navigation tests with parsed args
    """
    print("\n" + "=" * 80)
    print("🧭 DOCUMENTATION NAVIGATION TESTING")
    print("=" * 80 + "\n")

    docs_url = args.docs_url
    personas_file = args.personas_file
    persona_limit = args.limit

    # Validate docs URL
    if not docs_url.startswith("http"):
        print(f"❌ Error: Invalid docs URL: {docs_url}")
        print("   URL must start with http:// or https://")
        sys.exit(1)

    # Load personas from file
    personas = load_personas_from_file(personas_file)

    if personas:
        total_personas = len(personas)

        # Apply limit if specified - randomly sample instead of taking first N
        if persona_limit and persona_limit < len(personas):
            personas = random.sample(personas, persona_limit)
            print(
                f"✓ Loaded {total_personas} personas from {personas_file} (randomly selected {len(personas)} for testing)"
            )
        else:
            print(f"✓ Loaded {len(personas)} personas from {personas_file}")

        print(f"✓ Testing docs site: {docs_url}")
        print(f"✓ Questions per persona: {args.questions}\n")

        await run_navigation_tests(
            docs_url=docs_url,
            personas=personas,
            questions_per_persona=args.questions,
        )
    else:
        print(f"\n⚠️  Could not load personas from {personas_file}")
        print(
            "Using sample personas instead (edit sample_personas.json to customize)..."
        )

        # Apply limit to sample personas if specified
        sample_personas = load_sample_personas()
        if persona_limit and persona_limit < len(sample_personas):
            sample_personas = random.sample(sample_personas, persona_limit)
            print(f"   (randomly selected {len(sample_personas)} sample personas)")

        await run_navigation_tests(
            docs_url=docs_url,
            personas=sample_personas,
            questions_per_persona=args.questions,
        )
