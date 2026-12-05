# Personal Memory Cue Glasses: Caregiver Dashboard UI Spec

Simple, calm, and easy to read. One main screen (**People**) with a sidebar.

Live mockup: https://claude.ai/artifact/MowbmvUCuTQpSjwWVLtPWg

## Design goals

- Simple and uncluttered, with large text and large buttons (at least 44 px tall).
- Calm and trustworthy, because the user is a caregiver managing sensitive information.
- Privacy visible at all times.

## Colour theory

| Role | Colour | Hex | Why |
|---|---|---|---|
| Primary | Deep teal | `#1F6F6B` | Blue-green feels calm and trustworthy. Used for the sidebar, selected card and Save button. |
| Accent (complement) | Warm coral-red | `#B84A35` | Sits opposite teal on the colour wheel, so key actions stand out. Used for "Add a person" and "Delete person". |
| Tint | Soft teal | `#DDEFEC` | Badges and photo backgrounds. |
| Page background | Off-white | `#F4F8F7` | Quiet and low glare. |
| Surface | White | `#FFFFFF` | Cards and forms. |
| Text | Near-black teal | `#1B2B2A` | High contrast. |
| Muted text | Grey-teal | `#4F6361` | Labels and secondary text. |
| Live view background | Dark teal | `#17302F` | Camera panel. |
| Live view highlight | Bright aqua | `#4FD1C5` | Face box and name tag. |

Font: Inter (weights 400, 500, 600, 700).

## Layout

**Sidebar (232 px, teal):** app name, then links to People, Reminders, and Privacy & consent. A privacy note sits at the bottom: "Everything stays on this device. Unknown faces are never saved."

**Header:** the title "People", a one-line description, and the coral "Add a person" button.

**Left column**
1. **Live camera card:** a camera feed with a face box, a name tag, and the reminder text along the bottom. A "Camera on" badge sits at the top.
2. **People list:** one card per enrolled person, with their saved photo, name, relationship, and a cue-level badge (Level 1, 2, or 3). The selected person has a teal outline.

**Right column: Life Card editor**
- Saved photo (96 px) with a "Change photo" button.
- Fields: Preferred name, Relationship, Memory cue.
- "What the wearer will see" preview box.
- "Delete person" (coral text) and "Save changes" (teal button).

## Components

- **Saved photo:** one profile photo per person, shown in the people list and on the Life Card.
- **Live camera:** the webcam stream with the recognised person's box and name. The reminder text appears only when the match is confident.
- **Cue-level badge:** Level 1 is name only, Level 2 is name and relationship, Level 3 adds the memory cue.

## Flask implementation notes

- Saved photo: `<img src="/photo/<person_id>">`, served from a local folder.
- Live camera: an OpenCV loop that sends frames as an MJPEG stream (a route that yields `multipart/x-mixed-replace` frames), shown with `<img src="/video_feed">`.
- Pages and templates: `people.html`, `settings.html`, and `privacy.html` in `templates/`, with shared styles in `static/style.css`.
- The layout is responsive. The columns stack on narrow screens.

## Privacy notes

- The project document suggests deleting enrolment photos after embeddings are created. If a saved photo is kept, store only one profile photo per person, with their consent.
- Delete the photo together with the embeddings, Life Card, and voice clip when a person is deleted.
- Keep the dashboard local-only and do not expose it publicly. Add a login before any use beyond a controlled demo.
- Do not store photos of unknown faces.

## Possible next screens

1. **Reminders:** cue level, text size, speech rate, volume, cooldown, and quiet mode.
2. **Privacy & consent:** consent records, data retention, and a delete-all button.
3. **Add a person:** capture photos, check quality, then create the Life Card.
