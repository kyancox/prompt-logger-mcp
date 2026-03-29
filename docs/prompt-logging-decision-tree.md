# Prompt Logging Decision Tree

How an MCP client should decide what to call when the user says "log my prompts."

---

## The Flow

```
User says "log my prompts"
│
├─ Has the client logged prompts EARLIER in this session?
│  │
│  ├─ YES ─── Does the client still have the topic + last_prompt_index in context?
│  │          │
│  │          ├─ YES ─── log_conversation (only new messages since last index)
│  │          │          [1 tool call]
│  │          │
│  │          └─ NO ──── get_conversation_status(topic) → log_conversation
│  │                     [2 tool calls]
│  │
│  └─ NO ──── check_topics(source)
│             │
│             ├─ Existing topic matches this conversation?
│             │  │
│             │  ├─ YES ─── get_conversation_status(matched topic) → log_conversation (new only)
│             │  │          [3 tool calls]
│             │  │
│             │  └─ NO ──── log_conversation (all messages, new topic)
│             │             [2 tool calls]
│             │
│             └─ No topics returned at all?
│                │
│                └─ log_conversation (all messages, new topic)
│                   [2 tool calls]
```

---

## Tool Call Summary

| Scenario | Tool Calls | Flow |
|----------|-----------|------|
| Repeat log, context intact | 1 | `log_conversation` |
| Repeat log, context lost | 2 | `get_conversation_status` → `log_conversation` |
| First log, existing topic found | 3 | `check_topics` → `get_conversation_status` → `log_conversation` |
| First log, new topic | 2 | `check_topics` → `log_conversation` |
| First log, no topics exist | 2 | `check_topics` → `log_conversation` |

---

## Tools

### check_topics(source)
- **When**: First time logging in a session
- **Input**: Source identifier (e.g. "Claude Code")
- **Returns**: `{ source, recent_topics: [{ id, topic, prompt_count, updated_at }] }`
- **Purpose**: Let the client pick the right topic (semantic match) instead of creating a duplicate

### get_conversation_status(topic)
- **When**: An existing topic was found (via check_topics or client memory)
- **Input**: Exact topic string
- **Returns**: `{ exists, conversation_id, topic, last_prompt_index, last_prompts: [{ index, content }] }`
- **Purpose**: Client knows exactly where to pick up — skip already-stored messages

### log_conversation(topic, messages, source, model_name?)
- **When**: After the above checks (or directly for a brand new topic)
- **Input**: Topic, numbered messages, source, optional model name
- **Returns**: `{ conversation_id, topic, last_prompt_index, recent_topics }`
- **Purpose**: The `last_prompt_index` in the response enables the fast path (1 tool call) on repeat logs

---

## Notes

- The 3-call flow only happens ONCE per session per topic. After that it's 1-2 calls.
- The client LLM does the semantic matching (is "mcp web features" the same as "mcp webapp features"?). This is what LLMs are good at.
- Source filtering prevents cross-provider confusion (Claude Code only sees Claude Code topics).
