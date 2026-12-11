# M2 paired ablation — remove known-event covariates

Both runs use Timestral 28M, the same origins and observed cells, identical targets and past-only inputs. The ablation drops calendar covariates from context and horizon. Positive Δ WQL means removing them made the score worse; negative means it improved. Neither is a causal release effect.

| Track | Window | Slice | n | Full WQL | Without events | Δ WQL | Δ 90% cov. (pp) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| support | 7d | All dates | 595 | 0.1052 | 0.1060 | +0.0008 | -0.5 |
| support | 7d | Ordinary dates | 507 | 0.0715 | 0.0728 | +0.0013 | -0.6 |
| support | 7d | Shock week | 21 (sparse) | 0.4064 | 0.3978 | -0.0086 | +0.0 |
| support | 7d | Origin-known event dates | 70 | 0.1994 | 0.2005 | +0.0011 | +0.0 |
| support | 7d | Origin-known event weeks | 388 | 0.1279 | 0.1288 | +0.0010 | -1.0 |
| support | 14d | All dates | 1190 | 0.1033 | 0.1038 | +0.0005 | -0.3 |
| support | 14d | Ordinary dates | 1016 | 0.0704 | 0.0713 | +0.0009 | -0.4 |
| support | 14d | Shock week | 42 | 0.4011 | 0.3940 | -0.0071 | +0.0 |
| support | 14d | Origin-known event dates | 138 | 0.1939 | 0.1950 | +0.0011 | +0.7 |
| support | 14d | Origin-known event weeks | 776 | 0.1238 | 0.1245 | +0.0007 | -0.5 |
| revops | 7d | All dates | 597 | 0.0547 | 0.0554 | +0.0008 | -0.5 |
| revops | 7d | Ordinary dates | 517 | 0.0452 | 0.0464 | +0.0012 | -0.8 |
| revops | 7d | Shock week | 21 (sparse) | 0.1608 | 0.1589 | -0.0019 | +0.0 |
| revops | 7d | Origin-known event dates | 62 | 0.0746 | 0.0734 | -0.0012 | +1.6 |
| revops | 7d | Origin-known event weeks | 390 | 0.0643 | 0.0652 | +0.0009 | -0.5 |
| revops | 14d | All dates | 1195 | 0.0535 | 0.0543 | +0.0007 | -0.2 |
| revops | 14d | Ordinary dates | 1036 | 0.0436 | 0.0447 | +0.0011 | -0.3 |
| revops | 14d | Shock week | 42 | 0.1561 | 0.1550 | -0.0011 | +0.0 |
| revops | 14d | Origin-known event dates | 123 | 0.0768 | 0.0760 | -0.0008 | +0.8 |
| revops | 14d | Origin-known event weeks | 780 | 0.0620 | 0.0628 | +0.0008 | -0.3 |

Event weeks are seven-lead blocks that include at least one event known at that origin; event dates use only the marked days. Track-level summaries do not establish benefit for every segment. See [paired JSON](ablation-known-future.json) for the differences and raw scores.
