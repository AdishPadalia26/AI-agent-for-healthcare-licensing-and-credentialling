"use client";

import type { ReactNode } from "react";
import dynamic from "next/dynamic";
import Image from "next/image";
import { cn } from "@/lib/cn";

const HelixScene = dynamic(() => import("./helix-scene"), { ssr: false });

export default function HeroStage({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <section className={cn("relative isolate overflow-hidden rounded-lg bg-surface shadow-card", className)}>
      <Image
        src="/images/doctor.jpg"
        alt="A doctor in a white coat holding a stethoscope"
        fill
        priority
        sizes="(max-width: 1400px) 100vw, 1400px"
        className="hero-photo -z-20 object-cover object-[72%_35%]"
      />
      <div aria-hidden="true" className="hero-scrim absolute inset-0 -z-10" />
      <HelixScene className="absolute inset-0 -z-10 [&>canvas]:block" />
      {children}
      <a
        data-credits
        href="https://commons.wikimedia.org/wiki/File:The_Stethoscope,_Peru.jpg"
        target="_blank"
        rel="noreferrer"
        className="absolute right-3 bottom-2 rounded-full bg-surface px-2 py-0.5 text-xs text-muted underline-offset-2 hover:underline"
      >
        Photo: Alex Proimos, CC BY 2.0
      </a>
    </section>
  );
}
