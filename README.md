# Cedar Fire — ATGS Trainer

A browser-based radio trainer for Air Tactical Group Supervisor students. You are Air Attack 230 in the back seat of an OV-10 over the Cedar Fire. Make your calls in the blind, clear tankers and copters into the FTA, give target descriptions, clear drops on final and give departure briefings, all by voice. Every call is graded against the CAL FIRE Standards for Aerial Supervision (CSAS, March 2025), with speech auto-correct for the radio vocabulary.

## Use it
Open the GitHub Pages address for this repository in **Chrome or Edge**, click **Check microphone**, then **Launch**.

- Hold a radio key (mouse, **Space**, or number keys **1–7**) and talk. Your call goes out when you release.
- **Scripts** shows the standard wording for every call. **End** shows your report card.

## Publish or update
1. Upload `index.html` to the repository root (Add file → Upload files → Commit changes). The file must be named exactly `index.html`.
2. Settings → Pages → Deploy from a branch → `main` / root.
3. After a minute or two, reload the site with Ctrl+Shift+R. The briefing screen shows the version number.

The whole trainer is the single file `index.html`. It loads three.js and fonts from public CDNs and needs an internet connection for speech recognition.

This is a training aid, not policy. The CSAS and your instructors are the authority.

## Practice tests
**Practice tests** on the briefing screen (or open the site with `#practice` on the end of the address) gives multiple choice tests built from air attack documents. Pick the topics and the length, answer with the mouse or keys 1–5, and each answer shows its source document and page or slide. The results screen lists every miss with its citation, and **Retry my missed** drills only the questions you got wrong. Scores and misses are kept in the browser.

Questions live in `QUIZ_BANK` near the end of `index.html`, one object per question with its category, choices, answer, explanation and source. Write only what the cited source says. A question can also carry a photo (`img` with the file, credit and license). Current topics: aircraft coordination (S-373 Unit 6), fire UAS standards (PMS 515, Feb 2019), FAA aeronautical terms, CAL FIRE aircraft, and airtanker base (ATBM Unit 1). The CSAS topic fills in once its questions are added.
