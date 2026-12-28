# ClimbAnalytics design system

Look and feel for the ClimbAnalytics product: upload a bouldering clip, get a clear, careful read-out of it. One system serves both the website and the app (same components, responsive).

## Direction

Retro-futuristic, minimal, sharp. Light by default, with a dark theme the person can switch on (Settings, or the toggle in the nav). Dark sections can be used for contrast on long pages. Think instrument panel, not dashboard: lots of empty space, hairline rules, mono labels, one quiet accent colour. The mood is studied from the public look of large data-software sites. No fonts, images, logos or wording are copied.

## Visual foundations

- **Corners are square.** Radius is 0 on buttons, panels, inputs and images. The only rounded shape is the tag pill (`radius-tag`).
- **No shadows, no gradients.** Depth comes from `surface` against `ground` and 1px `line` rules. Overlays use a blurred `surface` bar (the nav) and nothing else.
- **Rules do the layout.** Separate things with a 1px `line`, not boxes inside boxes. Lists are rows with a bottom rule.
- **Light display type.** Headlines are Space Grotesk at weight 300 with tight tracking (`display-xl`, `display`, `heading-1`). Body is Inter. Labels and numbers are IBM Plex Mono.
- **Labels are mono capitals.** Use the `label` style for eyebrows, column heads and status. Small and widely spaced.
- **One accent.** `accent` marks the current item, the main action and one key figure per screen. Amber means exploratory, blue means reference, red means blocking error. Nothing else is coloured.
- **Alternate dark and light sections** on long pages. Dark for the hero and the tool, light for method and reading.
- **Space is generous.** Use `space-6` inside panels, `space-16` between sections on desktop, `space-12` on mobile.
- **Motion is minimal.** Fades under 200ms on hover. Nothing moves by itself. Reduced-motion turns even that off.

## Type

| Role | Style | Family |
| --- | --- | --- |
| Hero | `display-xl` 80/78, 300 | display |
| Section | `display` 56/58, 300 | display |
| Screen title | `heading-1` 36/40, 300 | display |
| Panel title | `heading-2` 24/30 | display |
| Body | `body` 16/24, `body-sm` 14/20 | body |
| Label | `label` 11/14, mono, caps, 1px tracking | mono |
| Data | `data` 13/18, mono | mono |

On mobile cut `display-xl` to 44px and `display` to 36px; keep the rest.

## Layout

12 columns on desktop, 4 on mobile, 24px gutters, 1280px max content width, 24px side margins on mobile. The nav is a floating bar inset from the page edge on desktop and a full-width bar on mobile.

## Components

Button, Nav, Tag, Panel, IndexList, DropZone. See each folder's README and preview. Build further components from these tokens and rules; do not add new colours or radii.

## Honest status styling

The product separates results by how far they can be trusted. Use the tags the same way everywhere: `Available` (accent), `Exploratory` (amber), `Reference` (blue), `Not available` (dashed grey). Since ui-tidy-1228 (DECISIONS.md D-099): each page or section shows ONE status note for the default ("Everything here is exploratory: these measures have not been validated.", linking to the Method page), and an item carries a tag only where its status differs from that default. Hold-based results carry one "Exploratory and unvalidated" line. Provenance ("Corrected by you") is not a status: show it once per block. The full status of every measure stays on the Method page and in the data.

## Content

Plain, short, literal wording. Sentence case. No marketing language. Numbers always carry units in mono.

## Data and overlay

Everything drawn from analysis (footage overlays, charts, heatmaps) uses the `viz-*` tokens and follows these rules, so results look like part of the same product.

- **Overlays sit on video, so they are fixed colours.** Left limbs blue, right limbs orange, trunk white. Detected holds are dashed outlines, route holds solid green, the finish hold a double outline. Contact events are yellow rings with a short mono label. Colours are the same in dark and light themes.
- **Reliability is a shape, not only a colour.** Solid means seen, dotted or dashed means filled across a gap, hollow means unknown. This applies to the skeleton, the timeline and chart bands alike.
- **Never colour alone.** Add a dash pattern, a label or a marker. Blue and orange are used for left and right because they stay distinct for colour-blind viewers.
- **Heat uses one ramp.** Five steps from near-ground to the lightest tint (dark theme) or darkest tint (light theme). Always show the key with plain end labels. Do not add rainbow scales.
- **Charts follow the interface.** Hairline gridlines, mono axis text, square marks, units on every axis, and a status tag on the panel head only when the chart's status differs from the page's default (D-099). A corrected start and end is shaded with the band style and a dashed outline; the chart still shows the whole clip. Series colours come from `viz-trace-1` to `viz-trace-3`.
- **Every overlay has a legend.** Use the legend row from the VideoOverlay preview.
- **Add a token only for something that exists.** New analysis types reuse these tokens first. A new colour needs a reason written here.

## Themes

Light is the default theme and dark is switched on by the person. Both are defined for every colour token. Overlay colours on footage are the same in both because they sit on video. On long pages one section may use the opposite theme for contrast.

## Responsive layout

- **Desktop (1024px and up):** floating Nav bar, 12 columns, content up to 1184px wide.
- **Tablet (600 to 1023px):** same Nav bar; two columns stack to one.
- **Phone (under 600px):** TabBar along the bottom with Clips, Routes, Method and Settings; Upload is a button on Clips. One column, 16px side margins, `display-xl` drops to 44px.
- Tables become stacked rows on a phone. The overlay video always keeps its 16:9 shape at full width.

## Screens and patterns

Every screen has: a mono label line, a light display title, a hairline rule, then panels. Use these screen types:

| Screen | Main parts |
| --- | --- |
| Upload | Display title, DropZone, checks Panel, filming guide section |
| Clips | ClipRow list, Upload button, EmptyState |
| Processing | ProcessingSteps in a Panel, a leave-and-come-back line |
| Route check | HoldPicker with a Panel of counts, Confirm and Reset |
| Clip review | VideoOverlay with PlayerControls, layer switches, measures list with Tags, Timeline, TraceChart, short written lines |
| Routes and Route page | Route list, then Segmented compare mode, Table of attempts, overlaid TraceChart, Banner when attempts cannot be compared |
| Method | IndexList of measures, a Panel per measure with Tag, what it shows and what it cannot say |
| Settings | Panels for appearance, units, storage (progress bar) and data (delete) |

## States

Every screen needs: empty, loading or processing, failed and warning versions. Use EmptyState, ProcessingSteps, and Banner (warn, info, error). A warning never blocks; an error says what failed and offers retry or delete. Destructive actions always use ConfirmDialog.

## Written feedback (may change)

Written lines are short and factual: a measure name, its value in mono and its Tag. This wording style is a design choice that depends on what the back end can produce, and is expected to change when the feedback work is done. Suggestions use a reserved slot that stays hidden until each suggestion has an evidence rule.
