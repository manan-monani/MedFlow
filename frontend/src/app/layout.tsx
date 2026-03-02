import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "MedFlow — AI Clinical Intelligence Platform",
  description: "Multi-modal agentic clinical assistant powered by Google MedGemma, MedASR, CXR Foundation, and MedSigLIP. Transform clinical conversations into structured documentation, diagnoses, and guideline-verified care plans.",
  keywords: ["MedGemma", "clinical AI", "SOAP notes", "medical documentation", "HAI-DEF", "healthcare AI"],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet" />
      </head>
      <body style={{ fontFamily: "'Inter', sans-serif" }}>
        {children}
      </body>
    </html>
  );
}
