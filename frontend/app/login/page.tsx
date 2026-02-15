"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Box, Button, Card, CardContent, Stack, TextField, Typography } from "@mui/material";
import { getStoredAccessToken, login, storeAccessToken } from "@/lib/api";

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
    <Box sx={{ minHeight: "100vh", display: "grid", placeItems: "center", p: 2 }}>
      <Card sx={{ width: "100%", maxWidth: 460, boxShadow: "0 18px 50px rgba(15, 23, 42, 0.15)" }}>
        <CardContent sx={{ p: 3 }}>
          <Stack spacing={2.5} component="form" onSubmit={handleLogin}>
            <Box>
              <Typography variant="h4" sx={{ fontWeight: 700 }}>
                Welcome Back
              </Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 0.75 }}>
                Sign in to continue to your chat workspace.
              </Typography>
            </Box>

            <TextField
              label="Username"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              autoComplete="username"
              disabled={isLoggingIn}
              fullWidth
            />
            <TextField
              type="password"
              label="Password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              disabled={isLoggingIn}
              fullWidth
            />

            <Button
              type="submit"
              variant="contained"
              size="large"
              disabled={isLoggingIn || !username || !password}
            >
              {isLoggingIn ? "Signing in..." : "Sign in"}
            </Button>

            {error ? (
              <Typography variant="body2" color="error">
                {error}
              </Typography>
            ) : null}
          </Stack>
        </CardContent>
      </Card>
    </Box>
  );
}
