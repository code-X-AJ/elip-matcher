# Experiment report

Profiles with a reference run: 10. Reference = snippet700, self-agreement top-5 overlap = 0.78 over 10 profiles.
Agreement with the reference is not correctness. Cards are scored against the old system's top 5, not against a human judgment of which jobs are best.

| arm | n | tokens/search | change vs ref (95% CI) | prompt | completion | reasoning | latency s | overlap@5 | tau | evidence verified | errors | accept |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| snippet700 | 10 | 4694 | +1.5% (-1.4 to +4.9) | 2765 | 1929 | 1651 | 80.6 | 0.78 | 0.80 | 95% | 0 |  |
| cards_full | 9 | 3560 | -23.5% (-25.5 to -21.2) | 1811 | 1749 | 1516 | 58.4 | 0.78 | 0.71 | 100% | 1 | yes |
| cards_lean | 9 | 3174 | -31.6% (-36.5 to -26.4) | 1376 | 1798 | 1559 | 79.9 | 0.69 | 0.70 | 100% | 1 | yes |

Accept rule (fixed before running): keep an arm only if mean tokens fall AND its top-5 overlap with the reference is within one job (0.20) of the reference's own repeat-run overlap.

## Card build cost
115 cards cover the pooled jobs; build tokens 220,118; mean stored card 1271 bytes.
- cards_full: saves 1098 tokens per search; pays back after about 201 searches.
- cards_lean: saves 1485 tokens per search; pays back after about 149 searches.



$ python backend/scripts/per_profile.py
profile                       old  cards   change  agree/5  old-vs-old/5
p14_technical_product        4675   3383   -27.6%        4             3
p19_sre_reliability          4890   3573   -26.9%        4             4
p03_platform_sre             4958   3701   -25.3%        2             3
p15_generalist_tech          4220   3181   -24.6%        3             3
p08_data_engineering         4647   3538   -23.9%        4             5
p02_applied_ml               4812   3666   -23.8%        5             5
p04_security_engineer        4549   3492   -23.2%        4             3
p07_forward_deployed         5001   4041   -19.2%        4             4
p13_fullstack_general        4174   3469   -16.9%        5             4