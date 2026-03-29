# Prompt Logging Decision Tree

How an MCP client should decide what to call when the user says "log my prompts."

---

## Decision Flowchart

```mermaid
%%{init: {'theme': 'neutral'}}%%
flowchart TD
    A["User says 'log my prompts'"] --> B{"Logged earlier<br/>in this session?"}

    B -->|Yes| C{"Topic + last_prompt_index<br/>still in context?"}
    C -->|Yes| D["log_conversation<br/><i>only new messages</i><br/><b>1 tool call</b>"]
    C -->|No| E["get_conversation_status(topic)"] --> F["log_conversation<br/><i>only new messages</i><br/><b>2 tool calls</b>"]

    B -->|No| G["check_topics(source)"]
    G --> H{"Existing topic<br/>matches?"}
    H -->|Yes| I["get_conversation_status(topic)"] --> J["log_conversation<br/><i>only new messages</i><br/><b>3 tool calls</b>"]
    H -->|No| K["log_conversation<br/><i>all messages, new topic</i><br/><b>2 tool calls</b>"]
```

---

## Flow A: First time logging (or context lost)

```mermaid
sequenceDiagram
    participant User
    participant Client as Client (LLM)
    participant Server as MCP Server

    User->>Client: "log my prompts"

    Note over Client,Server: Step 1 — Topic discovery
    Client->>Server: check_topics(source="Claude Code")
    Server-->>Client: recent_topics: [{ topic: "mcp webapp features", prompt_count: 46 }]

    Note over Client: Client decides: does an existing topic match?

    alt MATCH FOUND — append to existing topic
        Note over Client,Server: Step 2 — Check what's already stored
        Client->>Server: get_conversation_status(topic="mcp webapp features")
        Server-->>Client: { last_prompt_index: 46, last_prompts: [...] }

        Note over Client,Server: Result — Log only NEW messages (after index 46)
        Client->>Server: log_conversation(messages="47| ...\n48| ...")
        Server-->>Client: { topic, last_prompt_index: 52 }
    else NO MATCH — create new topic
        Note over Client,Server: Result — Log all messages under new topic
        Client->>Server: log_conversation(topic="new topic", messages="1| ...\n2| ...")
        Server-->>Client: { topic, last_prompt_index: 12 }
    end

    Client->>User: Done
```

---

## Flow B: Repeat log — fast path

```mermaid
sequenceDiagram
    participant User
    participant Client as Client (LLM)
    participant Server as MCP Server

    Note over Client: Remembers from previous response:<br/>topic="mcp webapp features"<br/>last_prompt_index=52

    User->>Client: "log my prompts"

    Note over Client,Server: Single call — skip check_topics and get_conversation_status
    Client->>Server: log_conversation(topic="mcp webapp features", messages="53| ...\n54| ...")
    Server-->>Client: { topic, last_prompt_index: 58 }

    Client->>User: Done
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

## Tool Return Shapes

### check_topics(source)
- **When**: First time logging in a session
- **Returns**: `{ source, recent_topics: [{ id, topic, prompt_count, updated_at }] }`
- **Purpose**: Let the client pick the right topic (semantic match) instead of creating a duplicate

### get_conversation_status(topic)
- **When**: Existing topic found, need to see what's already stored
- **Returns**: `{ exists, conversation_id, topic, last_prompt_index, last_prompts: [{ index, content }] }`
- **Purpose**: Client knows exactly where to pick up — skip already-stored messages

### log_conversation(topic, messages, source, model_name?)
- **When**: After checks (or directly for new topic)
- **Returns**: `{ conversation_id, topic, last_prompt_index, recent_topics }`
- **Purpose**: `last_prompt_index` enables the fast path (Flow B) on repeat logs

---

## Design Principles

- **Source filtering**: `check_topics` only returns topics from the same provider — prevents cross-provider confusion
- **Semantic matching by LLM**: The client LLM matches "mcp web features" to "mcp webapp features" — this is what LLMs are good at
- **Server returns context for future calls**: Every `log_conversation` response includes `last_prompt_index` so the client can skip checks next time
- **Worst case is 3 calls, best case is 1**: The 3-call flow only happens once per session per topic

---

## ASCII Reference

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