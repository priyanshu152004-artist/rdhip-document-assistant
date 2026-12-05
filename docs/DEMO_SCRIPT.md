# Screen recording: setup and full script (about 4½ minutes)

The backup video in case the live demo fails, recorded on the live site:
https://rdhip-document-assistant.onrender.com

## Before you record

1. **Download the corrected PDF** to your Desktop:
   https://github.com/priyanshu152004-artist/rdhip-document-assistant/raw/main/seed/corrections/minutes_mom-03_corrected.pdf
2. **Reset the site:** Render → the service → **Manual Deploy → Restart service**. Wait a minute.
3. **Wake it up:** open the site, log in as `eng.pkg1`, ask one question, then click **Log out**.
4. **Clean screen:** close other tabs, Do Not Disturb on, Chrome full screen.
5. **Start recording:** Cmd + Shift + 5 → **Record Entire Screen** → Options → Microphone: MacBook → **Record**.

**What a citation chip is:** the small grey-blue label after a sentence, such as **SPEC · p. 6** or
**QM · p. 3**. Clicking it opens that PDF page on the right with the passage highlighted in yellow. Close the
viewer with **✕** at its top right. The same chip may appear twice when two passages from one page are cited;
that's fine.

---

## Script

Read the plain text aloud. Lines in **[brackets]** are actions: do them, don't read them.

### Scene 1: Intro

**[Start on the login page]**

Hi, I'm Priyanshu. This is my Assignment 3: a document assistant for a road project. It answers only from the
project's documents, cites the document and page for every statement, applies the latest amended rule, and never
shows a user a document they're not allowed to see. It's deployed live on Render.

**[Click the eng.pkg1 button under the login form]**

### Scene 2: Latest rule wins

I'm logged in as an engineer on package 1. Let me ask about WMM compaction.

**[Paste and send: What is the compaction requirement for WMM?]**

The specification says WMM must be compacted to 98 percent, but circular CIR-01 changed that to 100 percent from
July 2024. The answer gives the amended rule, cites both the clause and the circular, and this amber card shows
exactly what changed.

**[Click the SPEC · p. 6 chip in the answer. The PDF opens on the right]**

Every citation opens the PDF at that page with the passage highlighted. Citations come only from passages that
were actually retrieved, never from text the model wrote.

**[Click the CIR-01 · p. 1 chip]**

And here is the circular that made the change.

**[Close the viewer with ✕]**

### Scene 3: Follow-up

**[Paste and send: and for DBM?]**

Follow-ups use the conversation, so "and for DBM?" is understood as the same question about DBM.

### Scene 4: Table

**[Paste and send: How often should field density be tested on WMM?]**

For a table question, it picks the right row and column from the quality manual, and shows that row under the
answer, with the column highlighted.

### Scene 5: Scanned page

**[Paste and send: Which quarry is approved for PKG-3 and what is its Los Angeles abrasion value?]**

**[In the answer, click the SCAN-AGG · p. 1 chip. A scanned letter opens on the right with the Bharatpur line highlighted]**

This letter is a scanned image with no text layer. It was read with OCR during indexing, and the highlight still
lands on the right line: Bharatpur quarry, with a Los Angeles abrasion value of 24 percent.

**[Close the viewer with ✕]**

### Scene 6: Access control and "not found"

**[Paste and send: Is fly ash permitted in the embankment between Km 22+000 and Km 25+500?]**

The answer to this is in meeting minutes restricted to package 2. I'm on package 1, so those minutes are filtered
inside the search itself. The model never receives them, so I get "not found", with the closest passages I am
allowed to see.

**[Paste and send: What is the warranty period for street lights?]**

And for something that isn't in the documents at all, it says so instead of guessing.

**[Click Log out at the top right, then click the eng.pkg2 button]**

**[Paste and send: Is fly ash permitted in the embankment between Km 22+000 and Km 25+500?]**

Now I'm the package 2 engineer. The same question is answered, cited to those minutes.

**[Paste and send: How much land is yet to be handed over between Km 31+200 and Km 33?]**

Remember this answer: 1.8 kilometres. I'll correct that document in a moment.

### Scene 7: Variants

**[Paste and send: What does clause 13.3 say?]**

A question naming a clause returns that clause word for word, even when search would rank it low.

**[Paste and send: How many traffic marshals are needed at night work sites?]**

Here two sets of minutes of the same rank disagree: 4 marshals versus 6. Neither amends the other, so it shows
both with their dates and doesn't choose between them.

**[Click the "As on" date box under the question box, pick 1 June 2024, then paste and send: What is the compaction requirement for WMM?]**

With an "as on" date before the circular, only what was in force then is used, so the old 98 percent rule
applies.

**[Click "today" next to the date box to clear it]**

### Scene 8: Replace a document

**[Click Log out, click the admin button, then click the Documents tab at the top]**

Now I'm the admin. I'll upload a corrected version of those package 2 minutes.

**[Fill the upload form:**
**PDF file: minutes_mom-03_corrected.pdf from the Desktop · Title: Minutes of Meeting No. 03 - corrected · Document code: MOM-03 · Type: Minutes of meeting · Date of issue: 11 June 2024 · Package: PKG-2 · tick "This is a corrected version that replaces the document" · click Upload and index]**

Indexing runs in the background, and the status goes from queued, to processing, to ready. When it's ready, one
transaction removes every trace of the old version, so no answer can ever come from the old text.

**[Click the Admin tab at the top]**

The admin can also see user feedback, and the time and cost of each answer.

**[Click the Documents tab and wait until MOM-03 shows "ready"]**

**[Click Log out, then click the eng.pkg2 button]**

**[Paste and send: How much land is yet to be handed over between Km 31+200 and Km 33?]**

The same question now gives 2.3 kilometres, from the corrected version. The old 1.8 is gone.

### Scene 9: Delete a chat (optional, 10 seconds)

**[Hover over a chat in the left sidebar, click its 🗑, then click Delete]**

Users can also delete their own chats, with a confirmation step. Nobody else can delete them.

### Scene 10: Close

To finish: behind this there are 65 automated tests, covering chunking, the access filter, the amendment rule and
all four variants. An evaluation script with 35 questions found the right page in the top five for all 32
answerable questions. The code, the README and the slides are all on GitHub. Thank you.

**[Stop recording: click the stop button in the menu bar]**

---

## If something goes wrong in a one-take recording

* **Slow answer:** keep talking. "The free server takes a moment."
* **Typo:** send the question again; it looks natural.
* **Answer worded differently:** describe what is on screen. The behaviour is what matters.
* **A small note under an answer**, such as "sentence removed because its figures aren't in the cited passage":
  that is the safety check working. Carry on.
* **Upload slow to reach "ready":** stay on the Admin tab a little longer and talk about feedback and cost.

## After recording

* Watch it once for sound and readability.
* Upload to Google Drive (Share → **Anyone with the link**) or YouTube (**Unlisted**).
* To record again, restart the Render service first, so the land answer is 1.8 km again.
