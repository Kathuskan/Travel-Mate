import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Travel Mate Admin",
  description: "Data verification and moderation dashboard for Travel Mate Sri Lanka.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
