import type { Metadata } from "next";
import Link from "next/link";
import "maplibre-gl/dist/maplibre-gl.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "EUDR Compliance Checker",
  description: "Screen supplier farm plots against public deforestation data for EUDR due diligence.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="topbar">
          <Link href="/" className="brand">
            <span className="brand-mark" aria-hidden>
              ◩
            </span>
            EUDR Compliance Checker
          </Link>
          <nav>
            <a href="https://environment.ec.europa.eu/topics/forests/deforestation_en" target="_blank" rel="noreferrer">
              About EUDR
            </a>
            <a href="https://github.com/moacirnascimento439/eudr-compliance-checker" target="_blank" rel="noreferrer">
              GitHub
            </a>
          </nav>
        </header>
        <main className="container">{children}</main>
        <footer className="footer">
          Screening tool for portfolio purposes. Not legal advice. Results depend on the deforestation datasets loaded.
        </footer>
      </body>
    </html>
  );
}
