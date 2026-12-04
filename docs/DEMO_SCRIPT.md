# Screen recording script (about 4 minutes)

This is the backup video in case the live demo fails. Record it on the live site
(https://rdhip-document-assistant.onrender.com; open it a minute early to wake it) or locally after
`docker compose up --build`, once the Documents tab shows "26 ready". If you have a key, put it in
`.env`; the header should then show the model name. Use a 1440×900 window.

| Time | Do | Say (short) |
|---|---|---|
| 0:00–0:20 | Show the login page | "This is a document assistant for a road project. It answers only from the project documents, cites the document and page for every statement, applies the latest amended rule, and never shows a user a document they are not allowed to see." |
| 0:20–0:55 | Log in as **eng.pkg1**. Ask *What is the compaction requirement for WMM?* | "The specification says 98 per cent, but Circular CIR-01 changed it to 100 per cent from July 2024. The answer uses the amended rule, cites both the clause and the circular, and the amber card shows what changed." |
| 0:55–1:15 | Click the **CIR-01** chip, then the **SPEC p. 6** chip | "Each citation opens the PDF at that page with the passage highlighted. Citations come from the retrieved passages, never from model text." |
| 1:15–1:30 | Type *and for DBM?* | "Follow-ups use the conversation: this becomes the same question for DBM." |
| 1:30–1:50 | New chat: *How often should field density be tested on WMM?* | "Table answers use the exact row and column, shown under the answer." |
| 1:50–2:05 | *Which quarry is approved for PKG-3 aggregate and what is its Los Angeles abrasion value?* and click the citation | "This page is a scan with no text layer. It was OCRed during indexing, and the highlight still works." |
| 2:05–2:25 | *Is fly ash permitted in the embankment between Km 22+000 and Km 25+500?* | "The answer is in minutes restricted to PKG-2. This engineer is on PKG-1, so the filter inside the search never even reads them. The model cannot leak what it never sees." |
| 2:25–2:40 | Log out, log in as **eng.pkg2**, ask the same question | "The PKG-2 engineer gets it, cited to those minutes." |
| 2:40–2:55 | *What is the warranty period for street lights?* | "Not in the documents, so the bot says so and shows the closest passages instead of guessing." |
| 2:55–3:15 | *What does clause 13.3 say?* · *How many traffic marshals are needed at night work sites?* · WMM question again with **As on 01-06-2024** | "The variants: a named clause word for word; two minutes that disagree, shown side by side with dates; and an as-on date, where the old 98 per cent rule applies." |
| 3:15–3:45 | Log in as **admin** → Documents. Upload `seed/corrections/minutes_mom-03_corrected.pdf`: code `MOM-03`, type Minutes, package `PKG-2`, issue date 2024-06-11, tick "corrected version". Wait for *ready*, then as eng.pkg2 ask *How much land is yet to be handed over between Km 31+200 and Km 33?* | "A corrected version replaces the old one in a single transaction. The answer now says 2.3 km; the old 1.8 km text is gone from the index." |
| 3:45–4:00 | Admin tab | "Feedback with comments, and time and cost per answer. There are 62 automated tests, and the evaluation set hits the right page in the top 5 for 32 of 32 questions." |

**Fallback if something fails live:** `python scripts/panel_scenario.py` runs the whole panel scenario against the
running app and prints PASS or FAIL for each check.
