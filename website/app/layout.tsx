import type { Metadata, Viewport } from "next";
import { Archivo } from "next/font/google";
import "lenis/dist/lenis.css";
import "../../brand/tokens.css";
import "./globals.css";

// Archivo with its width axis: condensed = idle, expanded = maxed out.
const archivo = Archivo({
  subsets: ["latin"],
  axes: ["wdth"],
  variable: "--font-archivo",
  display: "swap",
});

export const metadata: Metadata = {
  title: "maxio · Max out your machine",
  description:
    "maxio turns your trading rig into a private AI analyst. News digests, sentiment and chart reads, all on your own GPU.",
};

export const viewport: Viewport = {
  themeColor: "#0b1018",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={archivo.variable}>
      <body>{children}</body>
    </html>
  );
}
