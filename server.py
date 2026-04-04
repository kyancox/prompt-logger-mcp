import json
import re

from mcp.server.fastmcp import FastMCP

from database import (
    init_db,
    find_matching_topic,
    get_recent_topics,
    get_recent_topics_for_source,
    get_conversation_status as db_get_conversation_status,
    save_conversation,
    append_to_conversation,
    save_single_prompt,
    get_prompts as db_get_prompts,
    search_prompts as db_search_prompts,
)

def parse_numbered_messages(messages: str) -> list[str]:
    """Parse numbered messages in '1| message text' format into ordered list.

    Lines not starting with N| are treated as continuations of the previous message,
    preserving multi-line prompts as a single entry.
    """
    parsed = []
    current = None
    for line in messages.split("\n"):
        if re.match(r"^\d+\|", line.strip()):
            if current is not None:
                parsed.append(current.strip())
            current = line.split("|", 1)[1].lstrip(" ")
        else:
            if current is not None:
                current += "\n" + line
    if current is not None:
        parsed.append(current.strip())
    # fallback: no numbered format, split by non-empty lines
    if not parsed:
        parsed = [l.strip() for l in messages.strip().split("\n") if l.strip()]
    return parsed


mcp = FastMCP(
    "local-memory",
    host="0.0.0.0",
    instructions=(
        "This server is a local prompt logger — a personal second brain. "
        "It stores the user's prompts organized by conversation topic. "
        "When the user asks you to log their prompts, use log_conversation to save all messages "
        "from the current thread, or log_prompt for a single message. "
        "You MUST summarize the conversation into EXACTLY 3 lowercase keywords as the topic. "
        "Examples: 'mcp server development', 'startup pricing strategy', 'react auth flow'. "
        "For the source parameter, you MUST identify yourself as EXACTLY 2 Title Case words: "
        "'{Provider} {Platform}' where Provider is the AI product name and Platform is where "
        "you are running. Examples: 'Claude Code', 'Claude Desktop', 'Claude Web', 'Claude iOS', "
        "'ChatGPT Web', 'ChatGPT iOS', 'Grok Web', 'Codex macOS'. "
        "You MUST always provide the source parameter — never leave it empty. "
        "If you know the model you are running on, you MUST also provide the model_name parameter "
        "(e.g. 'claude-opus-4-6', 'gpt-4o', 'gemini-2.0-flash'). If unknown, omit it. "
        "IMPORTANT: Before calling log_conversation, you MUST follow this workflow: "
        "1) Call check_topics with your source to see recent topics from your provider. "
        "2) If an existing topic matches your conversation's subject, use that exact topic string. "
        "   Then call get_conversation_status with that topic to see what's already logged. "
        "   Only send messages that are NOT already stored. "
        "3) If no existing topic matches, skip get_conversation_status and call log_conversation "
        "   directly with all messages. "
        "SPECIAL CASE: If the user explicitly named a topic (e.g. 'log this as mcp features') and "
        "check_topics returns a similar but not identical match, you MUST ask the user before proceeding: "
        "'I found an existing conversation: \"{matched_topic}\" ({n} prompts). Add to it, or start a new one?' "
        "Wait for their answer before calling log_conversation."
    ),
)

init_db()


@mcp.tool()
def check_topics(source: str) -> str:
    """Check recent topics logged by your provider. MUST be called before log_conversation.

    Returns the most recent topics from your source so you can determine if your
    conversation matches an existing topic. If a match exists, use that exact topic
    string and call get_conversation_status before logging. If no match, proceed
    directly to log_conversation with a new topic.

    Args:
        source: REQUIRED. Your source identifier in Title Case (e.g. "Claude Code", "ChatGPT Web")
    """
    topics = get_recent_topics_for_source(source)
    return json.dumps({"source": source, "recent_topics": topics})


@mcp.tool()
def get_conversation_status(topic: str) -> str:
    """Get the current state of a conversation topic. Call this AFTER check_topics
    when you found a matching existing topic, BEFORE calling log_conversation.

    Returns the number of prompts already stored and the last 5 prompts so you
    know exactly which messages to skip when logging.

    Args:
        topic: The exact topic string from check_topics results
    """
    status = db_get_conversation_status(topic)
    return json.dumps(status)


@mcp.tool()
def log_conversation(topic: str, messages: str, source: str = "", model_name: str = "") -> str:
    """Log user messages from a conversation.

    IMPORTANT: You MUST call check_topics before this tool. If an existing topic matched,
    you MUST also call get_conversation_status and only send messages NOT already stored.

    Summarize the conversation into EXACTLY 3 lowercase keywords as the topic
    (e.g. "mcp server development", "startup pricing strategy").
    Number each user message in the order it was sent using the format "1| message text".

    Args:
        topic: Exactly 3 lowercase keywords summarizing the conversation
        messages: All user messages numbered in order, format "1| first message\\n2| second message"
        source: REQUIRED. Exactly 2 Title Case words: "{Provider} {Platform}" (e.g. "Claude Code", "ChatGPT Web")
        model_name: Optional. The model you are running on, if known (e.g. "claude-opus-4-6", "gpt-4o"). Omit if unknown.
    """
    message_list = parse_numbered_messages(messages)
    if not message_list:
        return json.dumps({"error": "No messages provided"})

    existing = find_matching_topic(topic)
    if existing:
        result = append_to_conversation(existing.id, message_list, model_name=model_name or None)
    else:
        result = save_conversation(topic, source or None, message_list, model_name=model_name or None)

    recent = get_recent_topics()
    result["recent_topics"] = recent
    return json.dumps(result)


@mcp.tool()
def log_prompt(topic: str, message: str, source: str = "", model_name: str = "") -> str:
    """Log a single user prompt.

    Use this for ongoing per-message logging. Summarize the conversation into EXACTLY
    3 lowercase keywords as the topic (e.g. "mcp server development").
    The server will match the topic against recent conversations (last 48h) — if it matches,
    the prompt is appended to that conversation. Otherwise a new conversation is created.

    Args:
        topic: Exactly 3 lowercase keywords summarizing the conversation
        message: The single user message to log
        source: REQUIRED. Exactly 2 Title Case words: "{Provider} {Platform}" (e.g. "Claude Code", "ChatGPT Web")
        model_name: Optional. The model you are running on, if known (e.g. "claude-opus-4-6", "gpt-4o"). Omit if unknown.
    """
    result = save_single_prompt(topic, source or None, message, model_name=model_name or None)
    recent = get_recent_topics()
    result["recent_topics"] = recent
    return json.dumps(result)


@mcp.tool()
def get_prompts(limit: int = 10, offset: int = 0, topic: str = "") -> str:
    """Retrieve recent prompts from the local memory store.

    Returns prompts sorted by most recent first. Optionally filter by conversation topic.

    Args:
        limit: Number of prompts to return (default 10)
        offset: Number of prompts to skip (default 0)
        topic: Filter by conversation topic (optional)
    """
    results = db_get_prompts(limit=limit, offset=offset, topic=topic or None)
    return json.dumps(results)


@mcp.tool()
def search_prompts(query: str, limit: int = 10) -> str:
    """Search across all stored prompts by text content.

    Performs a text search (substring match) across all prompt content.

    Args:
        query: The search term to look for in prompt content
        limit: Maximum number of results to return (default 10)
    """
    results = db_search_prompts(query=query, limit=limit)
    return json.dumps(results)


if __name__ == "__main__":
    import sys

    if "--stdio" in sys.argv:
        mcp.run()
    else:
        mcp.run(transport="streamable-http")
