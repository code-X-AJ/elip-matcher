import { ArrowUpRight, Check, Warn } from "./icons.jsx";

const LEVEL = { internship: "Internship", entry: "Entry level", mid: "Mid level", senior: "Senior" };

export const safeHref = (u) => (/^https?:\/\//i.test(u || "") ? u : "#");

function Score({ value }) {
  const pct = Math.max(0, Math.min(10, value)) * 10;
  return (
    <div className="shrink-0 text-right" aria-label={`AI fit score ${value.toFixed(1)} out of 10`}>
      <p className="font-serif text-3xl leading-none text-accent">
        {value.toFixed(1)}
        <span className="text-sm text-muted">/10</span>
      </p>
      <div className="ml-auto mt-2 h-1 w-20 overflow-hidden rounded-full bg-accent-soft">
        <div className="h-full rounded-full bg-accent" style={{ width: `${pct}%` }} />
      </div>
      <p className="mt-1 text-[11px] uppercase tracking-wide text-muted">AI fit score</p>
    </div>
  );
}

export default function JobCard({ job, rank }) {
  const hasScore = typeof job.score === "number";
  const level = LEVEL[job.rough_level];
  return (
    <article
      className="rise rounded-2xl border border-line bg-card p-6 shadow-sm"
      style={{ animationDelay: `${(rank - 1) * 70}ms` }}
    >
      <div className="flex items-start justify-between gap-5">
        <div className="min-w-0">
          <p className="font-serif text-sm text-muted">{String(rank).padStart(2, "0")}</p>
          <h3 className="mt-1 font-serif text-xl leading-snug text-ink">{job.title}</h3>
          <p className="mt-1 text-sm text-muted">
            <span className="capitalize">{job.company}</span>
            {job.location ? ` · ${job.location}` : ""}
          </p>
          {level && (
            <span
              title="Estimated from the job title"
              className="mt-3 inline-block rounded-full bg-paper px-2.5 py-0.5 text-xs text-muted ring-1 ring-line"
            >
              {level} (est.)
            </span>
          )}
        </div>
        {hasScore && <Score value={job.score} />}
      </div>

      {job.reason && (
        <p className="mt-5 text-[15px] leading-relaxed text-ink">{job.reason}</p>
      )}

      {job.reason && job.quote_verified && job.quote && (
        <figure className="mt-4 border-l-2 border-accent pl-4">
          <blockquote className="font-serif text-[15px] italic leading-relaxed text-ink/90">
            “{job.quote}”
          </blockquote>
          <figcaption className="mt-1.5 flex items-center gap-1.5 text-xs text-accent">
            <Check /> Found in the posting
          </figcaption>
        </figure>
      )}

      {job.reason && !job.quote_verified && (
        <div
          role="note"
          className="mt-4 flex gap-2.5 rounded-lg bg-warn-soft px-4 py-3 text-sm leading-snug text-warn"
        >
          <Warn className="mt-0.5 shrink-0" />
          <span>
            Evidence not verified. The text the AI cited could not be found in this posting, so
            read the explanation above with caution.
          </span>
        </div>
      )}

      <a
        href={safeHref(job.url)}
        target="_blank"
        rel="noopener noreferrer"
        className="mt-5 inline-flex items-center gap-1.5 rounded-full bg-accent px-4 py-2 text-sm font-medium text-white transition hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
      >
        View posting &amp; apply <ArrowUpRight />
      </a>
    </article>
  );
}