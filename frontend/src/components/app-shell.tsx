"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { signOut, useSession } from "next-auth/react";
import { LogOut, Moon, Sun } from "lucide-react";
import { api, type Me } from "@/lib/api";
import { cn } from "@/lib/cn";

const LINKS = [
  { href: "/home", label: "Home" },
  { href: "/upload", label: "Upload" },
  { href: "/history", label: "History" },
];
const ADMIN_LINK = { href: "/admin", label: "Admin" };

function saveTheme(value: string) {
  try {
    localStorage.setItem("formai-theme", value);
  } catch {
    // The preference simply lasts for this page view.
  }
}

function UserMenu() {
  const { data: session } = useSession();
  const [open, setOpen] = useState(false);
  const [dark, setDark] = useState(false);
  const container = useRef<HTMLDivElement>(null);
  const name = session?.user?.name ?? session?.user?.email ?? "Account";

  useEffect(() => setDark(document.documentElement.getAttribute("data-theme") === "dark"), []);

  useEffect(() => {
    if (!open) return;
    const closeOutside = (event: MouseEvent) => {
      if (!container.current?.contains(event.target as Node)) setOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", closeOutside);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("mousedown", closeOutside);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open]);

  function toggleTheme() {
    const next = !dark;
    document.documentElement.toggleAttribute("data-theme", false);
    if (next) document.documentElement.setAttribute("data-theme", "dark");
    saveTheme(next ? "dark" : "light");
    setDark(next);
  }

  return (
    <div ref={container} className="relative ml-auto">
      <button
        aria-label="User menu"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        className="flex min-h-10 items-center gap-2 rounded-full bg-surface-2 py-1 pr-3 pl-1 text-sm hover:bg-border"
      >
        <span aria-hidden="true" className="grid size-8 shrink-0 place-items-center rounded-full bg-primary text-xs font-semibold text-primary-fg">
          {name.charAt(0).toUpperCase()}
        </span>
        <span className="hidden max-w-40 truncate sm:inline">{name}</span>
      </button>
      {open && (
        <div className="absolute top-full right-0 z-30 mt-2 w-56 rounded-md border border-border bg-surface p-1 shadow-float">
          <p className="truncate px-3 py-2 text-sm text-muted">{session?.user?.email}</p>
          <button onClick={toggleTheme} className="flex min-h-10 w-full items-center gap-2 rounded-sm px-3 text-sm hover:bg-surface-2">
            {dark ? <Sun size={16} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}
            {dark ? "Light mode" : "Dark mode"}
          </button>
          <button
            onClick={() => signOut({ callbackUrl: "/" })}
            className="flex min-h-10 w-full items-center gap-2 rounded-sm px-3 text-sm text-danger hover:bg-danger-wash"
          >
            <LogOut size={16} aria-hidden="true" />
            Logout
          </button>
        </div>
      )}
    </div>
  );
}

function TopNav() {
  const pathname = usePathname();
  const [isAdmin, setIsAdmin] = useState(false);

  useEffect(() => {
    api<Me>("me")
      .then((me) => setIsAdmin(me.is_admin))
      .catch(() => setIsAdmin(false));
  }, []);

  const links = isAdmin ? [...LINKS, ADMIN_LINK] : LINKS;

  return (
    <div className="flex flex-wrap items-center gap-x-6 gap-y-2 rounded-lg bg-surface px-4 py-2.5 shadow-card">
      <Link href="/home" className="flex items-center gap-2 text-lg font-semibold">
        <span aria-hidden="true" className="grid size-8 place-items-center rounded-sm bg-primary text-sm font-bold text-primary-fg">
          F
        </span>
        FormAI
      </Link>
      <nav aria-label="Main" className="order-3 flex w-full gap-1.5 overflow-x-auto sm:order-none sm:w-auto">
        {links.map(({ href, label }) => {
          const current = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              aria-current={current ? "page" : undefined}
              className={cn(
                "inline-flex min-h-10 items-center rounded-full px-4 text-sm transition-colors duration-150",
                current ? "bg-primary font-medium text-primary-fg" : "bg-surface-2 text-foreground hover:bg-border",
              )}
            >
              {label}
            </Link>
          );
        })}
      </nav>
      <UserMenu />
    </div>
  );
}

export default function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const crumb = [...LINKS, ADMIN_LINK].find((link) => link.href === pathname)?.label ?? "FormAI";
  return (
    <div className="min-h-screen">
      <header className="mx-auto w-full max-w-[1400px] px-3 pt-3 sm:px-5">
        <TopNav />
        <div className="mt-2 flex min-h-10 flex-wrap items-center justify-between gap-x-4 gap-y-1">
          <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-2 text-sm">
            <span className="text-muted">FormAI</span>
            <span aria-hidden="true" className="text-muted">/</span>
            <span className="font-medium">{crumb}</span>
            <span id="topbar-crumb" className="min-w-0 truncate text-muted" />
          </nav>
          <div id="topbar-actions" className="flex flex-wrap items-center gap-2" />
        </div>
      </header>
      {children}
    </div>
  );
}
