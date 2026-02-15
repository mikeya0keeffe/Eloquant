"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ChatMessage,
  clearChatAuth,
  ensureSessionIfNeeded,
  fetchMessages,
  getStoredAccessToken,
  sendMessage,
} from "@/lib/api";
import "./styles.css";

export default function ChatPage() {
  const router = useRouter();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const token = getStoredAccessToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    setAccessToken(token);
  }, [router]);

  useEffect(() => {
    if (!accessToken) {
      setMessages([]);
      return;
    }

    const load = async () => {
      setError(null);
      try {
        await ensureSessionIfNeeded(accessToken);
        const existingMessages = await fetchMessages(accessToken);
        setMessages(existingMessages);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to initialize chat");
      }
    };

    void load();
  }, [accessToken]);

  const handleLogout = () => {
    clearChatAuth();
    setMessages([]);
    setInput("");
    setError(null);
    setAccessToken(null);
    router.replace("/login");
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isLoading || !accessToken) {
      return;
    }

    setIsLoading(true);
    setError(null);
    setInput("");

    setMessages((prev) => [
      ...prev,
      { role: "user", content: trimmed, created_at: new Date().toISOString() },
    ]);

    try {
      const reply = await sendMessage(accessToken, trimmed);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: reply, created_at: new Date().toISOString() },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <main className="chat-page">
      <section className="chat-panel">
        <header className="chat-header">
          <div>
            <h1>Chat</h1>
            <p>Messages are persisted in your backend session.</p>
          </div>
          <button type="button" className="secondary-button" onClick={handleLogout}>
            Log out
          </button>
        </header>

        <div className="messages" role="log" aria-live="polite">
          {messages.length === 0 ? (
            <p className="placeholder">Start the conversation by sending a message.</p>
          ) : (
            messages.map((message, idx) => (
              <article
                key={`${message.role}-${message.created_at ?? idx}-${idx}`}
                className={`message ${message.role}`}
              >
                <p className="role">{message.role === "assistant" ? "Assistant" : "You"}</p>
                <p className="content">{message.content}</p>
              </article>
            ))
          )}
          {isLoading ? <p className="status">Assistant is typing...</p> : null}
        </div>

        <form className="composer" onSubmit={handleSubmit}>
          <input
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Write a message"
            disabled={isLoading}
            aria-label="Message"
          />
          <button type="submit" disabled={isLoading || !input.trim()}>
            {isLoading ? "Sending..." : "Send"}
          </button>
        </form>

        {error ? <p className="error">{error}</p> : null}
      </section>
    </main>
  );
}
