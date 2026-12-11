# Cedar Fire — ATGS Trainer

A browser-based radio trainer for Air Tactical Group Supervisor students. You are Air Attack 230 in the back seat of an OV-10 over a wildfire in Nevada County (the Cedar Fire or the Spenceville Fire). Make your calls in the blind, clear tankers and copters into the FTA, give target descriptions, clear drops on final and give departure briefings, all by voice. Every call is graded against the CAL FIRE Standards for Aerial Supervision (CSAS, March 2025), with speech auto-correct for the radio vocabulary.

## Use it
Open the GitHub Pages address for this repository in **Chrome or Edge**, click **Check microphone**, then **Launch**.

- Hold a radio key (mouse, **Space**, or number keys **1–7**) and talk. Your call goes out when you release.
- **Scripts** shows the standard wording for every call. **End** shows your report card.

## Fires
The trainer has two fires, picked on the briefing screen:

- **Cedar Fire**: timber on a ridge, southwest wind, homes on the north side, coverage levels 4 and 6.
- **Spenceville Fire**: grass and oak woodland on rolling ground off Oak Knoll Road, north-northwest wind, homes on the south side. It spreads faster and the copter dips at Fairview Pond. Coverage levels 2 and 3.

To open straight into a fire, add `?fire=cedar` or `?fire=spenceville` to the address. The last fire you picked is remembered.

Each fire is data, not code. The `<script type="application/json" id="scenario-data">` block near the top of `index.html` holds every fire's names, roads, dip site, engine, homes, map points, terrain, fuel, weather ranges and the speech words for its place names. To add a fire, copy an entry in that block, give it a new `id` and change its values; the briefing screen picks it up.

## Publish or update
1. Upload `index.html` to the repository root (Add file → Upload files → Commit changes). The file must be named exactly `index.html`.
2. Settings → Pages → Deploy from a branch → `main` / root.
3. After a minute or two, reload the site with Ctrl+Shift+R. The briefing screen shows the version number.

The whole trainer is the single file `index.html`. It loads three.js and fonts from public CDNs and needs an internet connection for speech recognition.

This is a training aid, not policy. The CSAS and your instructors are the authority.
