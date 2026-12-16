import { useEffect, useState } from "react";
import QuerySummary from "./QuerySummary.jsx";

const STEPS = [
  "Applying your filters",
  "Finding the closest postings",
  "Reading the shortlist and ranking it",
];

export default function Searching({ profile }) {
  const [i, setI] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setI((n) => Math.min(n + 1, STEPS.length - 1)), 2500);
    return () => clearInterval(t);
  }, []);

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col items-center justify-center px-5 py-24 text-center">
      <div className="flex gap-1.5" aria-hidden="true">
        <span className="dot h-2 w-2 rounded-full bg-accent" />
        <span className="dot h-2 w-2 rounded-full bg-accent" />
        <span className="dot h-2 w-2 rounded-full bg-accent" />
      </div>
      <h1 className="mt-6 font-serif text-3xl text-ink">Looking for your matches</h1>
      <p role="status" aria-live="polite" className="mt-3 text-muted">{STEPS[i]}…</p>
      {profile && <QuerySummary profile={profile} center />}
    </main>
  );
}