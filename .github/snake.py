"""Render the public contribution calendar as a pixel snake and walking cat."""
import json
import sys
from datetime import date, timedelta
from math import pi, sin, tau
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

COLORS = ['#222c50', '#4e528c', '#776cc2', '#b69afa', '#ffcb89']
LEVELS = ['NONE', 'FIRST_QUARTILE', 'SECOND_QUARTILE', 'THIRD_QUARTILE', 'FOURTH_QUARTILE']
SNAKE = ['#fff6bf', '#81ecd6', '#81ecd6', '#53c8bb', '#49b6b0', '#379697', '#2c7e89', '#296373']


def calendar(data):
    weeks = data['data']['user']['contributionsCollection']['contributionCalendar']['weeks'][-53:]
    days = [(date.fromisoformat(day['date']), LEVELS.index(day['contributionLevel']))
            for week in weeks for day in week['contributionDays']]
    if not 360 <= len(days) <= 371 or days[0][0].weekday() != 6:
        raise ValueError('Unexpected calendar bounds')
    if any(day != days[0][0] + timedelta(days=i) for i, (day, _) in enumerate(days)):
        raise ValueError('Incomplete calendar')
    return days


def route(active):
    # Move only east between weeks, sweeping each active column once.
    path = [(-1, 3)]
    for x in range(53):
        rows = sorted(y for y in range(7) if (x, y) in active)
        y = path[-1][1]
        if rows:
            first, last = sorted((rows[0], rows[-1]), key=lambda r: abs(y-r))
        else:
            first = last = round(3 + 2*sin(x/3))
        path.append((x, y))
        for target in (first, last):
            while y != target:
                y += 1 if target > y else -1
                path.append((x, y))
    path.extend((x, path[-1][1]) for x in range(53, 64))
    assert active.issubset(path)
    return path


def render(days, output, header=None):
    base = Image.open(Path(__file__).with_name('background.png')).convert('RGB')
    draw = ImageDraw.Draw(base)
    font = ImageFont.truetype('consolab.ttf' if sys.platform == 'win32' else 'DejaVuSansMono-Bold.ttf', 15)
    active = {(i//7, i%7) for i, (_, level) in enumerate(days) if level}
    draw.text((33,196), f'{days[0][0]}  /  {days[-1][0]}', '#a4b1e5', font, anchor='lt')
    draw.text((866,196), f'{len(active)} DAYS ACTIVE', '#81ecd6', font, anchor='rt')
    path = route(active)
    frames = []
    count = max(96, len(path))
    for i in range(count):
        im = base.copy()
        draw = ImageDraw.Draw(im)
        t = i/count
        p = int(t*len(path))
        eaten = set(path[:p]) if p < len(path)-3 else set()
        for k, (_, level) in enumerate(days):
            cell = divmod(k, 7)
            x, y = 32+16*cell[0], 232+16*cell[1]
            draw.rectangle((x,y,x+11,y+11), COLORS[0 if cell in eaten else level])
        for a in reversed(range(min(len(SNAKE), p+1))):
            col, row = path[p-a]
            if not 0 <= col < 53:
                continue
            x, y = 32+16*col, 232+16*row
            draw.rectangle((x,y,x+11,y+11), SNAKE[a])
            if a == 0:
                for offset in (2,8):
                    draw.rectangle((x+7,y+offset,x+9,y+offset+2),'#0b102b')

        def box(x,y,w,h,c='#030619'):
            draw.rectangle((x,y,x+w-1,y+h-1), c)

        x = int(-90+t*1020)
        y = 364 + (i%6 < 3)*2
        for j in range(13):
            box(x+3*j,y+8+int(7*sin(j*.34+t*tau*5)),5,6)
        box(x+31,y+8,40,21)
        box(x+56,y-3,25,25)
        for j in [56,74]:
            box(x+j,y-10,7,11)
        for j in [62,75]:
            box(x+j,y+5,3,5,'#ffcc83')
        for j in range(4):
            box(x+33+10*j+round(3*sin(i*tau/8+j*pi)), y+28, 5, 402-y-28)
        if header is not None:
            full = Image.new('RGB', (900, header.height+294))
            full.paste(header)
            full.paste(im.crop((0,138,900,432)), (0,header.height))
            im = full
        if i == 0:
            palette = im.quantize(230)
            extra = bytes.fromhex(''.join(c[1:] for c in SNAKE + COLORS + ['#030619','#ffcc83']))
            palette.putpalette(bytes(palette.getpalette()[:690]).ljust(690, b'\0') + extra)
        frames.append(im.quantize(palette=palette, dither=0))
    frames[0].save(output, save_all=True, append_images=frames[1:], loop=0,
                   duration=max(40, round(864/count)*10), optimize=False)
    with Image.open(output) as result:
        assert result.n_frames > 60 and result.size == im.size and result.info['loop'] == 0
    print(days[0][0], days[-1][0], len(active), 'active days')


if __name__ == '__main__':
    render(calendar(json.load(sys.stdin)), 'assets/activity.gif')
