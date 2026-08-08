import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "StudyPlan AI — RAG-Powered Study Planner",
  description: "Upload your syllabus or notes, and get a personalised AI-generated study plan backed by semantic search.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
