const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
const TIMEOUT_MS = 90000;

const PIPE = import.meta.env.VITE_PIPELINE || ""
const MATCH_URL = `${API_URL}/match${PIPE ? `?pipeline=${PIPE}` : ""}`;

export class ApiError extends Error {
  constructor(kind, message) {
    super(message);
    this.kind = kind; // busy | network | timeout | invalid | server
  }
}

export async function postMatch(payload) {
  let res;
  try {
    res = await fetch(`${API_URL}/match`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch (err) {
    if (err.name === "TimeoutError") throw new ApiError("timeout", "Search timed out.");
    throw new ApiError("network", `Cannot reach the matcher at ${API_URL}.`);
  }
  if (res.status === 429) throw new ApiError("busy", "Another search is running.");
  if (res.status === 422) throw new ApiError("invalid", "The request was not accepted.");
  if (!res.ok) throw new ApiError("server", `Server error (${res.status}).`);
  return res.json();
}