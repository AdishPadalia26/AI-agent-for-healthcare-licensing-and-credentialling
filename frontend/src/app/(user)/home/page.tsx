import { ArrowRight, History, Upload } from "lucide-react";
import Link from "next/link";
import HeroStage from "@/components/landing/hero-stage";
import { PAGE_CLASS } from "@/components/ui";
import { cn } from "@/lib/cn";

const ACTIONS = [
  {
    href: "/upload",
    title: "Upload CV",
    text: "Submit a provider document and a fillable form. You confirm anything the system is unsure about.",
    icon: Upload,
    featured: true,
  },
  {
    href: "/history",
    title: "Form History",
    text: "See your forms, track application status, and download completed PDFs.",
    icon: History,
    featured: false,
  },
];

export default function HomePage() {
  return (
    <main className={PAGE_CLASS}>
      <HeroStage className="lg:min-h-[440px]">
        <div className="relative max-w-[560px] px-6 py-10 sm:px-10 lg:py-16">
          <h1 className="text-[clamp(2rem,1.7rem+1.4vw,3rem)] text-primary">Application Portal</h1>
          <p className="mt-2 text-lg text-muted">Choose an option below to get started with your submission.</p>
        </div>
      </HeroStage>
      <ul className="mt-4 grid gap-4 md:grid-cols-2">
        {ACTIONS.map(({ href, title, text, icon: Icon, featured }) => (
          <li key={href}>
            <Link
              href={href}
              className={cn(
                "group flex h-full min-h-44 flex-col justify-between rounded-lg p-6 shadow-card transition-colors duration-150",
                featured ? "bg-primary text-primary-fg hover:bg-primary-hover" : "bg-surface hover:bg-surface-2",
              )}
            >
              <span className="flex items-start justify-between">
                <Icon aria-hidden="true" />
                <ArrowRight className="transition-transform duration-150 group-hover:translate-x-1" aria-hidden="true" />
              </span>
              <span>
                <span className="block text-xl font-semibold">{title}</span>
                <span className={cn("mt-1 block max-w-[52ch] text-sm", !featured && "text-muted")}>{text}</span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </main>
  );
}
