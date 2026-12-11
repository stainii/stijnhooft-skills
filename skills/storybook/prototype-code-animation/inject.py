"""PROTOTYPE, throw away. Puts the code-animation variants into a copy of a built book.

    python3 skills/storybook/prototype-code-animation/inject.py .claude/storybooks/task-93-tim.html

Writes <book>.prototype.html next to the book. Open it, then flip variants with the bar or [ and ].
"""
import pathlib
import sys

here = pathlib.Path(__file__).parent
book = pathlib.Path(sys.argv[1])
html = book.read_text()
css = (here / "prototype.css").read_text() + (here / "presenter.css").read_text() + (here / "r.css").read_text()
js = (here / "prototype.js").read_text() + "\n" + (here / "presenter.js").read_text() + "\n" + (here / "r.js").read_text()
out = html.replace("</head>", f"<style>{css}</style></head>", 1)
idx = out.rindex("</body>")
out = out[:idx] + f"<script>{js}</script>" + out[idx:]
dest = book.with_suffix(".prototype.html")
dest.write_text(out)
print(dest.resolve())
