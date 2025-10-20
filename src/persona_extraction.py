"""
Persona Extraction Module

Analyzes chat interactions from documentation sites to create realistic user personas
for navigation testing. Works with any CSV format - Claude handles the parsing.

This module is used by docs_persona.py to extract 5-10 user personas with:
- User roles and contexts
- Typical questions they ask
- Real scenarios from actual usage

Usage: python docs_persona.py extract <csv_file> [OPTIONS]
"""

import json
import os
import re
import sys

from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions,
                              ClaudeSDKClient, TextBlock)


def load_csv_raw(csv_path, max_rows=500):
    """Load raw CSV content without parsing - let Claude handle the format."""
    with open(csv_path, "r", encoding="utf-8") as f:
        lines = f.readlines()
        # Take header + first N rows for analysis
        return "".join(lines[: max_rows + 1])  # +1 for header


async def create_personas(csv_content):
    """Use Claude to create personas from user questions in CSV."""

    print("\n" + "=" * 80)
    print("🤖 Creating User Personas from Chat Data")
    print("=" * 80 + "\n")

    system_prompt = """You are a documentation UX expert creating user personas from real documentation chat data.

Your goal is to create 5-10 realistic personas that represent different types of users asking questions about the product/platform.

IMPORTANT:
- Base personas on the actual questions you see in the CSV data
- Make them feel like real people with real use cases
- Include specific, realistic questions they would ask (from the actual data)
- Cover different user types: exploring, implementing, debugging, evaluating
"""

    options = ClaudeAgentOptions(system_prompt=system_prompt, max_turns=5)

    personas_text = ""

    try:
        async with ClaudeSDKClient(options=options) as client:
            print("📝 Analyzing CSV and creating personas...")

            personas_prompt = f"""Here is a CSV export of chat interactions from a documentation site. The CSV contains user questions and responses.

Analyze the questions in this CSV and create 5-10 detailed, realistic persona scenarios based on what you see.

CSV DATA:
```csv
{csv_content}
```

Create personas in this EXACT format:

**Persona 1: [Role/Title]**
**Context**: [Who they are, what they're building/doing]
**Scenario**: "I'm [role description] and I [what they're trying to do]. My question is [specific question based on real data]..."
**Sentiment**: [exploring / learning / implementing / frustrated / blocked]
**Typical Questions**:
- [Example question 1 from actual data above]
- [Example question 2 from actual data above]
- [Example question 3 from actual data above]

Include a mix of:
- Engineers building features with the product
- Developers debugging specific errors
- Teams evaluating the product for their use case
- People implementing specific functionality
- Users exploring API capabilities
Provide 5-10 personas covering the main use cases."""

            await client.query(personas_prompt)

            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            personas_text += block.text + "\n"

            print("✓ Personas created\n")

    except Exception as e:
        print(f"❌ Error creating personas: {e}")
        import traceback

        traceback.print_exc()
        raise

    return personas_text


def parse_personas_from_text(personas_text: str) -> list:
    """
    Parse persona text into structured format for navigation testing.
    Extracts persona name, context, and questions from the Claude-generated text.
    """
    personas = []

    # Split by persona sections (looking for **Persona patterns)
    persona_sections = re.split(r"\*\*Persona \d+:", personas_text)

    for section in persona_sections[1:]:  # Skip first split (before first persona)
        persona = {"name": "", "context": "", "questions": []}

        # Extract name (first line or up to **)
        name_match = re.search(r"^([^*\n]+)", section.strip())
        if name_match:
            persona["name"] = name_match.group(1).strip()

        # Extract context
        context_match = re.search(r"\*\*Context\*\*:?\s*([^\n]+)", section)
        if context_match:
            persona["context"] = context_match.group(1).strip()

        # Extract typical questions
        questions_section = re.search(
            r"\*\*Typical Questions\*\*:?\s*(.*?)(?=\n\n|\*\*|$)", section, re.DOTALL
        )
        if questions_section:
            questions_text = questions_section.group(1)
            # Extract bullet points
            questions = re.findall(r"[-•]\s*([^\n]+)", questions_text)
            persona["questions"] = [q.strip() for q in questions if q.strip()]

        # Only add if we got at least name and questions
        if persona["name"] and persona["questions"]:
            personas.append(persona)

    return personas


async def run_extraction(args):
    """Main execution function that takes parsed args"""
    print("\n" + "=" * 80)
    print("👥 PERSONA EXTRACTION FROM DOCUMENTATION CHAT DATA")
    print("=" * 80 + "\n")

    csv_path = args.csv_path

    # Check if file exists
    try:
        with open(csv_path, "r") as f:
            pass
    except FileNotFoundError:
        print(f"❌ Error: File not found: {csv_path}")
        sys.exit(1)

    # Step 1: Load raw CSV
    print(f"📁 Loading CSV data from: {csv_path}")
    print(f"📊 Max rows to analyze: {args.max_rows}")
    csv_content = load_csv_raw(csv_path, max_rows=args.max_rows)
    num_lines = csv_content.count("\n")
    print(f"✓ Loaded CSV ({num_lines} rows)\n")

    # Step 2: Create personas with Claude (it will parse the CSV)
    personas_text = await create_personas(csv_content)

    # Step 3: Parse and export personas
    print("💾 Parsing and exporting personas...")
    personas = parse_personas_from_text(personas_text)

    if personas:
        # Generate output filename based on input CSV or use custom output
        if args.output:
            personas_output_path = args.output
        else:
            csv_basename = os.path.splitext(os.path.basename(csv_path))[0]
            personas_output_path = f"{csv_basename}_personas.json"

        with open(personas_output_path, "w", encoding="utf-8") as f:
            json.dump(personas, f, indent=2)
        print(f"✓ Exported {len(personas)} personas to: {personas_output_path}")
        print("  → Use this file with docs_navigation_test.py\n")

        # Print persona summary
        print("=" * 80)
        print("📋 PERSONAS CREATED:")
        print("=" * 80)
        for i, persona in enumerate(personas, 1):
            print(f"\n{i}. {persona['name']}")
            print(f"   Context: {persona['context']}")
            print(f"   Questions: {len(persona['questions'])}")
        print()
    else:
        print("⚠️  Could not parse personas from analysis results\n")

    print("=" * 80)
    print("✅ PERSONA EXTRACTION COMPLETE")
    print("=" * 80)
    print(f"\n📄 Personas saved to: {personas_output_path if personas else 'N/A'}")
    print(f"📊 Total personas: {len(personas) if personas else 0}")
    if personas:
        print("\nNext step:")
        print(f"  python docs_persona.py test <docs_url> {personas_output_path}")
        print("\nExample:")
        print(
            f"  python docs_persona.py test https://example.com {personas_output_path}"
        )
    print()
