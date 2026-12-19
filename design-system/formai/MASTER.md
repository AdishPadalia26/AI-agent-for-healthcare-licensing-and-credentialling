# FormAI design system

Product: credentialing workspace that turns a provider document into a completed PDF form.
Visitor's job: get a form filled, verify what the AI did, and submit it.
Idea: a calm review workspace where every value can be traced to its place on the form.

## Tokens

Defined once in `frontend/src/app/globals.css`, with light and dark values. Components use token classes only.

| Token | Role |
| --- | --- |
| background, surface, surface-2 | Page and raised layers |
| foreground, muted | Text |
| border, border-strong | Dividers and control outlines |
| primary, primary-hover, primary-fg | Clinical blue actions, links, focus |
| accent | Teal, reviewed values only |
| ok, ok-wash | Green: auto-filled, approved |
| warn, warn-wash | Amber: needs review |
| blank, blank-wash | Gray: blank |
| danger, danger-wash | Red: error, rejected |

State color always appears with a label, an icon, or a distinct border style.

## Type

Plus Jakarta Sans only. 16px body. Tabular numerals for IDs, dates, and confidence.

## Shape and motion

Radius 8, 12, 20px, pills on controls. 4/8px spacing. Two shadow levels. Motion 150 to 250ms, removed under `prefers-reduced-motion`.

## Components

`Button`, `ButtonLink`, `StatePill`, `Skeleton`, `EmptyState`, `ErrorState`, `ConfirmDialog`, `Drawer`, `SplitPane`, `PdfWorkspace`.

## Direction

Airy clinical blue from the user's reference images: white rounded cards on soft blue-gray, pill navigation and buttons, Plus Jakarta Sans. Patterns only, nothing copied. The sidebar became a top pill bar, because there are at most four destinations.

## Defaults in use

Brand FormAI, bulk accept threshold 80%. No new packages: `Drawer` and `ConfirmDialog` use the native `dialog` element.
