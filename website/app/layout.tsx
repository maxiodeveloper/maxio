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

const SITE = "https://maxio.services";
const TITLE = "maxio · Max out your machine";
const DESCRIPTION =
  "maxio unlocks what your PC can do: private AI, a creative studio, a trading desk and a wallet guard, all on your own GPU. Nothing is sent to a cloud.";
// What chat apps and social sites show when someone pastes a maxio link (Open Graph and Twitter cards).
// The picture is website/public/og.jpg, 1200 x 630.
const PREVIEW = { url: "/og.jpg", width: 1200, height: 630, alt: "maxio: private AI that lives on your desktop and runs on your own GPU" };

export const metadata: Metadata = {
  metadataBase: new URL(SITE),
  title: TITLE,
  description: DESCRIPTION,
  alternates: { canonical: "/" },
  openGraph: {
    type: "website",
    url: "/",
    siteName: "maxio",
    title: TITLE,
    description: "Private AI that lives on your desktop and runs on your own GPU. Chat, chart reading, transcripts, pictures, video upscaling and a wallet guard. No cloud.",
    locale: "en_US",
    images: [PREVIEW],
  },
  twitter: {
    card: "summary_large_image",
    site: "@maxioservices",
    title: TITLE,
    description: "Private AI that lives on your desktop and runs on your own GPU. No cloud.",
    images: [PREVIEW],
  },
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
