import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Chat UI",
  description: "Frontend chat client for FastAPI backend",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
