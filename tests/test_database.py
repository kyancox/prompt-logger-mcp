import pytest

from database import (
    configure,
    init_db,
    save_conversation,
    append_to_conversation,
    save_single_prompt,
    find_matching_topic,
    get_recent_topics,
    get_prompts,
    search_prompts,
)


@pytest.fixture(autouse=True)
def fresh_db():
    """Give every test a fresh in-memory database."""
    configure("sqlite:///:memory:")
    init_db()
    yield


class TestSaveConversation:
    def test_creates_conversation_with_prompts(self):
        result = save_conversation("mcp server development", "claude", ["hello", "world"])
        assert result["topic"] == "mcp server development"
        assert result["last_prompt_index"] == 2

    def test_prompts_are_indexed_sequentially(self):
        save_conversation("mcp server development", "claude", ["first", "second", "third"])
        prompts = get_prompts(limit=10)
        indices = sorted([p["prompt_index"] for p in prompts])
        assert indices == [1, 2, 3]

    def test_source_is_stored(self):
        save_conversation("mcp server development", "chatgpt", ["hello"])
        topics = get_recent_topics()
        assert topics[0]["source"] == "chatgpt"


class TestAppendToConversation:
    def test_appends_to_existing(self):
        result = save_conversation("mcp server development", "claude", ["first", "second"])
        conv_id = result["conversation_id"]

        result = append_to_conversation(conv_id, ["third", "fourth"])
        assert result["last_prompt_index"] == 4

        prompts = get_prompts(limit=10)
        assert len(prompts) == 4

    def test_indices_continue_from_last(self):
        result = save_conversation("mcp server development", "claude", ["first", "second"])
        append_to_conversation(result["conversation_id"], ["third"])

        prompts = get_prompts(limit=10)
        indices = sorted([p["prompt_index"] for p in prompts])
        assert indices == [1, 2, 3]

    def test_index_is_15th_after_14_prompts(self):
        result = save_conversation("mcp server development", "claude",
            [f"message {i}" for i in range(1, 15)])
        assert result["last_prompt_index"] == 14

        save_single_prompt("mcp server development", "claude", "the 15th message")

        prompts = get_prompts(limit=20, topic="mcp server development")
        indices = sorted([p["prompt_index"] for p in prompts])
        assert indices == list(range(1, 16))
        assert indices[-1] == 15

    def test_raises_for_missing_conversation(self):
        with pytest.raises(ValueError):
            append_to_conversation(999, ["hello"])


class TestSaveSinglePrompt:
    def test_creates_new_when_no_match(self):
        result = save_single_prompt("mcp server development", "claude", "hello")
        assert result["last_prompt_index"] == 1
        assert result["topic"] == "mcp server development"

    def test_appends_when_topic_matches(self):
        save_conversation("mcp server development", "claude", ["first"])
        save_single_prompt("mcp server development", "claude", "second")

        prompts = get_prompts(limit=10)
        assert len(prompts) == 2


class TestFindMatchingTopic:
    def test_finds_recent_topic(self):
        save_conversation("mcp server development", "claude", ["hello"])
        assert find_matching_topic("mcp server development") is not None

    def test_no_match_for_different_topic(self):
        save_conversation("mcp server development", "claude", ["hello"])
        assert find_matching_topic("startup pricing strategy") is None

    def test_exact_match_only(self):
        save_conversation("mcp server development", "claude", ["hello"])
        assert find_matching_topic("mcp server") is None


class TestGetPrompts:
    def test_limit(self):
        save_conversation("mcp server development", "claude", ["a", "b", "c", "d", "e"])
        assert len(get_prompts(limit=3)) == 3

    def test_offset(self):
        save_conversation("mcp server development", "claude", ["a", "b", "c"])
        assert len(get_prompts(limit=10, offset=1)) == 2

    def test_filter_by_topic(self):
        save_conversation("mcp server development", "claude", ["hello"])
        save_conversation("startup pricing strategy", "chatgpt", ["world"])

        prompts = get_prompts(limit=10, topic="mcp server development")
        assert len(prompts) == 1
        assert prompts[0]["conversation_topic"] == "mcp server development"


class TestSearchPrompts:
    def test_finds_matching(self):
        save_conversation("mcp server development", "claude", ["build an MCP", "what is MCP?"])
        assert len(search_prompts("MCP")) == 2

    def test_no_results_for_no_match(self):
        save_conversation("mcp server development", "claude", ["hello"])
        assert len(search_prompts("nonexistent")) == 0

    def test_limit(self):
        save_conversation("mcp server development", "claude", ["test a", "test b", "test c"])
        assert len(search_prompts("test", limit=2)) == 2
