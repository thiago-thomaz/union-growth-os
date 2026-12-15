import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "UNION GROWTH OS — Plataforma Executiva de Crescimento B2B",
  description:
    "Workspace executivo multi-tenant para receita comercial, marketing, SEO e governança de agentes autônomos.",
};

const THEME_INIT_SCRIPT = `(() => {
  try {
    var m = localStorage.getItem("ug_theme_mode");
    var root = document.documentElement;
    if (m === "light") {
      root.classList.remove("dark");
      root.classList.add("light");
    } else {
      root.classList.remove("light");
      root.classList.add("dark");
    }
  } catch (e) {}
})();`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="pt-BR" className="dark" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="min-h-screen ug-bg text-[var(--ug-text-primary)] antialiased">
        {children}
      </body>
    </html>
  );
}
