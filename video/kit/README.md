# Motion kit: product-demo films of a real page

Reusable for every episode of the series. An episode films a real, built page (a dashboard, a data story) the
way a screen-recorded product demo is edited: camera moves through the live page, a cursor that clicks, drags,
hovers and types, a focus ring that tracks an element, captions, an end card and sound. Nothing is mocked: the
page's own code handles every interaction, so every state on screen is one the page really reaches.

| File | What it does |
|---|---|
| `kit.css` | The film's look: stage, app window, captions, cursor, focus ring, end card. Brand values are the `--k-*` variables at the top. |
| `kit.js` | The engine: camera (scroll + zoom, eased), window layouts, cursor and input, captions, rings, inner scrolling, end card, sound cues. |
| `render.py` | Deterministic renderer: serves the project locally, steps Playwright's page clock one frame at a time (timers, `requestAnimationFrame`, CSS animations included), captures each frame, encodes H.264. |
| `audio.py` | Music bed and UI sound, synthesised in numpy; clicks, keys and large camera moves come from the render itself. |

## Making the next episode

1. Copy `video/episode.html` and `video/episode.js` and point `src` at the new project's page.
2. Write the timeline with the API at the top of `kit.js`. Use the page's real controls: `k.cursor` to an element, then `k.click`; `k.down`/`k.up` to drag a slider; `k.type` into a field; `k.tap` + `k.key(t, "ArrowDown")` for native selects, whose popups can't be filmed.
3. Read every number in a caption from the ledger (`DATA.claims`), never type it.
4. `python video/build_motion.py --stills` for one frame per caption; fix framing; then the full render.

Rules the kit keeps: one accent colour, captions short enough for two lines, camera moves under about a second, and a
visual change every one to three seconds.
