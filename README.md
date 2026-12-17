# Church Presenter

Free Bible verse and song display for churches. Show verses in **two languages** (for example Telugu
and English), songs with a second language, and your own image or video backgrounds on a second screen
(projector or TV over HDMI). One person runs the controls on the laptop; the congregation sees the output screen.

**Version 1.0.1** (see [CHANGELOG](CHANGELOG.md)) - Windows, Python 3.10+, PySide6.

## Features
- Pick Book, Chapter and Verse (from - to) from dropdowns, or type `Jn 3:16-18`. Browse books in a grid.
- Two Bibles at once: Bible 1 on top, Bible 2 below (or side by side). The reference is shown once.
- Songs: number, name, Language 1 and Language 2 lyrics; each stanza is a slide card.
- Backgrounds: images and looping videos, with a darken slider so text stays readable.
- Text colors for language 1, language 2 and the reference; text shrinks to fit.
- Black screen and Clear text buttons. Output fullscreen on the screen you choose.

## Get Bibles (and credit)
Bible XML files come from the **[Beblia / Holy-Bible-XML-Format](https://github.com/Beblia/Holy-Bible-XML-Format/tree/master)**
project on GitHub (see also [beblia.com](https://beblia.com)). Many thanks to Beblia for sharing them.

1. Download the translations you want from that page.
2. In the app: **Bible tab -> Import Bible XML...**. Or put the files in a folder named `bibles` next to the program
   (next to `main.py`, or next to `ChurchPresenter.exe`), or in `ChurchPresenter\bibles` inside your user folder, and
   start the app. Each file is imported once.

Bible text is **not** included in this repository. Many translations are copyrighted, so please check the license
of each translation before using it in your church.

## Run
```
pip install -r requirements.txt
python main.py
```
Windows .exe: double-click `build_windows.bat` (needs Python). The program appears in `dist`.
Bible files are **not** packed into it: keep a `bibles` folder next to `ChurchPresenter.exe`.

## First use
1. Import your Bibles, choose Bible 1 and Bible 2.
2. Backgrounds tab: add images or videos and click one.
3. Songs tab: **Add song**, paste the lyrics, leave a blank line between slides.
4. Plug in the projector, choose its screen in the **Output** box, click **Open output**.

Your songs, Bibles and backgrounds are stored in the `ChurchPresenter` folder in your user folder.
If something goes wrong, details are saved in `ChurchPresenter/error.log`.

## Tests
```
pip install pytest
python -m pytest
```

## Support
This app is free. If it helps your church, you can [buy me a coffee](https://buymeacoffee.com/karthikperka11). Thank you!

## Credits and license
- Bible XML files: [Beblia / Holy-Bible-XML-Format](https://github.com/Beblia/Holy-Bible-XML-Format/tree/master) ([beblia.com](https://beblia.com)).
- Built with Python and [Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/), which is LGPL licensed.
- This app: MIT License (see [LICENSE](LICENSE)).
