"""Works cited by each Wikipedia article used in the engagements data, from the article wikitext."""
from pathlib import Path
import json
import re
import time
import urllib.parse
import urllib.request
import urllib.error
import pandas as pd

project = Path(__file__).resolve().parents[2]
wikipedia = project / 'data/wikipedia'
cache = Path('/tmp/wikipedia_wikitext')
cache.mkdir(exist_ok=True)
articles = pd.read_csv(wikipedia / 'wikipedia_engagements.csv')


def wikitext(title):
    path = cache / (re.sub(r'[^A-Za-z0-9]+', '_', title) + '.json')
    if not path.exists():
        query = urllib.parse.urlencode(dict(action='parse', page=title, prop='wikitext', format='json', formatversion=2, redirects=1))
        request = urllib.request.Request(f'https://en.wikipedia.org/w/api.php?{query}', headers={'User-Agent': 'Great Sioux Nation research data build (contact: economic-historian.com)'})
        for attempt in range(6):
            try:
                path.write_bytes(urllib.request.urlopen(request, timeout=30).read())
                break
            except urllib.error.HTTPError as error:
                if error.code != 429:
                    raise
                time.sleep(10 * (attempt + 1))
        time.sleep(0.5)
    return json.loads(path.read_text())['parse']['wikitext']


def templates(text):
    found = []
    for start in [match.start() for match in re.finditer(r'\{\{', text)]:
        depth, position = 0, start
        while position < len(text) - 1:
            pair = text[position:position + 2]
            if pair == '{{':
                depth += 1
                position += 2
            elif pair == '}}':
                depth -= 1
                position += 2
                if depth == 0:
                    found.append((start, position, text[start + 2:position - 2]))
                    break
            else:
                position += 1
    return found


def fields(body):
    parts, depth, current = [], 0, ''
    for character in body:
        if character in '{[':
            depth += 1
        elif character in '}]':
            depth -= 1
        if character == '|' and depth == 0:
            parts.append(current)
            current = ''
        else:
            current += character
    parts.append(current)
    name = parts[0].strip().lower()
    named, positional = {}, []
    for part in parts[1:]:
        if '=' in part and re.match(r'^\s*[\w-]+\s*=', part):
            key, value = part.split('=', 1)
            named[key.strip().lower()] = value.strip()
        else:
            positional.append(part.strip())
    return name, named, positional


def plain(value):
    value = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', value or '')
    value = re.sub(r'\[https?://\S+\s([^\]]*)\]', r'\1', value)
    value = re.sub(r"''+", '', value)
    value = re.sub(r'\{\{[^{}]*\}\}', '', value)
    return re.sub(r'\s+', ' ', value).strip()


def authors(named):
    names = []
    for index in [''] + [str(number) for number in range(1, 10)]:
        last = named.get(f'last{index}') or named.get(f'surname{index}')
        first = named.get(f'first{index}') or named.get(f'given{index}')
        whole = named.get(f'author{index}')
        if last:
            names.append((plain(last), plain(first or '')))
        elif whole:
            names.append((plain(whole), ''))
    return names


infobox_names = ('infobox', 'campaignbox')
rows = []
for article in articles.itertuples():
    title = urllib.parse.unquote(article.url.rsplit('/wiki/', 1)[1]).replace('_', ' ')
    text = wikitext(title)
    spans = templates(text)
    infobox_spans = [(start, end) for start, end, body in spans if body.strip().lower().startswith('infobox')]
    lead_end = text.find('\n==')
    excluded_sections = [(match.start(), (re.search(r'\n==[^=]', text[match.end():]) or re.search(r'$', text[match.end():])).start() + match.end())
                         for match in re.finditer(r'\n==\s*(Further reading|External links|See also)\s*==', text, flags=re.IGNORECASE)]
    template_starts = []
    for start, end, body in spans:
        name, named, positional = fields(body)
        if not (name.startswith('cite') or name in ('citation', 'sfn', 'sfnp', 'harvnb', 'harvp', 'harv', 'sfnm')):
            continue
        if any(section_start <= start < section_end for section_start, section_end in excluded_sections):
            continue
        template_starts.append(start)
        location = 'body'
        if any(box_start <= start < box_end for box_start, box_end in infobox_spans):
            location = 'infobox'
        elif lead_end == -1 or start < lead_end:
            location = 'lead'
        if name.startswith('sfn') or name.startswith('harv'):
            numbers = [value for value in positional if re.fullmatch(r'\d{4}[a-z]?|n\.d\.', value)]
            people = [value for value in positional if value not in numbers]
            pages = named.get('p') or named.get('pp') or named.get('page') or named.get('pages') or ''
            rows.append(dict(wikipedia_id=article.wikipedia_id, article=article.title, location=location, kind='short',
                             author_last=people[0] if people else '', authors='; '.join(people), year=numbers[0] if numbers else '',
                             title='', container='', publisher='', url='', pages=plain(pages)))
            continue
        names = authors(named)
        date = named.get('year') or named.get('date') or ''
        year_match = re.search(r'\b(1[5-9]\d\d|20\d\d)\b', date)
        rows.append(dict(
            wikipedia_id=article.wikipedia_id, article=article.title, location=location, kind=name,
            author_last=names[0][0] if names else '',
            authors='; '.join(', '.join(part for part in name_pair if part) for name_pair in names) or plain(named.get('editor') or named.get('editor-last') or ''),
            year=year_match.group(1) if year_match else '',
            title=plain(named.get('title', '')),
            container=plain(named.get('journal') or named.get('work') or named.get('website') or named.get('newspaper') or named.get('magazine') or ''),
            publisher=plain(named.get('publisher', '')),
            url=named.get('url', ''),
            pages=plain(named.get('page') or named.get('pages') or ''),
        ))
    for match in re.finditer(r'<ref(?:\s[^>/]*)?>(.*?)</ref>', text, flags=re.DOTALL):
        content = match.group(1)
        if '{{' in content and any(match.start() <= start < match.end() for start in template_starts):
            continue
        reference_text = plain(content)
        if not reference_text:
            continue
        location = 'body'
        if any(box_start <= match.start() < box_end for box_start, box_end in infobox_spans):
            location = 'infobox'
        elif lead_end == -1 or match.start() < lead_end:
            location = 'lead'
        rows.append(dict(wikipedia_id=article.wikipedia_id, article=article.title, location=location, kind='reference text',
                         author_last='', authors='', year='', title=reference_text, container='', publisher='', url='', pages=''))

references = pd.DataFrame(rows)
full = references.loc[references.kind.ne('short') & references.author_last.ne('')]
lookup = full.drop_duplicates(['wikipedia_id', 'author_last', 'year']).set_index(['wikipedia_id', 'author_last', 'year'])
short = references.kind.eq('short')
for column in ['authors', 'title', 'container', 'publisher', 'url']:
    keys = list(zip(references.loc[short, 'wikipedia_id'], references.loc[short, 'author_last'], references.loc[short, 'year']))
    references.loc[short, column] = [lookup[column].get(key, references.loc[short, column].iloc[index]) for index, key in enumerate(keys)]
references['resolved'] = references.title.ne('') | references.container.ne('')
references.to_csv(wikipedia / 'wikipedia_article_references.csv', index=False)
print(len(references), 'citations in', references.wikipedia_id.nunique(), 'articles')
print(references.location.value_counts().to_string())
print('unresolved short citations', (short & ~references.resolved).sum())


def work_label(row):
    if row.kind == 'reference text':
        return row.title
    head = row.authors or row.container or row.publisher
    parts = [f'{head} ({row.year})' if row.year else head, row.title, row.container if row.authors else '', row.publisher if not row.container else '']
    return ', '.join(part for part in parts if part)


references = references.fillna('')
references['work'] = references.apply(work_label, axis=1)
references = references.loc[references.work.ne('')]
summaries = []
for article in articles.itertuples():
    cited = references.loc[references.wikipedia_id.eq(article.wikipedia_id)]
    attached = cited.loc[cited.location.isin(['infobox', 'lead'])]
    basis = 'cited in the infobox or lead'
    if attached.empty:
        attached, basis = cited, 'cited in the article body'
    if attached.empty:
        basis = 'no works cited'
    summaries.append(dict(wikipedia_id=article.wikipedia_id, url=article.url, citation_basis=basis,
                          cited_works='; '.join(dict.fromkeys(attached.work))))
summaries = pd.DataFrame(summaries)
summaries.to_csv(wikipedia / 'wikipedia_cited_works.csv', index=False)
print(summaries.citation_basis.value_counts().to_string())
