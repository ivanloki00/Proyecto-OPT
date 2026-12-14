# Bibliography and report review — issues #27–29

2026-12-14. Reviewed the English and Spanish LaTeX sources on the integration branch.

The eleven existing bibliography entries were checked during the review. Final four source records:
- Kuhn (1955): https://doi.org/10.1002/nav.3800020109
- Friedman (1937): https://doi.org/10.1080/01621459.1937.10503522
- Wilcoxon (1945): https://www.jstor.org/stable/3001968
- Holm (1979): https://sci2s.ugr.es/keel/pdf/specific/articulo/0052_001.pdf

Kuhn is cited for augmenting paths in qualified bipartite matching, not as a claim that the full weighted Hungarian algorithm is implemented. No bibliography change required on that account.

## Findings for other owners (not changes)
- Experimental blocks: 70 paired runs are repetitions over seven instances, not 70 independent problem instances. Discuss the scope of inference with the experimental analysis owner.
- CBC versus VNS p=0.938 does not establish equivalence. No recalculation or alteration of experimental tables was performed.
- Spanish results text should qualify best mean as among metaheuristics, matching English. Await owner agreement.
- VNS shaking incumbent issue: see ISSUE_19_FINAL_QA.md. No implementation or benchmark changes.

## Integration status
Mathematical corrections already committed to both language versions include S9 OFF and impossible shift handling, continuous indicator/deviation distinction, horizon borders and solver reserves. Joint AI section awaits individual evidence. PDF compilation and final page count are not yet verified.
