import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { Toaster } from "@/components/ui/sonner";
import { cn } from "@/lib/utils";

const inter = Inter({ subsets: ["latin"], variable: "--font-sans" });

export const metadata: Metadata = {
  title: "Echo — Chat with everything you hear",
  description:
    "Drop in any audio, video, or YouTube link. Get structured notes with diagrams, action items, and timestamped answers to any question — in seconds.",
  openGraph: {
    title: "Echo — Chat with everything you hear",
    description: "Your second brain for meetings, lectures, and podcasts.",
    images: ["/og.png"],
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "Echo",
    description: "Chat with everything you hear.",
    images: ["/og.png"],
  },
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={cn("font-sans dark", inter.variable)}>
      <body className="bg-black text-white antialiased">
        {children}
        <Toaster richColors position="bottom-right" theme="dark" />
      </body>
    </html>
  );
}
