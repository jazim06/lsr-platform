import type { Metadata, Viewport } from "next";
import { Geist, Source_Serif_4 } from "next/font/google";
import { Providers } from "@/components/providers";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const reportSerif = Source_Serif_4({ variable: "--font-report-serif", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "LSR Platform — Legal Scrutiny Workspace", template: "%s · LSR Platform" },
  description:
    "Prototype workspace for advocates preparing property Legal Scrutiny Reports for banks: case intake, document processing, AI-assisted scrutiny review, queries and report finalization.",
  robots: { index: false, follow: false },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f4f7fb" },
    { media: "(prefers-color-scheme: dark)", color: "#0a1524" },
  ],
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en-IN" suppressHydrationWarning className={`${geistSans.variable} ${reportSerif.variable} antialiased`}>
      <body className="min-h-dvh">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
