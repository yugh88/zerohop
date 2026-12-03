ZeroHop · Ericsson Case Study 1 · employee support desk routing pilot
Yugh Juneja · VIT Bhopal · December 2026

Files
  ZeroHop_CaseStudy1_Deck.pptx           Presentation: 6 main slides + 2 appendix slides, speaker notes on every slide (10–12 min)
  ZeroHop_CaseStudy1_Report.docx         Written report: 5 pages + appendix (calculations, KPI baselines, plain-English terms, likely questions, evidence, generative-AI note)
  ZeroHop_CaseStudy1_Calculations.xlsx   Data file: the case table and every calculation as live formulas, recalculated with 0 errors (incl. Tornado and Decision_Table sheets)
  ZeroHop_CaseStudy1_Deck.pdf            PDF copies of the same files, for viewing without Office
  ZeroHop_CaseStudy1_Report.pdf          PDF copies of the same files, for viewing without Office

Where each part of the brief is answered (deck slide / report section)
  Problem understanding, key data insights          slide 2 / section 1
  Prioritisation       · Task 1 pilot categories      slide 3 / section 2
  Proposed approach    · Task 2 find the causes       slide 4 / section 3
                       · Task 3 end-to-end handling   slide 4 / section 4
  Operating model      · Task 4 automated vs human    slide 5 / section 5
  Implementation, success measures · Task 5 (6 KPIs)  slide 6 / sections 6–7
  Risks and trade-offs · Task 6 risks and fallbacks  slide 7 / section 8

Every measure has three levels: Committed (what we promise), Likely (the middle estimate) and Best realistic
(the optimistic case, never a promise). Technical terms are explained in plain words in report Appendix A5.

Commitment, by one measure. Week 2: measured offline on past Other tickets; weeks 3–4: confirmed in the silent trial;
week 6: if ≥ 50% routed right, plan D (under 10 h by month 6, 92.3%), else plan C (month 9, 92.3%). Plan D uses the same
3 people, 12 of 13 weeks. Even if VPN and laptop fell to zero hours, the company average would be 12.8 h (workbook
Baseline!B28), so the pilot proves the method and the rollout reaches the target.

Evidence (v1.4): real public data first. Ticket routing was tested on two openly licensed real ticket sets and across
them (on the topics both share). Every model tried (keyword rules, the current model, DeBERTa, an average, a cascade, a
local LLM) is in one table, judged by one rule set before testing; none beat the current model on a new company within
100 ms. With 5,000 of its own tickets the model came within 2 points of one trained on that company; the 5,000 labelled
tickets come from Ericsson's existing history (descriptions and final resolving teams; VPN + laptop ≈ 3,000 a week), so
the model trains on them in week 2. Hand-off delay and waiting were measured in two public logs; self-fix ranges start
at a published benchmark. Every claim is labelled Real, Real (published), Case data, Synthetic or Judgement in report
Appendix C and the workbook's Evidence_Table and Model_Bakeoff sheets. Synthetic tickets are used only for volume and
stress testing.

Baseline used: the stated 18 h. The case table averages 17.05 h; the 0.95 h gap is carried unchanged in every projection.
Workbook: blue = inputs (case table and named assumptions), black = formulas, lilac = simulation output, yellow = key results. See its README sheet.
Live prototype (simulated data): https://zerohop-zeta.vercel.app (first load about 20 s)
