# Changelog

## 1.0.1 - 2026-12-18
Fixes from the second code audit.

- Up/Down in the verse list now moves from the verse that is shown (it used to start again from verse 1).
- The .exe build no longer packs Bible files inside the program. A `bibles` folder next to `ChurchPresenter.exe`
  is now read (before, only a temporary folder was looked at).
- The window opens first and Bibles in the `bibles` folder import after that. Files that fail are listed in one
  message and are not tried again until the file changes.
- Closing the output window with its X now resets the Open / Close output button.
- Window tests added (`tests/test_window.py`). Removed an unused function.

## 1.0.0 - 2026-12-16
First release.

- Bible: Book / Chapter / Verse dropdowns, reference search (`Jn 3:16-18`), book picker.
- Two Bibles at once, shown up and down (or side by side), reference shown once.
- Songs with an optional number and a second language, shown as slide cards.
- Image and video backgrounds; separate text colors for language 1, language 2 and the reference.
- Output goes fullscreen on the second (HDMI) screen; Black and Clear text buttons.
- Imports Beblia, Zefania and OSIS Bible XML files. Files in the `bibles` folder are imported on first start.
- About tab with credit to Beblia (Holy-Bible-XML-Format) and a support link.
- Safety fixes from the code audit: screen list follows the real screens, ambiguous short book names
  are not guessed, Psalm titles (verse 0) are kept, OSIS milestone verses import, importing a Bible
  is all-or-nothing, a Bible with the same name asks before replacing, mismatched song slides warn,
  unplayable videos show a message, errors show in a box and are saved to `error.log`.
- Parser tests in `tests/`.
