const COPY = {
  busy: ["Another search is running", "The matcher handles one search at a time. Give it a moment, then try again."],
  network: ["Can’t reach the matcher", "Check that the backend is running and that VITE_API_URL points to it."],
  timeout: ["That took too long", "The search didn’t finish in time. Try again in a minute."],
  invalid: ["That request wasn’t accepted", "Try rewording what you’re looking for, then search again."],
  server: ["Something went wrong", "The matcher hit an error. Try again, or start over."],
};

export default function ErrorPanel({ error, onRetry, onReset }) {
  const [title, body] = COPY[error?.kind] ?? COPY.server;
  return (
    <main className="mx-auto flex w-full max-w-xl flex-1 flex-col items-center justify-center px-5 py-24 text-center">
      <h1 className="font-serif text-3xl">{title}</h1>
      <p className="mt-3 text-muted">{body}</p>
      <div className="mt-8 flex flex-wrap justify-center gap-3">
        <button
          type="button"
          onClick={onRetry}
          className="rounded-full bg-accent px-5 py-2.5 text-sm font-medium text-white transition hover:opacity-90"
        >
          Try again
        </button>
        <button
          type="button"
          onClick={onReset}
          className="rounded-full border border-line bg-card px-5 py-2.5 text-sm transition hover:border-accent"
        >
          Edit my answers
        </button>
      </div>
    </main>
  );
}