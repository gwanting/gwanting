"""Generate a public-only gallery. Run from the repository root."""
import html
import json
import re
import sys
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
import snake

HERE = Path(__file__).parent
CAPTIONS = json.loads((HERE / 'captions.json').read_text(encoding='utf8'))
OWNER = 'gwanting'
ACCENTS = ['#81ecd6', '#aca2ff', '#ffcc83', '#84baff']
WHITE = '#fff4de'
PANEL = '#191f40'


def projects(pages):
    if not pages:
        raise ValueError('Missing repository data')
    found = {}
    for i, page in enumerate(pages):
        if page.get('errors'):
            raise ValueError('GitHub returned incomplete data')
        result = page['data']['user']['repositories']
        if result['pageInfo']['hasNextPage'] != (i+1 < len(pages)):
            raise ValueError('Incomplete pagination')
        for repo in result['nodes']:
            name = repo['name']
            if (repo['visibility'] != 'PUBLIC' or repo['isPrivate'] or repo['isFork']
                    or repo['owner']['login'].lower() != OWNER or name.lower() == OWNER):
                continue
            if not re.fullmatch(r'[A-Za-z0-9_.-]+', name) or name in ('.','..'):
                raise ValueError('Unexpected repository name')
            found[name] = repo
    return sorted(found.values(), key=lambda r:(r['createdAt'],r['name']), reverse=True)


@lru_cache(None)
def font(size, body=False):
    if sys.platform=='win32':
        path = 'msyh.ttc' if body else 'consolab.ttf'
    else:
        path = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc' if body else 'DejaVuSansMono-Bold.ttf'
    return ImageFont.truetype(path, size, index=2 if body and sys.platform!='win32' else 0)


def fit(text, face, width):
    if face.getlength(text) <= width:
        return text
    while text and face.getlength(text+'…') > width:
        text = text[:-1]
    return text+'…'


def wrap(text, face, width):
    if '\n' in text:
        return text.splitlines()
    if face.getlength(text) <= width:
        return [text]
    k = 1
    while k < len(text) and face.getlength(text[:k+1]) <= width:
        k += 1
    space = text.rfind(' ',0,k+1)
    if space > k*0.65:
        k = space
    return [text[:k].strip(), fit(text[k:].strip(),face,width)]


def card(repo, index):
    name = repo['name']
    raw = repo['description'] or ''
    old, caption = CAPTIONS.get(name, (None,None))
    text = caption if raw==old else ' '.join(raw.split()) or '查看项目详情'
    lang = (repo['primaryLanguage'] or {}).get('name','')
    color = ACCENTS[index%4]
    im = Image.new('RGB',(300,233),'#0b102b')
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((14,11,285,221),radius=6,fill=PANEL,outline='#394574',width=2)
    if name in CAPTIONS:
        with Image.open(HERE/(name+'.png')) as icon:
            im.paste(icon,(29,24))
    else:
        d.rectangle((36,36,57,42),fill=color)
        d.rectangle((36,42,83,68),fill=color)
        d.rectangle((40,46,79,64),fill=PANEL)
        d.text((60,55),'</>',font=font(14),fill=color,anchor='mm')
    d.text((264,48),fit(lang,font(15),133),font=font(15),fill=color,anchor='rm')
    title = font(20 if len(name)<18 else 18)
    d.text((35,81),fit(name,title,230),font=title,fill=WHITE,anchor='lt')
    body = font(17,True)
    for i,line in enumerate(wrap(text,body,230)):
        d.text((35,115+26*i),line,font=body,fill='#c8d1f8',anchor='lt')
    stats = f"★ {repo['stargazerCount']}   Fork {repo['forkCount']}"
    d.text((35,184),stats,font=font(15,True),fill=color,anchor='lt')
    d.text((263,184),'↗',font=font(16,True),fill=color,anchor='rt')
    return im


def toolbox(base, languages):
    tags = sorted(languages - {'Windows','GitHub'},key=lambda s:(s not in ('C#','PowerShell'),s))
    tags += ['Windows','GitHub']
    rows = [[]]
    width = 0
    for tag in tags:
        w = min(830, max(110, int(font(17).getlength(tag))+76))
        if width+w>838:
            rows.append([])
            width = 0
        rows[-1].append((tag,w))
        width += w+12
    panel = Image.new('RGB',(900,76+len(rows)*62),base.getpixel((0,0)))
    panel.paste(base.crop((0,0,900,55)))
    d = ImageDraw.Draw(panel)
    idx = 0
    for j,row in enumerate(rows):
        x,y = 32,61+j*62
        spare = (836-sum(w for _,w in row)-12*(len(row)-1))//len(row)
        for tag,w in row:
            w += spare
            color = ACCENTS[idx%4]
            d.rounded_rectangle((x,y,x+w-1,y+49),5,fill='#161b38',outline='#36406c',width=2)
            if tag in ('Windows','GitHub'):
                src = 482 if tag=='Windows' else 702
                panel.paste(base.crop((src,77,src+33,108)),(x+15,y+10))
            else:
                glyph = {'C#':'#','PowerShell':'>_'}.get(tag,'<>')
                d.text((x+29,y+24),glyph,font=font(18),anchor='mm',fill=color)
            d.text((x+56,y+25),fit(tag,font(17),w-66),font=font(17),anchor='lm',fill=WHITE)
            x += w+12
            idx += 1
    return panel


def gallery(repos):
    folder = Path('assets/projects')
    folder.mkdir(parents=True,exist_ok=True)
    links, expected, languages = [], set(), set()
    for i,r in enumerate(repos):
        name = r['name']
        languages.update(v['name'] for v in r['languages']['nodes'])
        path = folder / ('card-'+name+'.png')
        expected.add(path)
        card(r,i).save(path)
        alt = html.escape(name+' · '+(r['description'] or '查看项目详情'))
        links.append(f'<a href="https://github.com/{OWNER}/{name}"><img src="{path.as_posix()}" alt="{alt}" width="33.33%"></a>')
    for path in folder.glob('card-*.png'):
        if path not in expected:
            path.unlink()
    rows = [''.join(links[i:i+3]) for i in range(0,len(links),3)]
    source = Path('README.md')
    md = source.read_text(encoding='utf8')
    start = md.index('<br>')+4
    end = md.index('<img src="assets/activity.gif"', start)
    md = md[:start]+''.join(row+'<br>' for row in rows)+md[end:]
    alt = html.escape(' · '.join(sorted(languages)+['Windows','GitHub','自动更新的贡献日历与贪吃蛇动画']))
    md = re.sub(r'(src="assets/activity.gif" alt=")[^"]*"',lambda m:m[1]+alt+'"',md)
    source.write_text(md,encoding='utf8')
    print(len(repos),'public projects,',len(languages),'languages')
    return languages


if __name__ == '__main__':
    repos = projects(json.loads(Path(sys.argv[1]).read_text(encoding='utf8')))
    tags = gallery(repos)
    with Image.open(HERE/'background.png') as bg:
        header = toolbox(bg.convert('RGB'),tags)
    snake.render(snake.calendar(json.load(sys.stdin)), 'assets/activity.gif', header)
