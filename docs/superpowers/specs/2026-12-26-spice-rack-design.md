# Spice Rack: design

Date: 2026-12-26

## Intent

A small personal web app for one household to keep track of which spices are
in the kitchen, how much of each is left, and what needs to be bought. It is
used almost entirely on a phone while standing at the spice shelf, so every
common action has to be one or two taps. A desktop browser is used rarely, to
look things over.

## Goals

- See every spice with its container size and how much is left.
- Add a spice in a few keystrokes: type part of the name, tap a suggestion,
  pick a size.
- Update how much is left with a single tap.
- See at a glance what is running low, and get those onto a shopping list.
- Start with one `docker compose up -d` on a QNAP NAS, next to Mealie.

## Non-goals (not in this version)

- Picture recognition of spice jars.
- Mealie integration (matching ingredients, pushing to Mealie's shopping list).
- A location field for each spice.
- Push, email or any other notification outside the web page.
- Multiple user accounts, a login page, password reset.
- More than one container of the same spice.
- Quantities by weight or percentage.
- Shopping list items that are not spices.

## Anti-goals

- Anything that makes adding or updating slower than a couple of taps:
  multi-step forms, required fields beyond name and size, confirmation
  dialogs on level changes.
- A build step or second container that makes it harder to run on the NAS.

## Constraints

- Runs on a QNAP NAS through Docker Compose. New compose networks fail on
  that QNAP, so the service uses `network_mode: bridge` and publishes a port.
- Reached on the home LAN and over Tailscale. Not exposed to the internet.
- Code lives in its own private repo on the owner's personal GitHub account.

## Approaches considered

1. **One Python container, server-rendered pages, SQLite file (chosen).**
   FastAPI serves HTML templates; HTMX swaps small pieces of the page so a
   tap on a level button updates in place without a reload. Data is a single
   SQLite file in a mounted folder. One container, no build step, easy to
   back up by copying one file.
2. **Separate frontend app (React or similar) plus a JSON API.** Nicer for a
   large interactive app, but adds a Node build and a lot of code for a
   two-screen tool.
3. **Same as 1 with Postgres.** Adds a second container and credentials with
   no benefit for one user and a few hundred rows.

The owner approved approach 1.

## What was decided with the owner

- **Level** is one of four values: Full, Half, Low, Out. Set by one tap.
- **Size** is one of Small, Medium, Large and describes the container
  currently on the shelf. It also helps find the jar.
- **One row per spice.** Names are unique, compared without regard to case
  or surrounding spaces. Trying to add a name that exists takes the user to
  the existing row instead of creating a second one.
- **Autocomplete** suggestions come from the user's own spices plus a
  built-in catalog of common spices, herbs, blends and seasonings. The
  catalog should be large (target 250 or more names), compiled from web
  research. Names not in the catalog can still be typed and added.
- **Shopping list** lives inside this app.
  - Setting a spice to Out adds it to the list automatically.
  - Setting a spice to Low does not add it. It appears in a "running low"
    notice on the main page with a one-tap "Add to list" button.
  - Checking an item off the list means it was bought: the item leaves the
    list and the spice is set to Full.
- **Running low notice** is shown inside the web app only.
- **Login** is the browser's built-in username and password prompt (HTTP
  Basic), one account, with the username and password supplied through
  environment variables in the compose setup.
- **Phone first.** Layout is designed for a narrow screen with large tap
  targets, and must remain usable on desktop.

## Screens

Main screen (the "Spices" tab):

```
┌──────────────────────────────┐
│ [ Add or find a spice...   ] │
│ ⚠ 3 running low  [View]      │
├──────────────────────────────┤
│ Cumin            Large       │
│ [Full] [Half] [Low*] [Out]   │
│ Smoked paprika   Small       │
│ [Full*] [Half] [Low] [Out]   │
├──────────────────────────────┤
│  Spices  │  Shopping list (2)│
└──────────────────────────────┘
```

- The box at the top filters the user's own spices as they type and, below
  those, suggests catalog names the user does not have yet. Tapping a
  catalog suggestion (or choosing "Add '<typed text>'") asks only for a size
  and creates the spice at Full.
- Each row shows name, size, and the four level buttons with the current
  one highlighted. Tapping a row's name opens a small edit view: rename,
  change size, delete (delete asks for confirmation).
- The running low notice counts spices at Low or Out. "View" filters the
  list to those; each Low row there shows "Add to list" unless it is
  already on the list.

Shopping list tab: a checklist of spice names with their size. Checking one
marks it bought. Each item also has a "remove" control that takes it off the
list without changing the spice's level.

## Builder's calls made in this document

These were not discussed with the owner. They are sensible defaults and the
owner can change any of them.

- Project and repo name: `spice-rack`.
- Published port: `9926` (Mealie is on 9925), configurable through an
  environment variable.
- The compose file builds the image from the repo (`build: .`) instead of
  pulling a published image.
- Credentials come from `SPICE_USER` and `SPICE_PASSWORD` in a `.env` file
  next to the compose file. A `.env.example` is committed; `.env` is
  git-ignored. The app refuses to start if either is missing or empty.
- One unauthenticated `/healthz` endpoint exists for the container health
  check. Everything else requires the login.
- The SQLite file lives in `./data` next to the compose file, mounted into
  the container. Tables are created on first start. No migration tool.
- The catalog ships as a plain text or JSON file in the repo and is read at
  startup; it is not stored in the database.
- Spices are listed alphabetically.
- Setting a spice that is on the shopping list back to Full or Half by hand
  removes it from the list. Setting it to Low leaves it on the list.
- Setting a spice to Out always makes sure it is on the list, including when
  it was taken off earlier with "remove". Being on the list is a yes/no fact
  about a spice; a spice is never listed twice.
- Checking off works the same for any listed spice whatever its level: it
  goes to Full and leaves the list. No purchase history is kept.
- New spices start at Full.
- The add step shows three buttons, Small, Medium and Large, with none
  preselected. Tapping one creates the spice, so size costs a single tap.
- For uniqueness, names are compared after trimming, collapsing runs of
  spaces to one, and ignoring case. The name is displayed as it appears in
  the catalog, or as typed when it is not a catalog name.
- Password checking uses a constant-time comparison. No lockout or delay.
- The catalog is curated by the builder from general knowledge and web
  research; spice names carry no licence concerns.
- HTMX is vendored into the repo as a static file so the app works without
  internet access.
- No custom JavaScript framework; small inline scripts only where HTMX
  cannot do the job.
- Automated tests (pytest) cover the rules above: unique names, level
  changes, shopping list behaviour, login required, autocomplete results.
- A short README covers first start, changing the password, backing up the
  data file, and deploying as a stack on the QNAP.

## Left to the builder

- File layout, template structure, styling details, exact route names.
- The exact catalog contents, as long as it is broad and free of duplicates.
- Python version and dependency versions (use current stable releases).

## Later wishes to keep the door open for

- Mealie: match spices to Mealie foods and push the shopping list to Mealie.
  Keeping catalog names conventional (singular, common English names) makes
  later matching easier. No code or schema for this now.
- Picture recognition: add a spice by photographing the jar.
- A location for each spice.
