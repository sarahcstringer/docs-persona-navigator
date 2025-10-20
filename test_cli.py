"""
Tests for the docs_persona CLI

Run with: pytest test_cli.py -v
"""

import subprocess
import sys
import json
import tempfile
import os
from pathlib import Path


def run_cli(*args):
    """Helper to run the CLI and capture output"""
    result = subprocess.run(
        [sys.executable, "docs_persona.py"] + list(args),
        capture_output=True,
        text=True,
    )
    return result


class TestCLIHelp:
    """Test help commands work"""

    def test_main_help(self):
        """Test main help command"""
        result = run_cli("--help")
        assert result.returncode == 0
        assert "extract" in result.stdout
        assert "test" in result.stdout

    def test_extract_help(self):
        """Test extract subcommand help"""
        result = run_cli("extract", "--help")
        assert result.returncode == 0
        assert "--max-rows" in result.stdout
        assert "--output" in result.stdout

    def test_test_help(self):
        """Test test subcommand help"""
        result = run_cli("test", "--help")
        assert result.returncode == 0
        assert "--limit" in result.stdout
        assert "--questions" in result.stdout


class TestExtractCommand:
    """Test extract command argument parsing"""

    def test_extract_missing_csv(self):
        """Test extract fails without CSV file"""
        result = run_cli("extract")
        assert result.returncode != 0
        assert "required" in result.stderr.lower() or "error" in result.stderr.lower()

    def test_extract_nonexistent_file(self):
        """Test extract fails with nonexistent file"""
        result = run_cli("extract", "nonexistent_file.csv")
        # Should fail when trying to open the file
        assert result.returncode != 0

    def test_extract_with_max_rows(self):
        """Test extract accepts --max-rows option"""
        # Create a temporary CSV file
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False
        ) as f:
            f.write("question,answer\n")
            f.write("How do I authenticate?,Use API keys\n")
            temp_csv = f.name

        try:
            # This will fail because it needs actual Claude SDK credentials
            # but we're just testing that the argument parsing works
            result = run_cli("extract", temp_csv, "--max-rows", "100")
            # We expect it to fail at the SDK level, not argument parsing
            assert "--max-rows" not in result.stderr
        finally:
            os.unlink(temp_csv)

    def test_extract_with_output(self):
        """Test extract accepts --output option"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False
        ) as f:
            f.write("question,answer\n")
            f.write("How do I authenticate?,Use API keys\n")
            temp_csv = f.name

        try:
            result = run_cli(
                "extract", temp_csv, "--output", "custom_personas.json"
            )
            # Should accept the argument (will fail at SDK level)
            assert "--output" not in result.stderr
            assert "unrecognized arguments" not in result.stderr
        finally:
            os.unlink(temp_csv)


class TestTestCommand:
    """Test test command argument parsing"""

    def test_test_missing_url(self):
        """Test test fails without URL"""
        result = run_cli("test")
        assert result.returncode != 0
        assert "required" in result.stderr.lower() or "error" in result.stderr.lower()

    def test_test_missing_personas_file(self):
        """Test test fails without personas file"""
        result = run_cli("test", "https://example.com")
        assert result.returncode != 0
        assert "required" in result.stderr.lower() or "error" in result.stderr.lower()

    def test_test_invalid_url(self):
        """Test test validates URL format"""
        # Create a temporary personas file
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(
                [
                    {
                        "name": "Test User",
                        "context": "Testing",
                        "questions": ["How does this work?"],
                    }
                ],
                f,
            )
            temp_personas = f.name

        try:
            result = run_cli("test", "not-a-url", temp_personas)
            assert result.returncode != 0
            assert "invalid" in result.stdout.lower() or "http" in result.stdout.lower()
        finally:
            os.unlink(temp_personas)

    def test_test_with_limit(self):
        """Test test accepts --limit option"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(
                [
                    {
                        "name": "Test User",
                        "context": "Testing",
                        "questions": ["How does this work?"],
                    }
                ],
                f,
            )
            temp_personas = f.name

        try:
            result = run_cli(
                "test", "https://example.com", temp_personas, "--limit", "1"
            )
            # Should accept the argument (will fail at SDK/MCP level)
            assert "--limit" not in result.stderr
            assert "unrecognized arguments" not in result.stderr
        finally:
            os.unlink(temp_personas)

    def test_test_with_questions(self):
        """Test test accepts --questions option"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(
                [
                    {
                        "name": "Test User",
                        "context": "Testing",
                        "questions": ["How does this work?"],
                    }
                ],
                f,
            )
            temp_personas = f.name

        try:
            result = run_cli(
                "test", "https://example.com", temp_personas, "--questions", "1"
            )
            # Should accept the argument
            assert "--questions" not in result.stderr
            assert "unrecognized arguments" not in result.stderr
        finally:
            os.unlink(temp_personas)

    def test_test_with_multiple_options(self):
        """Test test accepts multiple options together"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(
                [
                    {
                        "name": "Test User",
                        "context": "Testing",
                        "questions": ["How does this work?"],
                    }
                ],
                f,
            )
            temp_personas = f.name

        try:
            result = run_cli(
                "test",
                "https://example.com",
                temp_personas,
                "--limit",
                "1",
                "--max-steps",
                "10",
                "--questions",
                "1",
            )
            # Should accept all arguments
            assert "unrecognized arguments" not in result.stderr
        finally:
            os.unlink(temp_personas)


class TestSamplePersonas:
    """Test that sample personas file exists and is valid"""

    def test_sample_personas_exists(self):
        """Test sample_personas.json exists in src/"""
        sample_path = Path("src/sample_personas.json")
        assert sample_path.exists(), "sample_personas.json should exist in src/"

    def test_sample_personas_valid_json(self):
        """Test sample_personas.json is valid JSON"""
        sample_path = Path("src/sample_personas.json")
        with open(sample_path) as f:
            personas = json.load(f)
            assert isinstance(personas, list)
            assert len(personas) > 0

    def test_sample_personas_structure(self):
        """Test sample personas have required fields"""
        sample_path = Path("src/sample_personas.json")
        with open(sample_path) as f:
            personas = json.load(f)
            for persona in personas:
                assert "name" in persona
                assert "context" in persona
                assert "questions" in persona
                assert isinstance(persona["questions"], list)
                assert len(persona["questions"]) > 0


class TestSystemPrompt:
    """Test that system_prompt.txt exists"""

    def test_system_prompt_exists(self):
        """Test system_prompt.txt exists in src/"""
        prompt_path = Path("src/system_prompt.txt")
        assert prompt_path.exists(), "system_prompt.txt should exist in src/"

    def test_system_prompt_has_template_vars(self):
        """Test system_prompt.txt contains expected template variables"""
        prompt_path = Path("src/system_prompt.txt")
        with open(prompt_path) as f:
            content = f.read()
            # Check for template variables
            assert "{persona_name}" in content
            assert "{question}" in content
            assert "{start_url}" in content

