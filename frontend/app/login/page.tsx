"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getStoredAccessToken, login, storeAccessToken } from "@/lib/api";
import "../chat/styles.css";

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [isLoggingIn, setIsLoggingIn] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (getStoredAccessToken()) {
      router.replace("/chat");
    }
  }, [router]);

  const handleLogin = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!username || !password || isLoggingIn) {
      return;
    }

    setIsLoggingIn(true);
    setError(null);

    try {
      const token = await login(username, password);
      storeAccessToken(token);
      router.replace("/chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setIsLoggingIn(false);
    }
  };

  return (
    <main className="chat-page">
      <section className="auth-panel">
        <h1>Chat Login</h1>
        <p>Sign in to access chat sessions.</p>
        <form className="auth-form" onSubmit={handleLogin}>
          <input
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            placeholder="Username"
            autoComplete="username"
            aria-label="Username"
            disabled={isLoggingIn}
          />
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Password"
            autoComplete="current-password"
            aria-label="Password"
            disabled={isLoggingIn}
          />
          <button type="submit" disabled={isLoggingIn || !username || !password}>
            {isLoggingIn ? "Signing in..." : "Sign in"}
          </button>
        </form>
        {error ? <p className="error">{error}</p> : null}
      </section>
    </main>
  );
}
