import json
import pytest

from database import configure, init_db, get_prompts
from server import parse_numbered_messages, log_conversation, log_prompt


@pytest.fixture(autouse=True)
def fresh_db():
    """Give every test a fresh in-memory database."""
    configure("sqlite:///:memory:")
    init_db()
    yield


class TestParseNumberedMessages:
    def test_parses_numbered_format(self):
        raw = "1| hello world\n2| how are you\n3| goodbye"
        result = parse_numbered_messages(raw)
        assert result == ["hello world", "how are you", "goodbye"]

    def test_preserves_order(self):
        raw = "1| first\n2| second\n3| third"
        result = parse_numbered_messages(raw)
        assert result[0] == "first"
        assert result[2] == "third"

    def test_handles_messages_with_pipes(self):
        raw = "1| what is x | y in python?"
        result = parse_numbered_messages(raw)
        assert result == ["what is x | y in python?"]

    def test_skips_empty_lines(self):
        raw = "1| hello\n\n2| world\n\n"
        result = parse_numbered_messages(raw)
        assert result == ["hello", "world"]

    def test_handles_unnumbered_fallback(self):
        raw = "hello world\ngoodbye world"
        result = parse_numbered_messages(raw)
        assert result == ["hello world", "goodbye world"]

    def test_strips_whitespace(self):
        raw = "  1|   hello world  \n  2|   goodbye  "
        result = parse_numbered_messages(raw)
        assert result == ["hello world", "goodbye"]

    def test_multiline_message_not_split(self):
        # Regression: a prompt with embedded newlines must be stored as one entry,
        # not fragmented into multiple prompts (caught by real Codex tool call).
        raw = (
            "1| i want to add a new quiz. quiz 3.\n"
            "2| ok. walk me through what i need to do for quiz 3 step by step\n"
            "3| csv path: test_data/sp26/Quiz 3.csv\n"
            "rubric path: other_data/quiz3_rubric.tex\n"
            "\n"
            "go\n"
            "4| you are talking way too much. just tell me what we need to do\n"
            "5| start with creating the config\n"
            "6| build the 2 templates\n"
            "7| great work. it worked perfectly. now write a md file\n"
            "8| great now lets do quiz 4 first. \n"
            "\n"
            "a note about quiz 4:\n"
            "i don't have the REAL csv yet. it hasn't been released to students yet.\n"
            "here is the rubric for other_data/quiz4.tex\n"
            "\n"
            "note that this is DP and has a lot of matrices.\n"
            "\n"
            "i would like to take care of quiz 4 now, before it gets released.\n"
            "9| yeah create the config py"
        )
        result = parse_numbered_messages(raw)
        assert len(result) == 9
        # message 3 has continuation lines
        assert result[2].startswith("csv path: test_data/sp26/Quiz 3.csv")
        assert "rubric path" in result[2]
        assert "go" in result[2]
        # message 8 has several continuation lines with newlines and blank lines
        assert result[7].startswith("great now lets do quiz 4 first.")
        assert "a note about quiz 4" in result[7]
        assert "i don't have the REAL csv yet" in result[7]
        assert "i would like to take care of quiz 4 now" in result[7]


class TestLogConversationTool:
    def test_new_conversation(self):
        result = json.loads(log_conversation(
            topic="mcp server development",
            messages="1| how do I build an MCP server?\n2| what framework should I use?\n3| lets start with FastMCP",
            source="claude",
        ))
        assert result["topic"] == "mcp server development"
        assert result["last_prompt_index"] == 3
        assert "recent_topics" in result

    def test_returns_recent_topics(self):
        log_conversation(
            topic="mcp server development",
            messages="1| what is MCP?\n2| how does stdio work?\n3| show me an example",
            source="claude",
        )
        result = json.loads(log_conversation(
            topic="startup pricing strategy",
            messages="1| what should I charge?\n2| how do competitors price?\n3| freemium vs paid",
            source="chatgpt",
        ))
        topics = [t["topic"] for t in result["recent_topics"]]
        assert "mcp server development" in topics
        assert "startup pricing strategy" in topics

    def test_empty_messages_returns_error(self):
        result = json.loads(log_conversation(
            topic="mcp server development",
            messages="",
            source="claude",
        ))
        assert "error" in result

    def test_whitespace_only_messages_returns_error(self):
        result = json.loads(log_conversation(
            topic="mcp server development",
            messages="   \n\n   ",
            source="claude",
        ))
        assert "error" in result


class TestLogPromptTool:
    def test_new_conversation(self):
        result = json.loads(log_prompt(
            topic="mcp server development",
            message="how do I build an MCP?",
            source="claude",
        ))
        assert result["topic"] == "mcp server development"
        assert result["last_prompt_index"] == 1
        assert "recent_topics" in result


class TestLogConversationThenLogPrompt:
    """Log a full conversation first, then append single prompts. Verify index ordering."""

    def test_log_prompt_continues_index_after_conversation(self):
        log_conversation(
            topic="mcp server development",
            messages="1| how do I build an MCP server?\n2| what framework should I use?\n3| lets start with FastMCP",
            source="claude",
        )

        log_prompt(topic="mcp server development", message="actually what about the official SDK?", source="claude")
        log_prompt(topic="mcp server development", message="ok lets use mcp[cli] with uv", source="claude")

        prompts = get_prompts(limit=10, topic="mcp server development")
        indices = sorted([p["prompt_index"] for p in prompts])
        assert indices == [1, 2, 3, 4, 5]

        contents = {p["prompt_index"]: p["content"] for p in prompts}
        assert contents[1] == "how do I build an MCP server?"
        assert contents[3] == "lets start with FastMCP"
        assert contents[4] == "actually what about the official SDK?"
        assert contents[5] == "ok lets use mcp[cli] with uv"

    def test_multiple_log_prompts_after_large_conversation(self):
        messages = "\n".join([f"{i}| message number {i}" for i in range(1, 11)])
        log_conversation(
            topic="react auth flow",
            messages=messages,
            source="cursor",
        )

        log_prompt(topic="react auth flow", message="one more thing about tokens", source="cursor")
        log_prompt(topic="react auth flow", message="and refresh token rotation", source="cursor")
        log_prompt(topic="react auth flow", message="ok I think I get it now", source="cursor")

        prompts = get_prompts(limit=20, topic="react auth flow")
        indices = sorted([p["prompt_index"] for p in prompts])
        assert indices == list(range(1, 14))
        assert indices[-1] == 13


class TestLogPromptThenLogConversation:
    """Start with single prompts, then log a full conversation to the same topic."""

    def test_log_conversation_continues_index_after_prompts(self):
        log_prompt(topic="database schema design", message="should I use SQLAlchemy?", source="claude")
        log_prompt(topic="database schema design", message="what about raw sqlite3?", source="claude")
        log_prompt(topic="database schema design", message="ok SQLAlchemy it is", source="claude")

        log_conversation(
            topic="database schema design",
            messages="1| now how do I set up migrations?\n2| do I need alembic?\n3| what about the models?",
            source="claude",
        )

        prompts = get_prompts(limit=10, topic="database schema design")
        indices = sorted([p["prompt_index"] for p in prompts])
        assert indices == [1, 2, 3, 4, 5, 6]

        contents = {p["prompt_index"]: p["content"] for p in prompts}
        assert contents[1] == "should I use SQLAlchemy?"
        assert contents[3] == "ok SQLAlchemy it is"
        assert contents[4] == "now how do I set up migrations?"
        assert contents[6] == "what about the models?"

    def test_interleaved_prompt_and_conversation(self):
        log_prompt(topic="api rate limiting", message="how do I rate limit?", source="chatgpt")

        log_conversation(
            topic="api rate limiting",
            messages="1| what about token buckets?\n2| sliding window vs fixed?\n3| show me an implementation",
            source="chatgpt",
        )

        log_prompt(topic="api rate limiting", message="what about Redis for distributed rate limiting?", source="chatgpt")

        prompts = get_prompts(limit=10, topic="api rate limiting")
        indices = sorted([p["prompt_index"] for p in prompts])
        assert indices == [1, 2, 3, 4, 5]

        contents = {p["prompt_index"]: p["content"] for p in prompts}
        assert contents[1] == "how do I rate limit?"
        assert contents[2] == "what about token buckets?"
        assert contents[4] == "show me an implementation"
        assert contents[5] == "what about Redis for distributed rate limiting?"
