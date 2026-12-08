"""Build index.html from tools/editor-template.html. Run: python3 -I tools/build.py (from the repo root)."""
import base64, json, os, re
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(R, "tools")
t = open(os.path.join(T, "editor-template.html"), encoding="utf-8").read()
font = base64.b64encode(open(os.path.join(T, "Ronzino-Medium.otf"), "rb").read()).decode()
logo = re.sub(r'fill="#000F2E"', 'fill="currentColor"', open(os.path.join(T, "logo-navy.svg"), encoding="utf-8").read().strip())
stars = re.sub(r'fill="#000F2E"', 'fill="currentColor"', open(os.path.join(T, "stars-navy.svg"), encoding="utf-8").read().strip())
ext = json.load(open(os.path.join(T, "media-ext.json")))
hidden = logo.replace("<svg ", '<svg aria-hidden="true" ', 1)
t = t.replace("__RONZINO__", font).replace("__LOGO_END__", hidden)
t = t.replace("__LOGO_SMALL_JS__", json.dumps(hidden).replace("<", "\\u003c"))
t = t.replace("__MEDIA_EXT__", json.dumps(ext, separators=(",", ":")))
t = t.replace("__LOGO__", logo.replace("<svg ", '<svg class="logo" role="img" aria-label="EuropaWin" ', 1))
t = t.replace("__STARS__", stars.replace("<svg ", '<svg class="stars" aria-hidden="true" ', 1))
t = t.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', "")
left = re.findall(r"__[A-Z_]+__", re.sub(r"base64,[A-Za-z0-9+/=]+", "", t))
assert not left, left
cut = t.index("</style>") + len("</style>")
page = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
        '<meta name="robots" content="noindex">\n' + t[:cut] + "\n</head>\n<body>\n" + t[cut:] + "\n</body>\n</html>\n")
assert "—" not in page, "em dash"
open(os.path.join(R, "index.html"), "w", encoding="utf-8").write(page)
print(len(page) // 1024, "KB")
