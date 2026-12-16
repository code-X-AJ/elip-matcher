import { useEffect, useRef, useState } from "react";

const MAX_TAGS = 10;
const EXAMPLES = [
  "Applied machine learning or LLM engineering, shipping AI features to production",
  "Backend engineering on APIs and distributed systems, staying hands-on",
  "Platform or site reliability engineering, improving infrastructure and tooling",
];
const CITIES = [
  { label: "Anywhere in India", value: "India" },
  { label: "Bengaluru", value: "Bengaluru" },
  { label: "Hyderabad", value: "Hyderabad" },
  { label: "Pune", value: "Pune" },
  { label: "Mumbai", value: "Mumbai" },
  { label: "Chennai", value: "Chennai" },
  { label: "Delhi NCR", value: "Delhi NCR" },
  { label: "Remote", value: "Remote" },
];
const SUGGESTED_NEVER = ["sales", "on-call", "recruiter", "consulting"];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const normTag = (s) => s.trim().toLowerCase().slice(0, 40);

const primary =
  "rounded-full bg-accent px-5 py-2.5 text-sm font-medium text-white transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";
const secondary =
  "rounded-full border border-line bg-card px-5 py-2.5 text-sm text-ink transition hover:border-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";
const chip =
  "rounded-full border border-line bg-card px-3.5 py-1.5 text-sm text-ink transition hover:border-accent hover:bg-accent-soft";
const panel = "rise rounded-2xl border border-line bg-card p-4 shadow-sm";

function Assistant({ text }) {
  return (
    <div className="rise flex gap-3">
      <span className="mt-2.5 h-2 w-2 shrink-0 rounded-full bg-accent" aria-hidden="true" />
      <p className="font-serif text-[19px] leading-snug text-ink">{text}</p>
    </div>
  );
}

function User({ text }) {
  return (
    <div className="rise flex justify-end">
      <p className="max-w-[85%] rounded-2xl rounded-br-md bg-accent-soft px-4 py-2.5 text-[15px] text-ink">
        {text}
      </p>
    </div>
  );
}

function Typing() {
  return (
    <div className="flex items-center gap-1.5 pl-5" role="status" aria-label="Assistant is typing">
      <span className="dot h-1.5 w-1.5 rounded-full bg-muted" />
      <span className="dot h-1.5 w-1.5 rounded-full bg-muted" />
      <span className="dot h-1.5 w-1.5 rounded-full bg-muted" />
    </div>
  );
}

function WantsComposer({ onSend }) {
  const [text, setText] = useState("");
  const [hint, setHint] = useState("");
  const send = () => {
    const t = text.trim();
    if (t.length < 10) {
      setHint("A sentence or two works best (at least 10 characters).");
      return;
    }
    onSend(t);
  };
  return (
    <div className="rise">
      <div className="mb-3 flex flex-wrap gap-2">
        {EXAMPLES.map((e) => (
          <button
            key={e}
            type="button"
            onClick={() => { setText(e); setHint(""); }}
            className="rounded-full border border-line bg-card px-3 py-1.5 text-left text-xs text-muted transition hover:border-accent hover:text-ink"
          >
            Try: {e}
          </button>
        ))}
      </div>
      <div className="rounded-2xl border border-line bg-card p-3 shadow-sm focus-within:border-accent">
        <textarea
          autoFocus
          rows={3}
          maxLength={500}
          value={text}
          onChange={(e) => { setText(e.target.value); setHint(""); }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
          }}
          placeholder="Describe the work you want, in your own words…"
          aria-label="What kind of work are you looking for?"
          className="w-full resize-none bg-transparent text-[15px] outline-none placeholder:text-muted/70"
        />
        <div className="mt-1 flex items-center justify-between gap-3">
          <span className="text-xs text-muted">
            {hint || "Enter to send · Shift+Enter for a new line"}
          </span>
          <button type="button" onClick={send} className={primary}>Send</button>
        </div>
      </div>
    </div>
  );
}

function LocationComposer({ onSend }) {
  const [custom, setCustom] = useState("");
  const sendCustom = () => {
    const c = custom.trim();
    if (c) onSend(c, c);
  };
  return (
    <div className={panel}>
      <div className="flex flex-wrap gap-2">
        {CITIES.map((c) => (
          <button key={c.label} type="button" className={chip} onClick={() => onSend(c.label, c.value)}>
            {c.label}
          </button>
        ))}
      </div>
      <div className="mt-3 flex gap-2">
        <input
          value={custom}
          maxLength={40}
          onChange={(e) => setCustom(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") sendCustom(); }}
          placeholder="Or type another city"
          aria-label="Another city"
          className="min-w-0 flex-1 rounded-full border border-line bg-paper px-4 py-2 text-sm outline-none focus:border-accent"
        />
        <button type="button" onClick={sendCustom} disabled={!custom.trim()} className={primary}>
          Send
        </button>
      </div>
    </div>
  );
}

function NeverComposer({ onSend }) {
  const [tags, setTags] = useState([]);
  const [draft, setDraft] = useState("");

  const add = (raw) => {
    const t = normTag(raw);
    if (!t) return;
    setTags((prev) => (prev.includes(t) || prev.length >= MAX_TAGS ? prev : [...prev, t]));
    setDraft("");
  };
  const toggle = (t) =>
    setTags((prev) =>
      prev.includes(t) ? prev.filter((x) => x !== t) : prev.length >= MAX_TAGS ? prev : [...prev, t]
    );
  const onKey = (e) => {
    if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(draft); }
    else if (e.key === "Backspace" && !draft) setTags((prev) => prev.slice(0, -1));
  };
  const done = () => {
    const t = normTag(draft);
    onSend(t && !tags.includes(t) && tags.length < MAX_TAGS ? [...tags, t] : tags);
  };

  return (
    <div className={panel}>
      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-paper px-3 py-2 focus-within:border-accent">
        {tags.map((t) => (
          <span key={t} className="flex items-center gap-1 rounded-full bg-accent-soft px-2.5 py-1 text-sm">
            {t}
            <button
              type="button"
              onClick={() => toggle(t)}
              aria-label={`Remove ${t}`}
              className="text-muted hover:text-ink"
            >
              ×
            </button>
          </span>
        ))}
        <input
          autoFocus
          value={draft}
          maxLength={40}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKey}
          placeholder={tags.length ? "Add another…" : "Type a word and press Enter"}
          aria-label="Words to leave out"
          className="min-w-[140px] flex-1 bg-transparent py-1 text-sm outline-none"
        />
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <span className="text-xs text-muted">Common:</span>
        {SUGGESTED_NEVER.map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => toggle(s)}
            aria-pressed={tags.includes(s)}
            className={`rounded-full border px-3 py-1 text-xs transition ${
              tags.includes(s) ? "border-accent bg-accent-soft" : "border-line bg-card text-muted hover:border-accent"
            }`}
          >
            {s}
          </button>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap gap-3">
        <button type="button" onClick={done} className={primary}>
          {tags.length || draft.trim() ? "Done" : "Nothing in particular"}
        </button>
      </div>
    </div>
  );
}

function ConfirmCard({ answers, onConfirm, onRestart }) {
  const rows = [
    ["Looking for", answers.wants],
    ["Where", answers.locationLabel],
    ["Leave out", answers.never.length ? answers.never.join(", ") : "Nothing in particular"],
  ];
  return (
    <div className="rise rounded-2xl border border-line bg-card p-5 shadow-sm">
      <dl className="space-y-3">
        {rows.map(([k, v]) => (
          <div key={k} className="grid grid-cols-[92px_1fr] gap-3">
            <dt className="pt-0.5 text-xs uppercase tracking-wide text-muted">{k}</dt>
            <dd className="text-[15px]">{v}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-5 flex flex-wrap gap-3">
        <button type="button" onClick={onConfirm} className={primary} autoFocus>
          Find my matches
        </button>
        <button type="button" onClick={onRestart} className={secondary}>
          Start over
        </button>
      </div>
    </div>
  );
}

export default function Chat({ onSubmit, onRestart }) {
  const [messages, setMessages] = useState([]);
  const [typing, setTyping] = useState(false);
  const [step, setStep] = useState("intro"); // intro | wants | location | never | confirm | busy
  const [answers, setAnswers] = useState({ wants: "", location: "", locationLabel: "", never: [] });
  const mounted = useRef(false);
  const started = useRef(false);
  const idRef = useRef(0);
  const endRef = useRef(null);

  const say = async (text) => {
    setTyping(true);
    await sleep(Math.min(900, 350 + text.length * 8));
    if (!mounted.current) return;
    setTyping(false);
    setMessages((m) => [...m, { id: ++idRef.current, role: "assistant", text }]);
  };
  const userSay = (text) =>
    setMessages((m) => [...m, { id: ++idRef.current, role: "user", text }]);

  useEffect(() => {
    mounted.current = true;
    if (!started.current) {
      started.current = true;
      (async () => {
        await say("Hi. I’ll help you find roles that fit what you actually want.");
        await say("What kind of work are you looking for? Describe it in your own words.");
        if (mounted.current) setStep("wants");
      })();
    }
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, typing, step]);

  const sendWants = async (text) => {
    setStep("busy");
    userSay(text);
    setAnswers((a) => ({ ...a, wants: text }));
    await say("Got it. Where would you like to work?");
    if (mounted.current) setStep("location");
  };
  const sendLocation = async (label, value) => {
    setStep("busy");
    userSay(label);
    setAnswers((a) => ({ ...a, location: value, locationLabel: label }));
    await say("Is there anything you’d never take? I’ll leave out postings that mention these words.");
    if (mounted.current) setStep("never");
  };
  const sendNever = async (tags) => {
    setStep("busy");
    userSay(tags.length ? `No ${tags.join(", ")}` : "Nothing in particular");
    setAnswers((a) => ({ ...a, never: tags }));
    await say("Thanks. Here’s what I’ll search for.");
    if (mounted.current) setStep("confirm");
  };
  const confirm = () =>
    onSubmit({
      wants_text: answers.wants,
      location: answers.location,
      locationLabel: answers.locationLabel,
      never_terms: answers.never,
      exclude_levels: [],
    });

  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col px-5">
      <section className="pb-8 pt-12">
        <h1 className="font-serif text-[34px] leading-tight tracking-tight text-ink">
          Find roles that fit what you actually want.
        </h1>
        <p className="mt-3 max-w-lg text-[15px] leading-relaxed text-muted">
          Describe the work you’re after and what you’d never take. Every match comes with the
          evidence behind it, checked against the posting.
        </p>
      </section>

      <div className="flex-1 space-y-5 pb-6" aria-live="polite">
        {messages.map((m) =>
          m.role === "assistant" ? <Assistant key={m.id} text={m.text} /> : <User key={m.id} text={m.text} />
        )}
        {typing && <Typing />}
        <div ref={endRef} className="scroll-mb-56" />
      </div>

      <div className="sticky bottom-0 -mx-5 bg-paper/95 px-5 pb-6 pt-3 backdrop-blur">
        {!typing && step === "wants" && <WantsComposer onSend={sendWants} />}
        {!typing && step === "location" && <LocationComposer onSend={sendLocation} />}
        {!typing && step === "never" && <NeverComposer onSend={sendNever} />}
        {!typing && step === "confirm" && (
          <ConfirmCard answers={answers} onConfirm={confirm} onRestart={onRestart} />
        )}
      </div>
    </main>
  );
}