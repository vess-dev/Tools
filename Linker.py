#============================================================================================================================================
# linker.py : Take a link as a commandline argument and update the clipboard to hold the formatted links for posting to Discord.
#============================================================================================================================================
# Imports

# Local imports.
import html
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

# Reddit now serves a JavaScript challenge page for scripted requests to the normal post URL, and blocks the .json endpoint,
# so the page HTML no longer contains the og:title / data-url attributes. The post's public Atom feed (append ".rss") still
# returns both the title and the outbound link, so that is what we read instead.
FEED_SUFFIX = ".rss"
# Reddit asks for a descriptive User-Agent rather than a browser one.
REQUEST_HEADERS = {
	"User-Agent": "python:linker:v2.0 (personal Discord link formatter)",
	"Cookie": "over18=1"
}
# How many times to retry the fetch, and how long to wait between attempts.
FETCH_RETRIES = 3
FETCH_RETRY_DELAY = 2.0
# Atom namespace used by the feed.
ATOM_NS = {"a": "http://www.w3.org/2005/Atom"}
# Find the outbound "[link]" anchor in the entry content.
MATCH_LINK = re.compile(r"<a href=\"([^\"]*)\">\s*\[link\]\s*</a>")

#============================================================================================================================================
# Helpers

def feed_url(input_link):
	# Build the Atom feed URL for a post: strip any query/fragment, normalise the trailing slash, append ".rss".
	parts = urllib.parse.urlsplit(input_link)
	path = parts.path.rstrip("/") + "/"
	return urllib.parse.urlunsplit((parts.scheme, parts.netloc, path + FEED_SUFFIX, "", ""))

def fetch_feed(url):
	# Pull the feed XML, retrying a few times on transient failures (rate limits, network hiccups).
	last_error = None
	for attempt in range(FETCH_RETRIES):
		try:
			request = urllib.request.Request(url, headers=REQUEST_HEADERS)
			return urllib.request.urlopen(request).read().decode()
		except (urllib.error.HTTPError, urllib.error.URLError) as error:
			last_error = error
			if attempt < FETCH_RETRIES - 1:
				time.sleep(FETCH_RETRY_DELAY)
	raise SystemExit(f"Could not fetch {url}: {last_error}")

def parse_feed(feed_xml):
	# Return (title, outbound link) from the first entry of the post's feed.
	entry = ET.fromstring(feed_xml).find("a:entry", ATOM_NS)
	if entry is None:
		raise SystemExit("Feed contained no entries.")
	title = entry.findtext("a:title", namespaces=ATOM_NS)
	content = html.unescape(entry.findtext("a:content", default="", namespaces=ATOM_NS))
	link_match = MATCH_LINK.search(content)
	link = link_match.group(1) if link_match else ""
	return title, link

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
	# Pull the post data from its feed.
	page_title, page_link = parse_feed(fetch_feed(feed_url(input_link)))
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
