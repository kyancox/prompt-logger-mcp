import { NextRequest } from "next/server";
import {
  getPromptsByDate,
  getPromptsByTopic,
  getPromptsBySource,
  searchPrompts,
  getStats,
  deleteConversation,
  deletePrompt,
} from "@/lib/db";

export async function DELETE(request: NextRequest) {
  try {
    const body = await request.json();
    const { type, id } = body as { type: string; id: number };

    if (type === "conversation") {
      deleteConversation(id);
    } else if (type === "prompt") {
      deletePrompt(id);
    } else {
      return Response.json({ error: "Invalid type" }, { status: 400 });
    }

    return Response.json({ success: true });
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Failed to delete";
    return Response.json({ error: message }, { status: 500 });
  }
}

export async function GET(request: NextRequest) {
  const { searchParams } = request.nextUrl;
  const view = searchParams.get("view") || "date";
  const query = searchParams.get("q");

  try {
    if (query) {
      const results = searchPrompts(query);
      return Response.json({ view: "search", results });
    }

    if (view === "topic") {
      const conversations = getPromptsByTopic();
      return Response.json({ view: "topic", conversations });
    }

    if (view === "source") {
      const sourceGroups = getPromptsBySource();
      return Response.json({ view: "source", sourceGroups });
    }

    const dateGroups = getPromptsByDate();
    const stats = getStats();
    return Response.json({ view: "date", dateGroups, stats });
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Failed to read database";
    return Response.json({ error: message }, { status: 500 });
  }
}
