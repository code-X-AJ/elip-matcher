export default function QuerySummary({ profile, center = false }) {
  const chips = [profile.locationLabel, ...profile.never_terms.map((t) => `No ${t}`)];
  return (
    <div className={`mt-6 max-w-xl ${center ? "mx-auto text-center" : ""}`}>
      <p className="font-serif text-[17px] italic text-ink/80">“{profile.wants_text}”</p>
      <div className={`mt-3 flex flex-wrap gap-2 ${center ? "justify-center" : ""}`}>
        {chips.map((c) => (
          <span key={c} className="rounded-full border border-line bg-card px-3 py-1 text-xs text-muted">
            {c}
          </span>
        ))}
      </div>
    </div>
  );
}