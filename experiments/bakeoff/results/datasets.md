# Dataset search (v1.4, 3 Dec 2026)

Rules: licence must clearly allow use in a competition submission (CC0, CC BY, MIT, Apache or similar); the data must be
real (not synthetic or LLM-generated, per its own card); and it must not be a copy or subset of the Kaggle or Zenodo sets
already used. Searched: Kaggle, Hugging Face, Zenodo (API search "IT support tickets"), Mendeley Data, UCI, GitHub,
arXiv papers that release ticket data.

## Routing (ticket text + a topic or resolving-team label)

| Dataset | URL | Licence | Size, language | Labels | Decision |
|---|---|---|---|---|---|
| IT Service Ticket Classification (A. Goh) | https://www.kaggle.com/datasets/adisongoh/it-service-ticket-classification-dataset | CC0 | 47,837, English (pre-processed) | 8 topics | **used** (since v1.3) |
| Classification of IT Support Tickets (L. S. B. Pereira) | https://doi.org/10.5281/zenodo.7648117 | CC BY 4.0 | 2,229, EN/DE/PT/ES | 7 categories | **used** (since v1.3) |
| tasksource/it-support-tickets | https://huggingface.co/datasets/tasksource/it-support-tickets | CC BY 4.0 | 2,229 | 7 | not used: a copy of Zenodo 7648117 (its card says so) |
| Zenodo 7384758 (earlier version) | https://zenodo.org/records/7384758 | — | 2,229 | 7 | not used: earlier version of the same dataset |
| Semantic Similarity of IT Support Tickets (Pereira) | https://zenodo.org/records/7426225 | CC BY 4.0 | 300 | similarity pairs, no topic | not used: same company as Zenodo, no topic label |
| Help Desk Tickets (M. Abdellatif) | https://doi.org/10.17632/btm76zndnt.3 | CC BY 4.0 | 66,691 tickets; text only for a 357-ticket sample | ticket type (incident / service / ...), no topic | not used for routing: no topic or team label, text heavily masked; **used for the time side** (below) |
| IT Support Tickets Dataset (W. West) | https://zenodo.org/records/19490348 | CC BY 4.0 | 40,000 | malicious / legitimate + category | not used: template-generated text (identical stock sentences across tickets), i.e. synthetic |
| Customer IT Support – Ticket Dataset (T. Bueck) | https://www.kaggle.com/datasets/tobiasbueck/multilingual-customer-support-tickets ; https://huggingface.co/datasets/Tobi-Bueck/customer-support-tickets | CC BY 4.0 on Kaggle, CC BY-NC 4.0 on Hugging Face | multilingual (size not checked) | queue | not used: licence unclear (conflicting, one non-commercial) and the card advertises the author's synthetic-ticket generator; origin not stated as real |
| Automatic Prioritization of IT Support Tickets (V. Gräf) | https://zenodo.org/records/22818301 | MIT (code) | — | priority | not used: re-distributes the Bueck dataset above |
| Help Desk Tickets (Synthetic), mindweave | https://huggingface.co/datasets/mindweave/help-desk-tickets | CC BY-NC 4.0 | 1,000 sample | team | not used: synthetic and non-commercial |
| IT-helpdesk-synthetic-tickets, Console-AI | https://huggingface.co/datasets/Console-AI/IT-helpdesk-synthetic-tickets | MIT | — | 11 categories | not used: synthetic |
| synthetic-it-support-tickets, MeneerJohn | https://huggingface.co/datasets/MeneerJohn/synthetic-it-support-tickets | MIT | 745 | — | not used: synthetic |
| Smart Campus IT Support Tickets, danijmg | https://huggingface.co/datasets/danijmg/smart-campus-tickets | CC BY 4.0 | 400 | 4 categories | not used: card states no real tickets |
| TicketingToolDataset, nerofinal012 | https://huggingface.co/datasets/nerofinal012/TicketingToolDataset | MIT | — | — | not used: gated (login required), origin not stated |
| IT Support Ticket Topic Classifier (Opendatabay) | https://www.opendatabay.com/data/dataset/5e817530-63a1-43be-a7a7-8be1473afdbf | — | — | 8 topics | not used: same file name and topics as the Kaggle set (a copy) |
| The Public Jira Dataset (Montgomery, Lüders, Maalej, MSR 2022) | https://zenodo.org/records/15719919 | CC BY 4.0 | 2.7 M issues, 16 Jiras | components (weak proxy) | not used: software-project issues, not employee IT requests; 5.8 GB MongoDB dump does not fit this machine's free disk |
| Customer Support Ticket Dataset (suraj520) | https://www.kaggle.com/datasets/suraj520/customer-support-ticket-dataset | CC0 | not checked | ticket type | not used: customer product support, not IT; origin not stated |

**Result: no new routing dataset passed.** Leave-one-company-out therefore has two companies (both directions), and
"training on several companies together" cannot be tested beyond the pair.

## Time side (timestamps and hand-offs)

| Dataset | URL | Licence | Size | Decision |
|---|---|---|---|---|
| Incident management process enriched event log (Amaral et al., UCI) | https://doi.org/10.24432/C57S4H | CC BY 4.0 | 24,918 incidents | used since v1.3 |
| Help Desk Tickets (M. Abdellatif), status + assignee history | https://doi.org/10.17632/btm76zndnt.3 | CC BY 4.0 | 33,043 helpdesk tickets with a recorded history | **used** (analysis/handoff_evidence_2.py): checks hours per hand-off and waiting shares |
| Helpdesk event log (I. Verenich) | https://doi.org/10.17632/39bp3vv62t.1 | MIT | 3,804 cases | not used: activities are numeric codes with no published names, so queue and waiting time cannot be told apart |
| BPI Challenge 2013 / 2014 (4TU) | https://data.4tu.nl | 4TU terms | — | not used (as in v1.3) |
