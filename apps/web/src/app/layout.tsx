import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = { title: "StoryLoom — Your creative world", description: "A thoughtful workspace for writing, shaping, and publishing books." };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
