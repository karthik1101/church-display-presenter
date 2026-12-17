"""Version, credits and links shown in the About tab."""
__version__ = "1.0.1"
APP_NAME = "Church Presenter"

BEBLIA_URL = "https://github.com/Beblia/Holy-Bible-XML-Format/tree/master"
DONATE_URL = "https://buymeacoffee.com/karthikperka11"
REPO_URL = ""   # put your GitHub page here after you upload; it then shows in the About tab


def about_html() -> str:
    repo = f'<p>Source code and updates: <a href="{REPO_URL}">{REPO_URL}</a></p>' if REPO_URL else ""
    return (
        f"<h2>{APP_NAME} v{__version__}</h2>"
        "<p>Free Bible verse and song display for churches: two Bible languages, songs and "
        "image or video backgrounds on a second screen.</p>"
        "<h3>Get more Bibles</h3>"
        f'<p>Free Bible XML files in many languages are shared by the '
        f'<a href="{BEBLIA_URL}">Beblia / Holy-Bible-XML-Format</a> project on GitHub. '
        "Many thanks to Beblia for making them available.</p>"
        "<p>Download a file there, then use <b>Bible tab &rarr; Import Bible XML...</b>. "
        "Please check the license of each translation before you use it in your church.</p>"
        "<h3>Support</h3>"
        f'<p>This app is free. If it helps your church, you can '
        f'<a href="{DONATE_URL}">buy me a coffee</a>. Thank you!</p>'
        f"{repo}"
        "<p>Built with Python and Qt (PySide6).</p>"
    )
