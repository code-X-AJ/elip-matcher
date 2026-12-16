import { useCallback, useRef, useState } from "react";
import Chat from "./components/Chat.jsx";
import Searching from "./components/Searching.jsx";
import Results from "./components/Results.jsx";
import ErrorPanel from "./components/ErrorPanel.jsx";
import { ApiError, postMatch } from "./api.js";

export default function App() {
  const [screen, setScreen] = useState("chat"); // chat | searching | results | error
  const [chatKey, setChatKey] = useState(0);
  const [profile, setProfile] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const reqId = useRef(0);

  const search = useCallback(async (p) => {
    const id = ++reqId.current;
    setProfile(p);
    setError(null);
    setScreen("searching");
    const payload = {
      wants_text: p.wants_text,
      location: p.location,
      never_terms: p.never_terms,
      exclude_levels: p.exclude_levels,
    };
    try {
      const data = await postMatch(payload);
      if (id !== reqId.current) return; // user started over meanwhile
      setResult(data);
      setScreen("results");
    } catch (err) {
      if (id !== reqId.current) return;
      setError(err instanceof ApiError ? err : new ApiError("server", "Unexpected error."));
      setScreen("error");
    }
  }, []);

  const reset = useCallback(() => {
    reqId.current++;
    setResult(null);
    setError(null);
    setProfile(null);
    setChatKey((k) => k + 1);
    setScreen("chat");
  }, []);

  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-line">
        <div className="mx-auto flex max-w-3xl items-center justify-between px-5 py-4">
          <button onClick={reset} className="font-serif text-xl tracking-tight text-ink">
            Matcher
          </button>
          <span className="rounded-full border border-line px-2.5 py-0.5 text-[11px] uppercase tracking-wider text-muted">
            Prototype
          </span>
        </div>
      </header>

      {screen === "chat" && <Chat key={chatKey} onSubmit={search} onRestart={reset} />}
      {screen === "searching" && <Searching profile={profile} />}
      {screen === "results" && <Results profile={profile} result={result} onReset={reset} />}
      {screen === "error" && (
        <ErrorPanel error={error} onRetry={() => search(profile)} onReset={reset} />
      )}
    </div>
  );
}