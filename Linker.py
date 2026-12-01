#============================================================================================================================================
# linker.py : Take a link as a commandline argument and update the clipboard to hold the formatted links for posting to Discord.
#============================================================================================================================================
# Imports

# Local imports.
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

# Installed imports.
import pyperclip

#============================================================================================================================================
# Constants

# Reddit serves a JavaScript challenge page for scripted requests to the normal post URL and blocks the .json endpoint, so the
# page HTML is no use. The title comes from Reddit's public oEmbed endpoint. The outbound link of a link post is not in the
# oEmbed data, so it is read from the post's Atom feed (append ".rss") when Reddit serves it; that feed has been returning 404,
# so it is treated as optional.
OEMBED_URL = "https://www.reddit.com/oembed?url="
FEED_SUFFIX = ".rss"
# Reddit asks for a descriptive User-Agent rather than a browser one.
REQUEST_HEADERS = {
	"User-Agent": "python:linker:v2.1 (personal Discord link formatter)",
	"Cookie": "over18=1"
}
# How many times to retry a fetch, and how long to wait between attempts. Only network errors and 5xx responses are retried:
# unauthenticated requests are limited to about one a minute, so retrying a 404 or 429 just turns it into a 429.
FETCH_RETRIES = 3
FETCH_RETRY_DELAY = 2.0
FETCH_TIMEOUT = 15
# Atom namespace used by the feed.
ATOM_NS = {"a": "http://www.w3.org/2005/Atom"}
# Find the outbound "[link]" anchor in the entry content.
MATCH_LINK = re.compile(r"<a href=\"([^\"]*)\">\s*\[link\]\s*</a>")

#============================================================================================================================================
# Helpers

def post_url(input_link):
	# Strip any query/fragment from the post link and normalise the trailing slash.
	parts = urllib.parse.urlsplit(input_link)
	path = parts.path.rstrip("/") + "/"
	return urllib.parse.urlunsplit((parts.scheme, parts.netloc, path, "", ""))

def fetch(url):
	# Pull a URL as text, retrying a few times on transient failures (network hiccups, server errors).
	for attempt in range(FETCH_RETRIES):
		try:
			request = urllib.request.Request(url, headers=REQUEST_HEADERS)
			return urllib.request.urlopen(request, timeout=FETCH_TIMEOUT).read().decode()
		except (urllib.error.URLError, TimeoutError) as error:
			client_error = isinstance(error, urllib.error.HTTPError) and error.code < 500
			if client_error or attempt == FETCH_RETRIES - 1:
				raise
			time.sleep(FETCH_RETRY_DELAY)

def fetch_title(input_link):
	# Return the post title from the oEmbed endpoint.
	url = OEMBED_URL + urllib.parse.quote(post_url(input_link), safe="")
	try:
		return json.loads(fetch(url))["title"]
	except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as error:
		raise SystemExit(f"Could not fetch the post title from {url}: {error!r}")

def fetch_link(input_link):
	# Return the outbound link from the first entry of the post's feed, or "" for a self post or when the feed is unavailable.
	url = post_url(input_link) + FEED_SUFFIX
	try:
		entry = ET.fromstring(fetch(url)).find("a:entry", ATOM_NS)
	except (urllib.error.URLError, TimeoutError, ET.ParseError) as error:
		print(f"Note: could not read the post feed ({error}), so an outbound link was not looked up.", file=sys.stderr)
		return ""
	if entry is None:
		return ""
	content = html.unescape(entry.findtext("a:content", default="", namespaces=ATOM_NS))
	link_match = MATCH_LINK.search(content)
	return link_match.group(1) if link_match else ""

def format_clipboard(input_link, page_title, page_link):
	# Build out the clipboard string. Only add the outbound link when it points somewhere other than Reddit (i.e. not a self post).
	clipboard_text = ""
	clipboard_text += "<" + input_link + ">\n"
	link_host = urllib.parse.urlsplit(page_link).netloc
	if page_link and not link_host.endswith("reddit.com"):
		clipboard_text += "<" + page_link + ">\n"
	clipboard_text += "```" + page_title + "```"
	return clipboard_text

#============================================================================================================================================
# Main

def main(input_link):
	# Pull the post title, and the outbound link when it is available.
	page_title = fetch_title(input_link)
	page_link = fetch_link(input_link)
	clipboard_text = format_clipboard(input_link, page_title, page_link)
	# Debug print message to see progress.
	print()
	print(clipboard_text)
	# Update the clipboard with the formatted text.
	pyperclip.copy(clipboard_text)
	return

#============================================================================================================================================
# Run

if __name__ == "__main__":
	main(sys.argv[1])
	sys.exit(0)

#============================================================================================================================================
