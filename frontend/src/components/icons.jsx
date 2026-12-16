const base = {
  viewBox: "0 0 16 16",
  width: 14,
  height: 14,
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.8,
  strokeLinecap: "round",
  strokeLinejoin: "round",
  "aria-hidden": true,
};

export const Check = (p) => (
  <svg {...base} {...p}><path d="M3 8.5l3.2 3L13 4.5" /></svg>
);
export const ArrowUpRight = (p) => (
  <svg {...base} {...p}><path d="M5 11l6-6M6 5h5v5" /></svg>
);
export const Warn = (p) => (
  <svg {...base} {...p}><path d="M8 2.5l6 10.5H2L8 2.5zM8 6.5v3M8 11.2v.1" /></svg>
);