# searching-literature evals

Run by hand, not release gates: rankings and citation graphs change. Run each
case with `python -I skills/research/searching-literature/evals/run_case.py` followed by the lit.py arguments,
which prints the table plus the request count and run time. Each run records,
per case: relevance of the top 10 (relevant / not, by reading titles and
abstracts), duplicate rows seen, `published` correctness, request count and
run time. No claim about a discipline is made until its case has been run.

Citations below were looked up with `citing-sources` (`cite.py`) on 2026-11-28.

## Cases

1. `cites 2408.08054` — Du, C., Esser, S., Nousias, S. & Borrmann, A. (2024).
   Text2BIM: Generating Building Models Using a Large Language Model-based
   Multi-Agent Framework. arXiv. https://arxiv.org/abs/2408.08054 — should
   list Nithyanantham, B. K. et al. (2026). BIM-Edit: Benchmarking Large
   Language Models for IFC-Based Building Information Modeling. arXiv.
   https://arxiv.org/abs/2606.20146.
2. `search "LLM-designed libraries for agents"` — should find Orlanski, G.
   et al. (2026). Can Agents Design Libraries for Agents?. arXiv.
   https://arxiv.org/abs/2609.36730.
3. `search "DSL vs Python for LLM code generation"` — should find Mazrouei,
   S. K. S. A. (2025). Anka: A Domain-Specific Language for Reliable LLM Code
   Generation. arXiv. https://arxiv.org/abs/2512.23214, and Joel, S., Wu, J. J.
   & Fard, F. H. (2024). A Survey on LLM-based Code Generation for
   Low-Resource and Domain-Specific Programming Languages. arXiv.
   https://arxiv.org/abs/2410.03981.
4. `published 2408.08054` — should be `published` with Du, C., Esser, S.,
   Nousias, S. & Borrmann, A. (2026). Text2BIM: Generating Building Models
   Using a Large Language Model-Based Multiagent Framework. Journal of
   Computing in Civil Engineering 40, 04025142.
   https://doi.org/10.1061/jccee5.cpeng-6386 confirmed.
5. `published 2512.23214` — Anka (case 3). cite.py's arXiv record has no DOI
   and the OpenAlex record lists only the arXiv repository location, so the
   expected verdict is `not_found`.
6. Timber: `search "timber plate structures integral joints"`, then
   `snowball` on the top row that has a DOI, Robeller, C. & Weinand, Y.
   (2016). Integral joints for timber folded plate structures. Advancing Wood
   Architecture, 73-85. https://doi.org/10.4324/9781315678825-6. Records which
   provider carried the rows.
7. Outside engineering and CS: `search "sleep deprivation working memory meta-analysis" --limit 10`;
   a relevant hit is Lim, J. & Dinges, D. F. (2010). A meta-analysis of the
   impact of short-term sleep deprivation on cognitive variables..
   Psychological Bulletin 136, 375-389. https://doi.org/10.1037/a0018883.

Without API keys both providers rate-limit anonymous searches (HTTP 429), so a
case may need a retry a few minutes later; the status line says what answered.

## Zotero (opt-in, your own library)

    LIT_LIVE=1 LIT_ZOTERO_LIVE=1 LIT_ZOTERO_IDS="2408.08054,10.1061/jccee5.cpeng-6386" python -m pytest skills/research/searching-literature/tests/test_lit_live.py -k zotero

Pass identifiers you know are in your library; the test adds one made-up DOI
and expects `present` for yours, `not_found` for it.
