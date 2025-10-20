# 📚 Documentation Persona Analysis & Testing

This toolkit analyzes user data (chat logs, support tickets, user feedback, etc.) to create realistic personas, then simulates those users navigating your documentation site to identify gaps, measure findability, and improve the information architecture.

Built with [Claude Agent SDK](https://github.com/anthropics/claude-agent-sdk-python) and [Playwright MCP](https://github.com/microsoft/playwright-mcp).

---

## What this does

### 1. **Extract user personas** (`docs_persona.py extract`)
Analyzes CSV data from various sources (chat logs, support tickets, user feedback, etc.) to create 5-10 realistic user personas with:
- User roles and contexts
- Typical questions they ask
- Sentiment indicators (exploratory vs frustrated)
- Real scenarios from actual usage

### 2. **Test documentation usability** (`docs_persona.py test`)
Simulates each persona navigating your docs site like a real user would:
- Uses actual browser automation (Playwright MCP)
- Tries to find answers via search and navigation
- Reports whether answers were findable or not
- Identifies specific documentation gaps with context

## 🚀 Get started with the toolkit

### Prerequisites

- **Python 3.8+**
- **Node.js 18+** (for Playwright MCP and Claude Code)
- [**Claude Code**](https://github.com/anthropic-ai/claude-code) installed and authenticated
- **CSV file** with user data (chat logs, support tickets, user questions, feedback, etc.)
- **Install dependencies**:

```bash 
pip install -r requirements.txt
```

### Basic usage

```bash
# Step 1: Extract personas from your user data CSV
python docs_persona.py extract user-data.csv

# Step 2: Test your documentation with those personas
python docs_persona.py test https://example.com user-data_personas.json

# Or try it quickly with the included sample personas:
python docs_persona.py test https://example.com src/sample_personas.json
```

**⚠️ Important:** Only run **one test session at a time**. Running multiple tests in parallel causes browser conflicts because they share the same Playwright MCP browser instance.

**That's it!** You'll get:
- A JSON file with extracted personas
- A detailed markdown report showing navigation test results

## Detailed usage

The `docs_persona.py` CLI provides two main commands:

```bash
python docs_persona.py extract <csv_file> [OPTIONS]
python docs_persona.py test <docs_url> <personas_file> [OPTIONS]
```

Run `python docs_persona.py --help` to see all available commands, or `python docs_persona.py extract --help` / `python docs_persona.py test --help` for command-specific help.

### Step 1: Extract personas

Analyzes any CSV file containing user data — chat logs, support tickets, user questions, feedback forms, etc. Claude automatically understands the CSV format and extracts meaningful patterns.

**Supported data sources:**
- Documentation chat logs
- Customer support tickets
- User feedback and surveys
- Help desk inquiries
- Community forum questions
- Any CSV with user questions/interactions

```bash
python docs_persona.py extract <path_to_csv> [OPTIONS]
```

**Examples:**
```bash
# Basic extraction
python docs_persona.py extract support-tickets.csv

# From chat logs
python docs_persona.py extract chat-logs-2024.csv --max-rows 300

# From user feedback with custom output name
python docs_persona.py extract user-feedback.csv --output personas.json
```

**Options:**
- `--max-rows N`: Limit analysis to first N rows (default: 500)
- `--output FILE` or `-o FILE`: Custom output filename (default: `<csv_basename>_personas.json`)

**Output:** `support-tickets_personas.json` (or your custom filename)

This JSON file contains structured personas like:
```json
[
  {
    "name": "API Integration Engineer",
    "context": "Building a real-time chat application",
    "scenario": "Needs to authenticate API requests and handle rate limits",
    "sentiment": "frustrated",
    "typical_questions": [
      "How do I authenticate with the API?",
      "What's the rate limit for chat completions?",
      "How do I handle 429 errors?"
    ]
  }
]
```

### Step 2: Test documentation navigation

Simulates real users (the personas) navigating your docs site to find answers.

```bash
python docs_persona.py test <docs_url> <personas_file> [OPTIONS]
```

**Examples:**
```bash
# Test all personas
python docs_persona.py test https://example.com personas.json

# Test only 3 random personas (for quick testing)
python docs_persona.py test https://example.com support-tickets_personas.json --limit 3

# Test more questions per persona
python docs_persona.py test https://example.com personas.json --questions 3
```

**Options:**
- `--limit N`: Randomly select N personas for testing
- `--questions N`: Number of questions to test per persona (default: 2)

Run `python docs_persona.py test --help` for full usage information.

**Output:** `docs_navigation_test_YYYYMMDD_HHMMSS.md`

This markdown report includes:
- ✅ **What worked**: List of successfully answered questions
- 🚨 **Documentation gaps**: Failed questions with the agent's explanation of why it couldn't find the answer
- 💡 **Next steps**: Recommended actions

---

## Understanding the results

### Persona extraction output

**Good indicators:**
- Mix of exploratory and goal-oriented questions
- Questions span different topics
- Most personas show "exploratory" or "neutral" sentiment

**Red flags:**
- High proportion of "frustrated" sentiment
- Repeated questions about the same unclear topic
- Many error-related or troubleshooting questions

---

### Navigation test output

The report focuses on **outcomes**, not navigation details:

**What Worked** section shows successfully answered questions:
```markdown
## ✅ What Worked

- **API Integration Engineer**: "How do I authenticate with the API?"
- **Documentation Explorer**: "Where can I find code examples?"
```

**Documentation Gaps** section shows failed questions with context:
```markdown
## 🚨 Documentation Gaps (1 found)

### Integration Developer: "What's the rate limit for webhook callbacks?"

**Agent's assessment**: After searching through the Webhooks documentation, 
API Reference, and Rate Limits pages, I could not find specific rate limit 
information for webhook callbacks. The rate limits page only covers API 
endpoints, not webhooks. This appears to be a documentation gap.
```

This tells you **what content is missing or hard to find**, not how the agent happened to navigate on this particular run.

---

## How it works

### Persona extraction
1. Loads raw CSV content (any format)
2. Uses Claude to analyze queries and identify patterns
3. Extracts common user types, contexts, and question patterns
4. Generates realistic personas with sentiment analysis

### Navigation testing
1. For each persona and question:
   - Launches a real browser via Playwright MCP
   - Navigates to your docs homepage
   - Searches for answers using search bar and navigation
   - Clicks links, reads content, tries different searches
   - **Gives up if frustrated and can't find it** (like a real user)
2. Assesses whether an answer was found (FOUND or GIVEUP)
3. Compiles a report showing what worked and what didn't

**Key feature:** The agent is instructed to behave like an **impatient real user**:
- Skims content, doesn't read everything
- Gives heavy weight to top search results
- Can give up if frustrated (no artificial step limits)
- Focuses on the first screen of content (doesn't scroll forever)

### Customize agent behavior

The agent's behavior is controlled by `system_prompt.txt`. You can edit this file to:
- Change how aggressively the agent searches
- Adjust patience level (how quickly it gives up)
- Modify navigation strategy (search-first vs browse-first)
- Add domain-specific instructions

Example customizations:
```txt
# Make agent more patient
**Impatience**: If you've looked at 5+ pages without finding an answer...

# Make agent more thorough
**Skim mode**: Read carefully through sections that seem relevant...

# Add domain-specific behavior
**Special Instructions**: This is a blockchain docs site, so look for...
```

### Run Multiple Times for Better Coverage

**Important**: Because LLMs are nondeterministic, each test run may produce different results:
- The agent might try search vs. navigation in different orders
- It might focus on different aspects of the question
- Navigation paths and strategies can vary

**Best practice**: Run tests 2-3 times to:
- Capture different navigation patterns
- Identify intermittent findability issues
- Get a more complete picture of documentation usability

```bash
# Run the same test multiple times
python docs_persona.py test https://example.com personas.json
# ... review results, then run again ...
python docs_persona.py test https://example.com personas.json
```

### Adjust Test Parameters

Use CLI flags to customize testing behavior:

```bash
# Test more questions per persona
python docs_persona.py test https://example.com personas.json --questions 3

# Test only a subset of personas for quick feedback
python docs_persona.py test https://example.com personas.json --limit 3

# Combine options
python docs_persona.py test https://example.com personas.json --questions 3 --limit 5
```

### Test custom personas

You can create your own personas JSON file (see `sample_personas.json` for an example):
```json
[
  {
    "name": "Your Custom Persona",
    "context": "Their situation and background",
    "questions": [
      "Question 1 to test",
      "Question 2 to test"
    ]
  }
]
```

Then run:
```bash
python docs_persona.py test https://example.com custom_personas.json
```

### Test a different docs site

Simply change the URL:
```bash
python docs_persona.py test https://your-docs-site.com personas.json
```

---

## 📁 Project Structure

```
docs-persona-analysis/
├── docs_persona.py              # Main CLI entry point
├── src/                         # Core modules
│   ├── persona_extraction.py   # Persona extraction logic
│   ├── docs_navigation_test.py # Navigation testing logic
│   ├── navigation_logger.py    # Test logging and reporting
│   ├── system_prompt.txt        # Agent behavior configuration
│   └── sample_personas.json    # Example personas for quick testing
├── requirements.txt             # Python dependencies
└── README.md                    # This file
```

**Note**: All functionality is accessed through `docs_persona.py` - the `src/` modules are not meant to be run directly.

---

## ⚠️ Limitations

**This tool is NOT a replacement for real user testing.** It's designed to:
- ✅ **Complement** user research by identifying obvious gaps and navigation issues at scale
- ✅ Provide **quick feedback** during documentation iterations
- ✅ Test documentation **continuously** as part of your workflow
- ✅ Surface **findability issues** that real users might encounter

**What it can't do:**
- ❌ Capture the full complexity of real user behavior and mental models
- ❌ Identify design or UX issues beyond navigation and findability
- ❌ Understand domain-specific context that experienced users bring
- ❌ Replace qualitative feedback from actual user interviews

**Best used as:** An automated smoke test for documentation usability that helps you catch issues early and prioritize areas for deeper user research.

---

## 🔧 Troubleshooting

### "Browser session conflicts" or blank tabs opening

**Problem:** Running multiple test sessions simultaneously causes Playwright MCP browser conflicts.

**Solution:** Only run one test session at a time. If you encounter this:
1. Wait for the current test to finish
2. Or kill the process (`Ctrl+C`) and restart
3. Avoid running tests in parallel (e.g., in multiple terminal windows)

### Computer sleep/wake issues

**Problem:** Leaving tests running when your computer goes to sleep may cause browser issues when it wakes.

**Solution:** Don't leave tests running during computer sleep. These are meant to be quick feedback loops (a few minutes), not long-running processes. If you need to step away, stop the test and restart when you return.

---

## 📚 Additional Resources

- [Claude Agent SDK Documentation](https://github.com/anthropics/claude-agent-sdk-python)
- [Playwright MCP Server](https://github.com/microsoft/playwright-mcp)
- [Model Context Protocol](https://modelcontextprotocol.io)

---

**Built with Claude Agent SDK and Playwright MCP**

