# Screen recording: setup and script (about 4½ minutes)

The backup video in case the live demo fails. It is recorded on the live site:
https://rdhip-document-assistant.onrender.com

## Before you record (10 minutes)

1. **Download the corrected PDF** for the replace step and keep it on the Desktop:
   https://github.com/priyanshu152004-artist/rdhip-document-assistant/raw/main/seed/corrections/minutes_mom-03_corrected.pdf
2. **Reset the live site** if anyone has uploaded documents: Render → the service → **Manual Deploy → Restart
   service**. This brings back the original 26 documents, so the land question answers 1.8 km before the
   replacement.
3. **Wake the app.** Open the link in Chrome, log in as `eng.pkg1`, ask any one question, then **Log out**, so the
   recording starts on the login page.
4. **Clean screen.** Close other tabs, turn on Do Not Disturb, make Chrome full screen, and zoom to 110% if text is
   small (Cmd and +).
5. **Questions ready to paste** in a Notes window:
   ```
   What is the compaction requirement for WMM?
   and for DBM?
   How often should field density be tested on WMM?
   Which quarry is approved for PKG-3 and what is its Los Angeles abrasion value?
   Is fly ash permitted in the embankment between Km 22+000 and Km 25+500?
   What is the warranty period for street lights?
   How much land is yet to be handed over between Km 31+200 and Km 33?
   What does clause 13.3 say?
   How many traffic marshals are needed at night work sites?
   ```
6. **Record on a Mac:** press **Cmd + Shift + 5**, choose **Record Entire Screen**, set **Options → Microphone**
   to the built-in microphone, then click **Record**. To stop, click the stop button in the menu bar. The video
   saves to the Desktop.

Logins (also listed on the login page as one-click buttons): `eng.pkg1` / `pkg1pass`, `eng.pkg2` / `pkg2pass`,
`admin` / `admin123`. To switch users, click **Log out** at the top right.

## Script

The model writes answers live, so exact wording varies. The narration describes behaviour, not exact sentences.
Speak slowly.

| Time | Do | Say |
|---|---|---|
| 0:00–0:20 | Start on the login page. Click **eng.pkg1**. | "Hi, I'm Priyanshu. This is my Assignment 3: a document assistant for a road project. It answers only from the project's documents, cites the document and page for every statement, applies the latest amended rule, and never shows a user a document they're not allowed to see. It's deployed live on Render." |
| 0:20–1:05 | Ask the WMM question. Then click the **SPEC · p. 6** chip, then the **CIR-01 · p. 1** chip, then close the viewer. | "I'm an engineer on package 1. The specification says WMM must be compacted to 98 percent, but circular CIR-01 changed that to 100 percent from July 2024. The answer gives the amended rule, cites both the clause and the circular, and this card shows exactly what changed. Every citation opens the PDF at that page with the passage highlighted. Citations come only from passages that were actually retrieved, never from text the model wrote." |
| 1:05–1:20 | Ask *and for DBM?* | "Follow-ups use the conversation, so 'and for DBM?' is understood as the same question about DBM." |
| 1:20–1:40 | Ask the field density question. | "For a table question, it picks the right row and column from the quality manual and shows that row under the answer." |
| 1:40–2:00 | Ask the quarry question, click its citation, close the viewer. | "This letter is a scanned image with no text layer. It was read with OCR during indexing, and the highlight still lands on the right line." |
| 2:00–2:45 | Ask the fly ash question, then the street lights question. **Log out**, click **eng.pkg2**, ask the fly ash question again, then the land question. | "The answer to this is in minutes restricted to package 2. I'm on package 1, so those minutes are filtered inside the search itself. The model never receives them, so I get 'not found' with the closest passages I'm allowed to see. For something not in the documents at all, it says so instead of guessing. As the package 2 engineer, the same fly ash question is answered, cited to those minutes. And remember this answer: 1.8 kilometres. I'll correct that document in a moment." |
| 2:45–3:25 | Ask the clause 13.3 question. Ask the traffic marshals question. Pick **1 June 2024** in **As on**, ask the WMM question again, then click **today**. | "A question naming a clause returns that clause word for word, even when search would rank it low. Here two sets of minutes of the same rank disagree, 4 marshals versus 6. Neither amends the other, so it shows both with their dates and doesn't choose. With an 'as on' date before the circular, only what was in force then is used, so the old 98 percent rule applies." |
| 3:25–4:15 | **Log out**, click **admin**, open **Documents**. Upload the corrected PDF with title `Minutes of Meeting No. 03 - corrected`, code `MOM-03`, type *Minutes of meeting*, issue date 11 June 2024, package `PKG-2`, and tick **corrected version**. While it indexes, open the **Admin** tab, then return to **Documents** until it shows *ready*. **Log out**, click **eng.pkg2**, ask the land question. | "As admin, I'm uploading a corrected version of those minutes. Indexing runs in the background: queued, processing, ready. When it's ready, one transaction removes every trace of the old version, so no answer can come from the old text. The admin also sees feedback and the time and cost of each answer. The same question now gives 2.3 kilometres from the corrected version. The old 1.8 is gone." |
| 4:15–4:35 | Stop on the answer. | "Behind this there are 64 automated tests covering chunking, the access filter, the amendment rule and all four variants. An evaluation script with 35 questions found the right page in the top five for all 32 answerable questions. The code, README and slides are on GitHub. Thank you." |

## After recording

* Watch it once for sound and readability.
* Upload to Google Drive (Share → **Anyone with the link**) or YouTube (**Unlisted**). Put the link in the README
  table under "For reviewers" and in your submission.
* To record again, restart the Render service first (step 2), so the land answer is 1.8 km again.
* **Fallback during a live demo:** `python scripts/panel_scenario.py --url https://rdhip-document-assistant.onrender.com`
  runs the whole panel scenario and prints PASS or FAIL for each check.
