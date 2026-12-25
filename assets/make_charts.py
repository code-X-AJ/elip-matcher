import matplotlib.pyplot as plt

plt.rcParams.update({"font.size": 14, "axes.spines.top": False, "axes.spines.right": False})
INK, ACC, SOFT, WARN = "#1d1c1a", "#2f5d50", "#9bb8ad", "#c98a2b"

# Chart 1: tokens per search, stacked
arms = ["Traditional", "Cards (full)", "Cards (lean)"]
prompt, reasoning, other = [2765, 1811, 1376], [1651, 1516, 1559], [278, 233, 239]
fig, ax = plt.subplots(figsize=(10, 5.6))
ax.bar(arms, prompt, color=ACC, label="Prompt (job text)")
ax.bar(arms, reasoning, bottom=prompt, color=SOFT, label="Hidden reasoning")
ax.bar(arms, other, bottom=[p + r for p, r in zip(prompt, reasoning)], color=WARN, label="Other output")
for i, t in enumerate([4694, 3560, 3174]):
    ax.text(i, t + 60, f"{t:,}", ha="center", fontweight="bold")
ax.set_ylabel("Tokens per search"); ax.set_title("Tokens per search, same 10 profiles")
ax.legend(frameon=False, loc="upper right"); fig.tight_layout(); fig.savefig("chart1_tokens.png", dpi=200)

# Chart 2: agreement with the old top 5
fig, ax = plt.subplots(figsize=(10, 5.6))
labels = ["Old vs itself\n(noise floor)", "Cards (full)", "Cards (lean)"]
vals = [0.78, 0.78, 0.69]
ax.bar(labels, vals, color=[SOFT, ACC, ACC])
ax.axhline(0.78, color=INK, ls="--", lw=1)
for i, v in enumerate(vals):
    ax.text(i, v + 0.015, f"{v:.2f}", ha="center", fontweight="bold")
ax.set_ylim(0, 1); ax.set_ylabel("Top-5 overlap (1.0 = same 5 jobs)")
ax.set_title("Agreement with the old top 5 (not a quality measure)")
fig.tight_layout(); fig.savefig("chart2_agreement.png", dpi=200)

# Chart 3: break-even
build, saved = 220118, 1098
n = list(range(0, 401, 10))
fig, ax = plt.subplots(figsize=(10, 5.6))
ax.plot(n, [saved * k - build for k in n], color=ACC, lw=3)
ax.axhline(0, color=INK, lw=1)
be = build / saved
ax.scatter([be], [0], color=WARN, zorder=5, s=90)
ax.annotate(f"break-even ≈ {be:.0f} searches", (be, 0), (be + 25, -build * 0.45), arrowprops={"arrowstyle": "->"})
ax.set_xlabel("Searches served"); ax.set_ylabel("Net tokens saved")
ax.set_title("Card build cost vs savings (cards_full)")
fig.tight_layout(); fig.savefig("chart3_breakeven.png", dpi=200)
print("saved 3 charts")


import matplotlib.pyplot as plt

rows = [  # name, token change %, agrees with old top 5 (of 5), old vs itself (of 5)
    ("technical product", -27.6, 4, 3), ("SRE reliability", -26.9, 4, 4),
    ("platform SRE", -25.3, 2, 3), ("generalist tech", -24.6, 3, 3),
    ("data engineering", -23.9, 4, 5), ("applied ML", -23.8, 5, 5),
    ("security engineer", -23.2, 4, 3), ("forward deployed", -19.2, 4, 4),
    ("full-stack general", -16.9, 5, 4)]
fig, ax = plt.subplots(figsize=(10, 5.6))
for i, (n, ch, ag, sf) in enumerate(rows):
    ax.scatter(ch, i, s=120, color="#2f5d50", zorder=3)
    ax.text(ch + 0.5, i, f"agrees {ag}/5 (old vs old {sf}/5)", va="center", fontsize=11)
ax.axvline(-23.5, color="#1d1c1a", ls="--", lw=1)
ax.text(-23.5, len(rows) - 0.3, "average -23.5%", ha="center", fontsize=11)
ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[0] for r in rows])
ax.set_xlim(-31, -5); ax.invert_yaxis()
ax.set_xlabel("Tokens per search vs the old system (%)")
ax.set_title("Every profile saves tokens; agreement varies by profile")
for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.tight_layout(); fig.savefig("chart4_profiles.png", dpi=200)