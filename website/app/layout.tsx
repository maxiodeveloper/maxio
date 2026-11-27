import type { Metadata, Viewport } from "next";
import { Archivo } from "next/font/google";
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
    "maxio unlocks what your PC can do: private AI, a creative studio, a trading desk and on-chain tools on your own GPU, plus tokens when it sits idle.",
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
