import Database from "better-sqlite3";
import path from "path";

const DB_PATH = path.join(process.cwd(), "..", "prompts.db");

export interface Prompt {
  id: number;
  conversation_id: number;
  content: string;
  prompt_index: number;
  model_name: string | null;
  timestamp: string;
}

export interface Conversation {
  id: number;
  topic: string;
  source: string | null;
  created_at: string;
  updated_at: string;
}

export interface PromptWithTopic extends Prompt {
  topic: string;
  source: string | null;
  model_name: string | null;
}

export interface ConversationWithPrompts extends Conversation {
  prompts: Prompt[];
}

export interface DateGroup {
  date: string;
  conversations: ConversationWithPrompts[];
}

function getDb(readonly = true) {
  return new Database(DB_PATH, { readonly });
}

export function getPromptsByDate(): DateGroup[] {
  const db = getDb();

  const conversations = db
    .prepare(
      `SELECT id, topic, source, created_at, updated_at
       FROM conversations
       ORDER BY updated_at DESC`
    )
    .all() as Conversation[];

  const promptStmt = db.prepare(
    `SELECT id, conversation_id, content, prompt_index, model_name, timestamp
     FROM prompts
     WHERE conversation_id = ?
     ORDER BY prompt_index ASC`
  );

  const dateMap = new Map<string, ConversationWithPrompts[]>();

  for (const conv of conversations) {
    const prompts = promptStmt.all(conv.id) as Prompt[];
    const date = conv.updated_at.split(" ")[0];

    if (!dateMap.has(date)) {
      dateMap.set(date, []);
    }
    dateMap.get(date)!.push({ ...conv, prompts });
  }

  db.close();

  return Array.from(dateMap.entries())
    .sort((a, b) => b[0].localeCompare(a[0]))
    .map(([date, conversations]) => ({ date, conversations }));
}

export function getPromptsByTopic(): ConversationWithPrompts[] {
  const db = getDb();

  const conversations = db
    .prepare(
      `SELECT id, topic, source, created_at, updated_at
       FROM conversations
       ORDER BY topic ASC, updated_at DESC`
    )
    .all() as Conversation[];

  const promptStmt = db.prepare(
    `SELECT id, conversation_id, content, prompt_index, model_name, timestamp
     FROM prompts
     WHERE conversation_id = ?
     ORDER BY prompt_index ASC`
  );

  const result = conversations.map((conv) => ({
    ...conv,
    prompts: promptStmt.all(conv.id) as Prompt[],
  }));

  db.close();
  return result;
}

export interface SourceGroup {
  source: string;
  conversations: ConversationWithPrompts[];
}

export function getPromptsBySource(): SourceGroup[] {
  const db = getDb();

  const conversations = db
    .prepare(
      `SELECT id, topic, source, created_at, updated_at
       FROM conversations
       ORDER BY source ASC, updated_at DESC`
    )
    .all() as Conversation[];

  const promptStmt = db.prepare(
    `SELECT id, conversation_id, content, prompt_index, model_name, timestamp
     FROM prompts
     WHERE conversation_id = ?
     ORDER BY prompt_index ASC`
  );

  const sourceMap = new Map<string, ConversationWithPrompts[]>();

  for (const conv of conversations) {
    const prompts = promptStmt.all(conv.id) as Prompt[];
    const source = conv.source || "unknown";

    if (!sourceMap.has(source)) {
      sourceMap.set(source, []);
    }
    sourceMap.get(source)!.push({ ...conv, prompts });
  }

  db.close();

  return Array.from(sourceMap.entries())
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([source, conversations]) => ({ source, conversations }));
}

export function deleteConversation(conversationId: number): void {
  const db = getDb(false);
  db.prepare("DELETE FROM prompts WHERE conversation_id = ?").run(conversationId);
  db.prepare("DELETE FROM conversations WHERE id = ?").run(conversationId);
  db.close();
}

export function deletePrompt(promptId: number): void {
  const db = getDb(false);
  const prompt = db
    .prepare("SELECT conversation_id FROM prompts WHERE id = ?")
    .get(promptId) as { conversation_id: number } | undefined;

  db.prepare("DELETE FROM prompts WHERE id = ?").run(promptId);

  if (prompt) {
    const remaining = db
      .prepare("SELECT COUNT(*) as count FROM prompts WHERE conversation_id = ?")
      .get(prompt.conversation_id) as { count: number };

    if (remaining.count === 0) {
      db.prepare("DELETE FROM conversations WHERE id = ?").run(prompt.conversation_id);
    }
  }

  db.close();
}

export function searchPrompts(query: string): PromptWithTopic[] {
  const db = getDb();

  const results = db
    .prepare(
      `SELECT p.id, p.conversation_id, p.content, p.prompt_index, p.model_name, p.timestamp,
              c.topic, c.source
       FROM prompts p
       JOIN conversations c ON c.id = p.conversation_id
       WHERE p.content LIKE ?
       ORDER BY p.timestamp DESC
       LIMIT 50`
    )
    .all(`%${query}%`) as PromptWithTopic[];

  db.close();
  return results;
}

export function getStats() {
  const db = getDb();

  const promptCount = db
    .prepare("SELECT COUNT(*) as count FROM prompts")
    .get() as { count: number };
  const convCount = db
    .prepare("SELECT COUNT(*) as count FROM conversations")
    .get() as { count: number };
  const sourceCount = db
    .prepare(
      "SELECT source, COUNT(*) as count FROM conversations GROUP BY source ORDER BY count DESC"
    )
    .all() as { source: string; count: number }[];

  db.close();

  return {
    totalPrompts: promptCount.count,
    totalConversations: convCount.count,
    sources: sourceCount,
  };
}
