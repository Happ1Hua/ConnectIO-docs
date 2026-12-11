"""Check internal links and every llms.txt route against the rendered Pages site."""
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import unquote, urljoin, urlsplit

root = Path('_site')
base = 'https://happ1hua.github.io/ConnectIO-docs/'


class Links(HTMLParser):
    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ('href', 'src') and value:
                self.urls.append(value)


def check(source, href):
    url = urlsplit(urljoin(base + source, href))
    if url.netloc.lower() != 'happ1hua.github.io':
        return
    route = unquote(url.path).removeprefix('/ConnectIO-docs/')
    target = root / route
    if target.is_dir():
        target /= 'index.html'
    if not target.is_file():
        raise ValueError(f'{source}: {href}')


for page in root.rglob('*.html'):
    links = Links()
    links.urls = []
    links.feed(page.read_text())
    for url in links.urls:
        check(page.relative_to(root).as_posix(), url)
for file in ('llms.txt', 'Skills.md'):
    for url in re.findall(r'\]\(([^)]+)\)', (root / file).read_text()):
        check(file, url)
