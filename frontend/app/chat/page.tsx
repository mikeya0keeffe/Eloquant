"use client";

import {
  FormEvent,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import {
  Alert,
  Box,
  Button,
  Card,
  Chip,
  CircularProgress,
  Divider,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import {
  ChatMessage,
  UnauthorizedError,
  clearChatAuth,
  ensureSessionIfNeeded,
  fetchMessages,
  getStoredAccessToken,
  sendMessage,
} from "@/lib/api";

export default function ChatPage() {
  const router = useRouter();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const extractFallbackOptions = (
    content: string,
    sources: { section_title: string }[],
  ): string[] => {
    const options: string[] = [];
    const seen = new Set<string>();

    for (const source of sources) {
      const title = source.section_title.trim();
      if (!title) {
        continue;
      }
      const key = title.toLowerCase();
      if (!seen.has(key)) {
        seen.add(key);
        options.push(title);
      }
      if (options.length >= 3) {
        break;
      }
    }

    const parenMatches = [...content.matchAll(/\(([^)]+)\)/g)];
    if (parenMatches.length > 0) {
      const last = parenMatches[parenMatches.length - 1][1];
      const parts = last
        .split(",")
        .map((part) => part.trim())
        .filter(Boolean)
        .slice(0, 5);
      for (const part of parts) {
        const key = part.toLowerCase();
        if (!seen.has(key)) {
          seen.add(key);
          options.push(part);
        }
      }
    }

    return options.slice(0, 5);
  };

  const isUnauthorizedError = (err: unknown): boolean => {
    if (err instanceof UnauthorizedError) {
      return true;
    }
    return err instanceof Error && err.message.includes("401");
  };

  const redirectToLogin = useCallback(() => {
    clearChatAuth();
    setMessages([]);
    setInput("");
    setError(null);
    setAccessToken(null);
    router.replace("/login");
  }, [router]);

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
        if (isUnauthorizedError(err)) {
          redirectToLogin();
          return;
        }
        setError(
          err instanceof Error ? err.message : "Failed to initialize chat",
        );
      }
    };

    void load();
  }, [accessToken, redirectToLogin]);

  useEffect(() => {
    listRef.current?.scrollTo({
      top: listRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, isLoading]);

  const handleLogout = () => {
    redirectToLogin();
  };

  const submitMessage = useCallback(
    async (rawMessage: string) => {
      const trimmed = rawMessage.trim();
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
        const { reply, sources, fallback_type } = await sendMessage(
          accessToken,
          trimmed,
        );
        setMessages((prev) => [
          ...prev,
          {
            role: "assistant",
            content: reply,
            created_at: new Date().toISOString(),
            sources,
            fallback_type,
          },
        ]);
      } catch (err) {
        if (isUnauthorizedError(err)) {
          redirectToLogin();
          return;
        }
        setError(err instanceof Error ? err.message : "Failed to send message");
      } finally {
        setIsLoading(false);
        requestAnimationFrame(() => inputRef.current?.focus());
      }
    },
    [accessToken, isLoading, redirectToLogin],
  );

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void submitMessage(input);
  };

  const hasMessages = useMemo(() => messages.length > 0, [messages]);

  return (
    <Box
      sx={{
        minHeight: "100vh",
        p: { xs: 1.5, md: 3 },
        display: "grid",
        placeItems: "center",
      }}
    >
      <Card
        sx={{
          width: "100%",
          maxWidth: 900,
          height: { xs: "calc(100vh - 24px)", md: "84vh" },
          display: "grid",
          gridTemplateRows: "auto auto 1fr auto",
          borderRadius: { xs: 2, md: 3 },
          boxShadow: "0 22px 50px rgba(15, 23, 42, 0.16)",
          overflow: "hidden",
        }}
      >
        <Stack
          direction="row"
          justifyContent="space-between"
          alignItems="center"
          sx={{ p: 2.5 }}
        >
          <Box>
            <Typography variant="h5" sx={{ fontWeight: 700 }}>
              Session Chat
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 0.4 }}>
              JWT-authenticated chat backed by your current session.
            </Typography>
          </Box>
          <Stack direction="row" spacing={1}>
            <Button
              color="secondary"
              variant="outlined"
              onClick={() => router.push("/history")}
            >
              History
            </Button>
            <Button color="secondary" variant="outlined" onClick={handleLogout}>
              Log out
            </Button>
          </Stack>
        </Stack>

        <Divider />

        <Stack
          ref={listRef}
          spacing={1.5}
          sx={{
            p: 2,
            overflowY: "auto",
            background:
              "linear-gradient(180deg, rgba(255,255,255,0.95) 0%, rgba(244,247,250,0.95) 100%)",
          }}
          role="log"
          aria-live="polite"
        >
          {!hasMessages ? (
            <Paper
              elevation={0}
              sx={{ p: 2, border: "1px dashed", borderColor: "divider" }}
            >
              <Typography variant="body2" color="text.secondary">
                Start the conversation by sending a message.
              </Typography>
            </Paper>
          ) : null}

          {messages.map((message, idx) => {
            const assistant = message.role === "assistant";
            const sources = message.sources ?? [];
            const fallbackType = message.fallback_type;
            const fallbackOptions =
              assistant && fallbackType
                ? extractFallbackOptions(message.content, sources)
                : [];
            return (
              <Stack
                key={`${message.role}-${message.created_at ?? idx}-${idx}`}
                alignItems={assistant ? "flex-start" : "flex-end"}
              >
                <Chip
                  size="small"
                  label={assistant ? "Assistant" : "You"}
                  color={assistant ? "default" : "primary"}
                  sx={{ mb: 0.6 }}
                />
                <Paper
                  elevation={0}
                  sx={{
                    px: 1.6,
                    py: 1.25,
                    maxWidth: "80%",
                    border: "1px solid",
                    borderColor: assistant ? "divider" : "primary.light",
                    bgcolor: assistant ? "background.paper" : "primary.50",
                    whiteSpace: "pre-wrap",
                  }}
                >
                  <Typography variant="body1">{message.content}</Typography>
                  {assistant && fallbackType ? (
                    <Chip
                      size="small"
                      label="Couldn't find exact answer"
                      color="warning"
                      sx={{ mt: 1 }}
                    />
                  ) : null}
                  {assistant && sources.length > 0 ? (
                    <Stack spacing={0.5} sx={{ mt: 1.25 }}>
                      <Typography variant="caption" color="text.secondary">
                        Sources
                      </Typography>
                      {/* {sources.map((source, sourceIdx: number) => (
                        <Typography
                          key={`${source.source_file}-${source.section_title}-${sourceIdx}`}
                          variant="caption"
                          color="text.secondary"
                        >
                          {`${source.section_title} (${source.source_file}) score=${source.score.toFixed(2)}`}
                        </Typography>
                      ))} */}
                    </Stack>
                  ) : null}
                  {assistant && fallbackOptions.length > 0 ? (
                    <Stack direction="row" spacing={1} flexWrap="wrap" sx={{ mt: 1.25 }}>
                      {fallbackOptions.map((option, optionIdx) => (
                        <Button
                          key={`${option}-${optionIdx}`}
                          size="small"
                          variant="outlined"
                          disabled={isLoading}
                          onClick={() => void submitMessage(option)}
                          sx={{ textTransform: "none" }}
                        >
                          {option}
                        </Button>
                      ))}
                    </Stack>
                  ) : null}
                </Paper>
              </Stack>
            );
          })}

          {isLoading ? (
            <Stack
              direction="row"
              spacing={1}
              alignItems="center"
              sx={{ px: 0.5 }}
            >
              <CircularProgress size={18} />
              <Typography variant="body2" color="text.secondary">
                Assistant is typing...
              </Typography>
            </Stack>
          ) : null}
        </Stack>

        <Box
          component="form"
          onSubmit={handleSubmit}
          sx={{ p: 2, borderTop: "1px solid", borderColor: "divider" }}
        >
          <Stack direction="row" spacing={1.2} alignItems="center">
            <TextField
              inputRef={inputRef}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Write a message"
              fullWidth
              size="small"
              autoFocus
            />
            <Button
              type="submit"
              variant="contained"
              disabled={isLoading || !input.trim()}
              sx={{ minWidth: 120 }}
              onMouseDown={(event) => event.preventDefault()}
            >
              {isLoading ? "Sending..." : "Send"}
            </Button>
          </Stack>
          {error ? (
            <Alert severity="error" sx={{ mt: 1.25 }}>
              {error}
            </Alert>
          ) : null}
        </Box>
      </Card>
    </Box>
  );
}
