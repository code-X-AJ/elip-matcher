import JobCard, { safeHref } from "./JobCard.jsx";
import QuerySummary from "./QuerySummary.jsx";
import { ArrowUpRight, Warn } from "./icons.jsx";

function ExtraRow({ job, rank }) {
  return (
    <li>
      <a
        href={safeHref(job.url)}
        target="_blank"
        rel="noopener noreferrer"
        className="flex items-center gap-4 px-5 py-4 transition hover:bg-paper"
      >
        <span className="w-6 font-serif text-sm text-muted">{rank}</span>
        <span className="min-w-0 flex-1">
          <span className="block truncate font-serif text-[16px] text-ink">
            {job.title}
          </span>
          <span className="block truncate text-sm text-muted">
            <span className="capitalize">{job.company}</span>
            {job.location ? ` · ${job.location}` : ""}
          </span>
        </span>
        {job.similarity != null && (
          <span className="hidden text-xs text-muted sm:block">
            similarity {job.similarity.toFixed(2)}
          </span>
        )}
        <ArrowUpRight className="shrink-0 text-muted" />
      </a>
    </li>
  );
}

export default function Results({ profile, result, onReset }) {
  const matches = result.matches ?? [];
  const extras = result.extras ?? [];
  const isEmpty = result.mode === "empty" || matches.length === 0;

  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-5 pb-20 pt-12">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.14em] text-accent">
            Your matches
          </p>
          <h1 className="mt-2 font-serif text-[34px] leading-tight tracking-tight">
            {isEmpty ? "No matches found" : "Top 5 for you"}
          </h1>
        </div>
        <button
          type="button"
          onClick={onReset}
          className="rounded-full border border-line bg-card px-5 py-2.5 text-sm transition hover:border-accent"
        >
          New search
        </button>
      </div>

      <QuerySummary profile={profile} />

      {!isEmpty && result.mode === "llm" && (
        <p className="mt-6 text-sm text-muted">
          Looked at the {result.candidates_considered} closest postings after
          your filters, then had an AI read and rank them.
          
          {result.tokens != null && (
            <p className="mt-1 text-xs text-muted">
              Pipeline: {result.pipeline} · {result.tokens.toLocaleString()}{" "}
              tokens for this search
              {result.tokens === 0 ? " (served from cache)" : ""}
            </p>
          )}
          
        </p>
      )}

      {result.mode === "fallback" && (
        <div
          role="note"
          className="mt-6 flex gap-2.5 rounded-lg bg-warn-soft px-4 py-3 text-sm text-warn"
        >
          <Warn className="mt-0.5 shrink-0" />
          <span>
            AI ranking is unavailable right now. These are the closest postings
            by text similarity, without scores or explanations.
          </span>
        </div>
      )}

      {isEmpty ? (
        <div className="mt-10 rounded-2xl border border-line bg-card p-8 text-center">
          <p className="font-serif text-xl">
            Nothing in the dataset fits those filters.
          </p>
          <p className="mt-2 text-sm text-muted">
            Try a broader location, or remove a word you asked me to leave out.
          </p>
        </div>
      ) : (
        <div className="mt-8 space-y-5">
          {matches.map((job, i) => (
            <JobCard key={job.job_id} job={job} rank={i + 1} />
          ))}
        </div>
      )}

      {extras.length > 0 && (
        <section className="mt-14">
          <h2 className="font-serif text-2xl">More to consider</h2>
          <p className="mt-1 text-sm text-muted">
            {result.mode === "llm"
              ? "Ranked just below your top five. These have no AI explanation."
              : "The next-closest postings by text similarity."}
          </p>
          <ul className="mt-4 divide-y divide-line overflow-hidden rounded-2xl border border-line bg-card">
            {extras.map((job, i) => (
              <ExtraRow
                key={job.job_id}
                job={job}
                rank={matches.length + i + 1}
              />
            ))}
          </ul>
        </section>
      )}

      <p className="mt-14 border-t border-line pt-6 text-xs leading-relaxed text-muted">
        Prototype built on a small sample of public job postings. The AI ranking
        has not been benchmarked against plain embedding search, and job levels
        are estimated from titles.
      </p>
    </main>
  );
}
