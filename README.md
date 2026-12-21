# ATGS Trainer

A browser-based radio trainer for Air Tactical Group Supervisor students. You are Air Attack 230 in the back seat of an OV-10 over a wildfire in Nevada or Placer County (Cedar, Spenceville, Iowa Hill or Dutch Flat). Make your calls in the blind, clear tankers and copters into the FTA, give target descriptions, clear drops on final and give departure briefings, all by voice. Every call is graded against the CAL FIRE Standards for Aerial Supervision (CSAS, March 2025), with speech auto-correct for the radio vocabulary.

## Use it
Open the GitHub Pages address for this repository in **Chrome or Edge**, click **Check microphone**, then **Launch**.

- Hold a radio key (mouse, **Space**, or number keys **1–7**) and talk. Your call goes out when you release.
- **Scripts** shows the standard wording for every call. **End** shows your report card.

## Fires
The trainer has four fires, picked on the briefing screen:

- **Cedar Fire**: timber on a ridge, southwest wind, homes on the north side, coverage levels 4 and 6.
- **Spenceville Fire**: grass and oak woodland on rolling ground off Oak Knoll Road, north-northwest wind, homes on the south side. It spreads faster and the copter dips at Fairview Pond. Coverage levels 2 and 3.

- **Iowa Hill Fire**: timber and brush on a canyon slope below Iowa Hill (Placer County), laid out like Cedar. Fire elevation 3,100 ft.
- **Dutch Flat Fire**: timber on the North Fork American canyon rim south of Dutch Flat, laid out like Cedar. Fire elevation 3,600 ft.

To open straight into a fire, add `?fire=cedar`, `?fire=spenceville`, `?fire=iowahill` or `?fire=dutchflat` to the address. The last fire you picked is remembered.

### Real ground and imagery
Each fire sits on a real place, with real elevations from USGS 3DEP and aerial photos from USDA NAIP (both public domain, through The National Map). The road, homes, power line and dip pond are training placements painted on top; they are not the real ones. The radio fire elevation matches the real ground (Cedar 3,100 ft, Spenceville 800 ft, Iowa Hill 3,100 ft, Dutch Flat 3,600 ft).

- The ground for each fire is in `terrain/<fire id>/`: `height.bin` (elevation grid), `ground.jpg` (12 km photo), `zone.jpg` (sharper photo of the fire zone), `veg.png` (tree canopy from the photo) and `meta.json`. About 2.5 MB per fire, loaded once.
- **The `terrain` folder must be published next to `index.html`.** Without it the trainer still runs on its older drawn ground.
- To add a place, add it to `tools/terrain/places.json` (the fire's point of origin as `lat`/`lon`) and run the **Terrain data** workflow under Actions. It downloads the data and commits `terrain/<id>/`. Then point the fire's `"terrain"` entry at it with `"real": "terrain/<id>/"`.

Each fire is data, not code. The `<script type="application/json" id="scenario-data">` block near the top of `index.html` holds every fire's names, roads, dip site, engine, homes, map points, terrain, fuel, weather ranges and the speech words for its place names. To add a fire, copy an entry in that block, give it a new `id` and change its values; the briefing screen picks it up.

## Publish or update
1. Upload `index.html` to the repository root (Add file → Upload files → Commit changes). The file must be named exactly `index.html`. Keep the `terrain` and `images` folders in the repository too.
2. Settings → Pages → Deploy from a branch → `main` / root.
3. After a minute or two, reload the site with Ctrl+Shift+R. The briefing screen shows the version number.

The trainer is the single file `index.html` plus the `terrain` folder of map data and the `images` folder of aircraft photos. It loads three.js and fonts from public CDNs and needs an internet connection for speech recognition.

This is a training aid, not policy. The CSAS and your instructors are the authority.

## Practice tests
**Practice tests** on the briefing screen (or open the site with `#practice` on the end of the address) gives multiple choice tests built from air attack documents. Pick the topics and the length, answer with the mouse or keys 1–5, and each answer shows its source document and page or slide. The results screen lists every miss with its citation, and **Retry my missed** drills only the questions you got wrong. Scores and misses are kept in the browser.

Questions live in `QUIZ_BANK` near the end of `index.html`, one object per question with its category, choices, answer, explanation and source. Write only what the cited source says. A question can also carry a photo (`img` with the file, credit, license and source page; the caption links the license and the photo's page). Current topics: CAL FIRE CSAS (March 2025, all nine chapters, cited by printed page), NWCG PMS 505 and PMS 520, aircraft coordination (S-373 Unit 6), fire UAS standards (PMS 515, Feb 2019), FAA aeronautical terms, CAL FIRE aircraft, airtanker base (ATBM Unit 1), HLCO common terminology (handout), and Aircraft ID from photos.

### Aircraft photos
The Aircraft ID photos are freely licensed files from Wikimedia Commons (public domain or Creative Commons), kept in `images/` with each file's author, license and Commons page in `images/credits.json`. To add or change one, edit `tools/photos/photos.json` (`"pick"`: an id and the Commons `File:` name; `"search"`: Commons searches whose results are saved to `tools/photos/candidates/` for review) and run the **Photo data** workflow under Actions. It skips any file that isn't public domain, CC0, CC BY or CC BY-SA. **The `images` folder must be published next to `index.html`**, like `terrain`.
