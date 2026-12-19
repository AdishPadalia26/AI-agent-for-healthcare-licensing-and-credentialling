import Link from "next/link";
import { FileSearch, GitCompareArrows, Send, UserCheck, type LucideIcon } from "lucide-react";
import HeroStage from "@/components/landing/hero-stage";
import { ButtonLink, LINK_CLASS, StatePill, type StateTone } from "@/components/ui";

const STEPS: { name: string; text: string; icon: LucideIcon }[] = [
  { name: "Read", text: "Text and identifiers are extracted from the provider's CV or scanned document.", icon: FileSearch },
  { name: "Match", text: "Each form field is matched to provider data using rules, past corrections, and AI.", icon: GitCompareArrows },
  { name: "Confirm", text: "Values the system is unsure about wait for a person. Nothing uncertain is filled silently.", icon: UserCheck },
  { name: "Submit", text: "Download the completed PDF or send it to an administrator for approval.", icon: Send },
];

const SPECIMEN: { label: string; value: string; tone: StateTone; status: string }[] = [
  { label: "Name", value: "Jane Example, MD", tone: "auto", status: "Auto-filled" },
  { label: "NPI", value: "1234567890", tone: "review", status: "Needs review" },
];

export default function LandingPage() {
  return (
    <main className="mx-auto w-full max-w-[1400px] px-3 pb-10 sm:px-5">
      <div className="mt-3 flex items-center justify-between rounded-lg bg-surface px-5 py-3 shadow-card">
        <span className="text-xl font-semibold">FormAI</span>
        <Link href="/login" className={LINK_CLASS}>
          Login
        </Link>
      </div>

      <HeroStage className="mt-3 lg:min-h-[620px]">
        <div className="relative max-w-[640px] px-6 pt-12 pb-8 sm:px-10 lg:pt-20">
          <h1 className="text-[clamp(2.25rem,1.7rem+2.4vw,3.75rem)]">
            <span className="text-primary">Automate Healthcare Licensing</span> &amp; Credentialing in Minutes
          </h1>
          <p className="mt-4 max-w-[46ch] text-lg text-muted">
            No more repetitive data entry. Upload a provider document and a fillable form, then confirm only the
            values that need a person.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <ButtonLink href="/signup">Sign Up</ButtonLink>
            <ButtonLink href="/login" variant="secondary">
              Login
            </ButtonLink>
          </div>
        </div>

        <figure className="relative px-6 pb-12 sm:px-10 lg:absolute lg:right-8 lg:bottom-10 lg:w-[300px] lg:p-0">
          <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1">
            {SPECIMEN.map((row, index) => (
              <div key={row.label} className="float-card min-w-0 rounded-lg bg-surface p-4 shadow-float" style={{ animationDelay: `${index * -2.4}s` }}>
                <dt className="text-sm text-muted">{row.label}</dt>
                <dd className="mt-0.5 mb-2 font-semibold break-words tabular-nums">{row.value}</dd>
                <StatePill tone={row.tone}>{row.status}</StatePill>
              </div>
            ))}
          </dl>
          <figcaption className="sr-only">Illustration of a reviewed record</figcaption>
        </figure>
      </HeroStage>

      <section aria-labelledby="how" className="mt-8">
        <h2 id="how" className="text-2xl">
          How a file moves
        </h2>
        <ol className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map(({ name, text, icon: Icon }, index) => (
            <li key={name} className="flex flex-col rounded-lg bg-surface p-5 shadow-card">
              <span className="flex items-center justify-between">
                <span className="grid size-10 place-items-center rounded-md bg-surface-2 text-primary">
                  <Icon size={20} aria-hidden="true" />
                </span>
                <span className="text-sm tabular-nums text-muted">{index + 1}</span>
              </span>
              <h3 className="mt-4 text-lg">{name}</h3>
              <p className="mt-1 text-sm text-muted">{text}</p>
            </li>
          ))}
        </ol>
        <ButtonLink href="/signup" className="mt-6">
          Sign Up
        </ButtonLink>
      </section>
    </main>
  );
}
