# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Local MCP server (Model Context Protocol) that captures and organizes AI prompts as a personal second brain. Built with Python, FastMCP (via `mcp[cli]`), and SQLite (via SQLAlchemy).

## Commands

```bash
uv run server.py              # Run the MCP server
uv run pytest tests/ -v        # Run all tests
uv run pytest tests/test_server.py -v                           # Run server tests only
uv run pytest tests/test_database.py::TestAppendToConversation  # Run a single test class
uv add <package>               # Add a dependency
uv add --dev <package>         # Add a dev dependency
```

## Architecture

- **`server.py`** — FastMCP server exposing 4 tools: `log_conversation`, `log_prompt`, `get_prompts`, `search_prompts`. Tool descriptions instruct the AI client to use exactly 3 lowercase keywords as topics and number messages with `1| message` format.
- **`database.py`** — SQLAlchemy models and query functions. Two tables: `conversations` (topic, source, timestamps) and `prompts` (content, index, FK to conversation). Topic matching deduplicates conversations within a 48-hour window. `configure()` allows swapping the database URL (used by tests for in-memory SQLite).
- **`tests/`** — pytest suite. `test_database.py` covers DB functions. `test_server.py` covers message parsing and end-to-end tool flows including interleaved `log_conversation`/`log_prompt` index ordering.

## Key Design Decisions

- Server assigns prompt indices (not the client). The `1|` numbering from the client is a delimiter for ordering within the message string, not a database index.
- Topic matching is exact string match within a 48-hour window. Topics are always 3 lowercase keywords.
- Both log tools return recent topics in the response so the client can match on subsequent calls.
