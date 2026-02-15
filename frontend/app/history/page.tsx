"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Divider,
  IconButton,
  List,
  ListItem,
  ListItemText,
  Stack,
  Typography,
} from "@mui/material";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import {
  SessionHistoryItem,
  UnauthorizedError,
  clearChatAuth,
  createNewSession,
  deleteSession,
  fetchSessionHistory,
  getStoredAccessToken,
  selectSession,
} from "@/lib/api";

export default function HistoryPage() {
  const router = useRouter();
  const [items, setItems] = useState<SessionHistoryItem[]>([]);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);

  const redirectToLogin = useCallback(() => {
    clearChatAuth();
    setItems([]);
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
      return;
    }

    const load = async () => {
      setError(null);
      try {
        const sessions = await fetchSessionHistory(accessToken);
        setItems(sessions);
      } catch (err) {
        if (err instanceof UnauthorizedError) {
          redirectToLogin();
          return;
        }
        setError(
          err instanceof Error ? err.message : "Failed to load session history",
        );
      }
    };

    void load();
  }, [accessToken, redirectToLogin]);

  return (
    <Box sx={{ minHeight: "100vh", p: { xs: 1.5, md: 3 }, display: "grid", placeItems: "center" }}>
      <Card
        sx={{
          width: "100%",
          maxWidth: 900,
          borderRadius: { xs: 2, md: 3 },
          boxShadow: "0 22px 50px rgba(15, 23, 42, 0.16)",
          overflow: "hidden",
        }}
      >
        <CardContent sx={{ p: 2.5 }}>
          <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1 }}>
            <Box>
              <Typography variant="h5" sx={{ fontWeight: 700 }}>
                Session History
              </Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 0.4 }}>
                Your chat sessions with first message and created time.
              </Typography>
            </Box>
            <Button
              variant="contained"
              onClick={async () => {
                if (!accessToken) return;
                try {
                  await createNewSession(accessToken);
                  router.push("/chat");
                } catch (err) {
                  if (err instanceof UnauthorizedError) {
                    redirectToLogin();
                    return;
                  }
                  setError(
                    err instanceof Error
                      ? err.message
                      : "Failed to create a new chat session",
                  );
                }
              }}
            >
              New Chat
            </Button>
          </Stack>
        </CardContent>

        <Divider />

        <Box sx={{ p: 2 }}>
          {error ? <Alert severity="error" sx={{ mb: 1.5 }}>{error}</Alert> : null}

          {items.length === 0 ? (
            <Typography variant="body2" color="text.secondary">
              No sessions yet.
            </Typography>
          ) : (
            <List sx={{ p: 0 }}>
              {items.map((session) => (
                <ListItem
                  key={session.session_id}
                  divider
                  secondaryAction={
                    <Stack direction="row" spacing={1} alignItems="center">
                      <Button
                        size="small"
                        variant={activeSessionId == session.session_id ? "contained" : "outlined"}
                        onClick={async () => {
                          if (!accessToken) return;
                          try {
                            await selectSession(accessToken, session.session_id);
                            setActiveSessionId(session.session_id);
                            router.push("/chat");
                          } catch (err) {
                            if (err instanceof UnauthorizedError) {
                              redirectToLogin();
                              return;
                            }
                            setError(
                              err instanceof Error
                                ? err.message
                                : "Failed to select session",
                            );
                          }
                        }}
                      >
                        Resume
                      </Button>
                      <IconButton
                        color="error"
                        onClick={async () => {
                          if (!accessToken) return;
                          try {
                            await deleteSession(accessToken, session.session_id);
                            setItems((prev) =>
                              prev.filter((item) => item.session_id !== session.session_id),
                            );
                            if (activeSessionId === session.session_id) {
                              setActiveSessionId(null);
                            }
                          } catch (err) {
                            if (err instanceof UnauthorizedError) {
                              redirectToLogin();
                              return;
                            }
                            setError(
                              err instanceof Error
                                ? err.message
                                : "Failed to delete session",
                            );
                          }
                        }}
                        aria-label="Delete session"
                      >
                        <DeleteOutlineIcon />
                      </IconButton>
                    </Stack>
                  }
                >
                  <ListItemText
                    primary={session.first_message ?? "No user message in this session"}
                    secondary={`Created: ${session.created_at ? new Date(session.created_at).toLocaleString() : "Unknown"}`}
                  />
                </ListItem>
              ))}
            </List>
          )}
        </Box>
      </Card>
    </Box>
  );
}
