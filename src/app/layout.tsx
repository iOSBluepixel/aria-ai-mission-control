import type { Metadata } from "next";
import "./globals.css";
import { Toaster } from "@/components/ui/toaster";

export const metadata: Metadata = {
  title: "YOUR LAPTOP IS A TEAM — Local AI Mission Control",
  description: "A cinematic AI Mission Control system. Your laptop is now an AI-native organization.",
  keywords: ["AI", "Mission Control", "Local AI", "Agent Swarm", "RAG", "Ollama"],
  authors: [{ name: "AI Mission Control" }],
  icons: {
    icon: "https://z-cdn.chatglm.cn/z-ai/static/logo.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body
        className="antialiased bg-background text-foreground"
        suppressHydrationWarning
      >
        {children}
        <Toaster />
      </body>
    </html>
  );
}
