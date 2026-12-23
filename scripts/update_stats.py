"""Draws the stats picture for the profile README from the GitHub search API.

Every pull request by USER to a repository owned by ORG is one dot on that product's line:
green when it is merged, hollow while it is in review. Backports and closed ones are left out.
Runs daily from .github/workflows/stats.yml. Only reads public data.
"""

import json
import os
import re
import urllib.parse
import urllib.request

USER = "MauliMogal"
ORG = "frappe"
ASSETS = os.path.join(os.path.dirname(__file__), "..", "assets")

NAMES = {
	"crm": "CRM",
	"suite": "Suite",
	"helpdesk": "Helpdesk",
	"erpnext": "ERPNext",
	"hrms": "HR",
	"lms": "Learning",
	"frappe": "Framework",
	"frappe-ui": "Frappe UI",
	"lms_docs": "Docs",
}
THEMES = {
	"dark": {"ink": "#ffffff", "soft": "#9198a1", "line": "#3d444d", "dot": "#43ac79", "ring": "#9198a1", "bg": "#0d1117"},
	"light": {"ink": "#171717", "soft": "#59636e", "line": "#d1d9e0", "dot": "#369768", "ring": "#59636e", "bg": "#ffffff"},
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"


def search(query: str) -> list[dict]:
	items, page = [], 1
	while True:
		url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
			{"q": query, "per_page": 100, "page": page, "sort": "created", "order": "asc"}
		)
		req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
		if token := os.environ.get("GITHUB_TOKEN"):
			req.add_header("Authorization", f"Bearer {token}")
		with urllib.request.urlopen(req) as resp:
			data = json.load(resp)
		items += data["items"]
		if len(items) >= data["total_count"] or not data["items"]:
			return items
		page += 1


def count(prs: list[dict]) -> list[tuple[str, int, int]]:
	"""Returns (product, merged, in review), most merged first."""
	products: dict[str, list[int]] = {}
	for pr in prs:
		if re.search(r"\(backport #\d+\)", pr["title"]):
			continue
		merged = bool(pr.get("pull_request", {}).get("merged_at"))
		if not merged and pr["state"] != "open":
			continue
		repo = pr["repository_url"].rsplit("/", 1)[1]
		name = NAMES.get(repo, repo.replace("-", " ").replace("_", " ").title())
		products.setdefault(name, [0, 0])[0 if merged else 1] += 1
	return sorted(((n, m, o) for n, (m, o) in products.items()), key=lambda r: (-r[1], -r[2], r[0]))


def number(value: int, x: float, y: float, color: str, digits: dict) -> str:
	out = []
	for ch in str(value):
		out.append(f'<path fill="{color}" transform="translate({x:g} {y:g})" d="{digits[ch]["d"]}"/>')
		x += digits[ch]["w"] + 1
	return "".join(out)


def draw(rows: list[tuple[str, int, int]], theme: str, phone: bool, digits: dict) -> str:
	c = THEMES[theme]
	width = 440 if phone else 880
	left, top = (0, 124) if phone else (296, 16)
	track, row_h = left + 96, 36
	height = max(104, top + row_h * (len(rows) - 1) + 24)
	merged, review = sum(r[1] for r in rows), sum(r[2] for r in rows)

	def label(x, y, s, color, size=16):
		return f'<text x="{x:g}" y="{y:g}" fill="{color}" font-family="{FONT}" font-size="{size}">{s}</text>'

	parts = [
		number(merged, 0, 52, c["ink"], digits),
		f'<circle cx="5" cy="79" r="5" fill="{c["dot"]}"/>',
		label(18, 84.5, "merged", c["soft"]),
		number(review, 120, 52, c["soft"], digits),
		f'<circle cx="125" cy="79" r="4" fill="none" stroke="{c["ring"]}" stroke-width="2"/>',
		label(138, 84.5, "in review", c["soft"]),
	]
	for i, (name, m, o) in enumerate(rows):
		y = top + row_h * i
		step = min(28, (width - 12 - track) / max(m + o - 1, 1))
		parts.append(label(left, y + 5.5, name, c["ink"]))
		parts.append(f'<path fill="{c["line"]}" d="M{track} {y - 1}H{width}v2H{track}z"/>')
		for n in range(m + o):
			x = track + 5 + step * n
			if n < m:
				parts.append(f'<circle cx="{x:g}" cy="{y}" r="5" fill="{c["dot"]}"/>')
			else:
				parts.append(f'<circle cx="{x:g}" cy="{y}" r="4" fill="{c["bg"]}" stroke="{c["ring"]}" stroke-width="2"/>')
	title = f"{merged} changes merged and {review} in review across Frappe products"
	return (
		f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
		f'role="img" aria-label="{title}"><title>{title}</title>{"".join(parts)}</svg>\n'
	)


def main():
	rows = count(search(f"author:{USER} type:pr org:{ORG}"))
	if not rows:
		print("No pull requests found, keeping the current picture")
		return
	with open(os.path.join(ASSETS, "digits.json")) as f:
		digits = json.load(f)
	for theme in THEMES:
		for phone in (False, True):
			name = f"stats-{theme}{'-phone' if phone else ''}.svg"
			with open(os.path.join(ASSETS, name), "w") as f:
				f.write(draw(rows, theme, phone, digits))
	print("Drawn:", rows)


if __name__ == "__main__":
	main()
