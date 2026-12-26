# The Brownes and the Robsons

A family history site. Everything readers see comes from plain text files in `content/`. Run `python build.py` (Python 3.11 or later, nothing to install) and open `dist/index.html`.

## Changing things

- **A person:** edit or add a file in `content/people/`. The file name is their id, and `father` and `mother` are other people’s ids. `standing` is `recorded`, `strong` or `lead`.
- **Where a line stops:** anybody in `people/` with a parent missing needs a `[stops]` block with a `status` (`waiting`, `stuck`, `closed` or `open`) and a `why` written for readers. The build stops without one, and also if somebody with both parents still has one. The notes appear on the person’s card, as a small label in the tree, and together on `line-ends.html`.
- **An ancestor who appears twice:** cousins married, so some people are on the tree by two routes. They are drawn in full once. The other place gets a small “again” box that opens the same card.
- **A brother, sister, cousin or anyone else who isn’t a direct ancestor:** add a file to `content/relatives/`, set out like a person’s but with no `branch` or `standing`. Give a `father` or `mother` who already has a file, an ancestor or another relative. `married` is a wife’s married name. Give them a `story` if they have one.
- **How relatives join the tree:** all of this is worked out from `father` and `mother`. A relative gets a small box under the direct ancestor they come down from, inside “other children”, with their own children nested below. Opening one fills in their box and outlines each person on the way to them. Every card says “Direct ancestor” or how the person is related, with the route as links. In a story template, `$route` prints the same links for the story’s `person`.
- **A link to a person in a story:** `[[some words|person-id]]` in chapter text opens their card in the tree. It works for ancestors and relatives.
- **A question, voyage or front-page story:** edit `content/site.toml`.
- **The year map:** when a person is added or a date changes, edit their line in `content/whereabouts.toml`. The build stops if anybody in `people/` is missing from it.
- **A story:** add a file to `content/stories/`, then give its entry in `site.toml` a `file` line. `template` picks the page layout and `look` the styling.
- **Two lives side by side:** `same-ship` uses `[[row]]` entries instead of maps. Each has a `who`: `cecil`, `john` or `both`. A card with `both = true` shows on both sides of the family.
- **Marks on a story’s map:** rendered by `mapkit.py`. Besides `route`, `arrow`, `line` and `names`, a `[[layer]]` can be `move` (a JS-choreographed arrow with optional `start`, `duration`, `caption`, `minor`, `earlier` and `from_front`), `shells` (bursts at `points`, optionally timed with `start` and `caption`), `fire` (rifle fire, `from` one trench `to` the other), `vessel` (warship icons at `points`), `zone` (shaded landing or action area), `deployment` (timed group of marks), `label`, `ellipse`, `crater`, `gas`, `ring` (the place a card is about) or `flag`. All eight scrollytelling map stories, including Milne Bay, are defined declaratively in their `.toml` files. Every card should show something of what it describes. In the war stories an `arrow` is an attack, a `route` is a man or unit on the move, and a `line` is a front with triangles facing `enemy`, or a trench with `trench = true`. `track` is a road or railway being worked on. Routes in one layer that join end to end are drawn one after the other, and every scrollytelling map waits for the camera to settle before playing and offers a Replay control.
- **A map with pins and cards:** `blood-and-dysentery` uses `[[hurt]]` entries. Each needs a `map` (`world` or `front`), a place in longitude and latitude, a `kind` (`shot`, `sick`, `gas`, `killed` or `wrong`), a picture and the `story` it links to. `dx` and `dy` nudge a pin that touches another. `[[mapname]]` adds a place name.
- **The top bar:** every page has Home and a switch between both sides, the Brownes and the Robsons (`menu` in `site.toml` names each). The browser remembers the choice.
- **A ship on the chart:** each voyage has `who`, the full names shown in the list and on the card, a `kind` of drawing (`ship`, `barque`, `steamer` or `liner`) and `at`, the longitude where it sits on its line. `ship`, `image`, `alt` and `caption` are optional. `tools/draw_ships.py` makes the drawings.
- **One side of the family:** `browne.html` and `robson.html` are front pages for relatives on one side, each with its own tree. They are built from the same files. A story’s entry in `site.toml` needs a `side`; a question with no `side` appears on both; a voyage goes by its `branch`.
- **A map in a story:** under `[views]`, name an area as `[plate, west, south, east, north]`. Add `[[layer]]` entries for routes, arrows, lines and place names, using longitude and latitude. Each `[[step]]` says which view and layers to show.
- **A person’s picture:** a `[picture]` block in their file, with `image`, `alt`, `caption`, `credit` and an optional `source` link. If it isn’t a picture of the person, the caption gives its place and date and says what the connection is. The build lists anyone without one.
- **A person’s evidence note:** an `[evidence]` block with a `question`, an `answer` and `sources = [["Label", "https://…"]]`.
- **Pictures:** put them in `static/img/`. Use only pictures that are public domain or that we have permission to use.

## Order of the stories

The front page shows stories in the order they have in `site.toml`, most interesting first. A story ranks high if it has a strong event, a clear thread and good pictures or records. Put a new one where it belongs. A plainer account of one person uses `template = "life"` and `look = "life"` and goes at the bottom of the list.

## What the stories are for

A personal life is the starting point for understanding how people lived in that place and time. Tell everything we know about the person, then bring in the local and general history around them, with real details: prices, work, houses, language, what a term meant. Reasonable inferences from that history are welcome. Say plainly which parts are inference.

## Warts and all

The site is for the family and doesn’t leave out the hard or embarrassing parts: drinking, desertions, separations, illness. Say what the record says and who said it.

## How do we know?

Any step, strand, table row or `[[after]]` section can carry a fold-out note: `know` is the question, `how` the answer (a blank line starts a paragraph), and `see = [["Link text", "roy-file", 58]]` links to a page of an old file. `clip`, `clip_alt` and `clip_credit` add a cutting from the document, saved in `static/img/` as `clip-….jpg`, about 1,100 pixels wide and cropped to the few words that matter. For a note inside a template, add a `[[note]]` with an `id` to the story and put `$note_<id>` in the template. The build stops if a link or picture is missing.

## The old files

`content/papers/` holds copies of the transcripts in `../records/transcripts/`, each with a `[[paper]]` entry in `site.toml`. The transcripts are the masters. Headings must start `## Page N` to be linkable. The copy of Cecil’s file has his daughter’s name replaced, because we don’t know when she died. The two Second World War files are not published.

## Living people

Do not name anyone who may be living, in any text. The build stops if a person’s file has no recorded death and they were born in 1910 or later. If the family has confirmed a death but not the year, say so in a `death` line. It cannot check names typed into stories, so read those before publishing.

## Maps

`tools/make_maps.py` and `tools/make_plates.py` made the files in `static/maps/` from OpenStreetMap, Natural Earth and survey height data. They don’t need running again unless the geography changes. The plates are `oceans`, `channel` (Britain, Ireland and France), `coral-sea`, `anzac`, `trescault`, `somme` and `milne`.

Story layouts: `story` (Milne Bay), `tunneller`, `snake` (Ravenswood, with the safe) `lantern` (Daniel O’Brien), `stansted` (Matilda Robson), `everybody` (the year map), `boards` (Lila, with a programme in the template), `shop` (the Cannings), `pit` (the Robsons), `workshop` (Henry Svendsen), `airman` (William Ross) and `copper` (Mary Ann Thomas, with her route listed in the template). `goats` is the story of the Vivians and Bennetts. `shop`, `pit`, `workshop`, `airman`, `copper` and `goats` are plain chapters: one `[[after]]` block each, with or without a picture. A chapter can also have a short table beside it: `ledger = [["8", "sheep"], …]` with a `ledger_title`. On the lantern man map, `takes` is how many seconds a route draws for and `traced` keeps its bends as given. In chapter text, `[[some words|story-file]]` links to another story. `dispensary` (Nancy Browne) has a large picture at the top from the story’s `[hero]` block, then a step-by-step map, then plain chapters. A new story can reuse any of them by setting `template` and `look` in its file.
