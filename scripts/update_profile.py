#!/usr/bin/env python3
"""Render dependency-free profile widgets using only public GitHub data."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BG = '#0b1020'
PANEL = '#10192b'
BORDER = '#23314b'
WHITE = '#eef5ff'
MUTED = '#9badc6'
CYAN = '#64ffda'
PURPLE = '#b794ff'
LEVELS = {'NONE': '#18253b', 'FIRST_QUARTILE': '#174b4d',
          'SECOND_QUARTILE': '#228879', 'THIRD_QUARTILE': '#3bc5a5',
          'FOURTH_QUARTILE': CYAN}
QUERY = '''query($login:String!){user(login:$login){
contributionsCollection{contributionCalendar{totalContributions weeks{
contributionDays{date weekday contributionCount contributionLevel}
}}}}}'''


def text(x, y, value, size=14, color=WHITE, weight=400, **attrs):
    extra = ' '.join(f'{k.replace("_", "-")}="{escape(str(v), quote=True)}"' for k, v in attrs.items())
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
            f'font-weight="{weight}" {extra}>{escape(str(value))}</text>')


def document(title, description, height, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>
<defs><pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse"><path d="M 32 0 L 0 0 0 32" fill="none" stroke="#1c2b43" stroke-width="0.6"/></pattern>
<linearGradient id="accent"><stop stop-color="{CYAN}"/><stop offset="1" stop-color="{PURPLE}"/></linearGradient></defs>
<g font-family="Segoe UI, Arial, sans-serif">
<rect x="0.5" y="0.5" width="959" height="{height-1}" rx="18" fill="{BG}" stroke="{BORDER}"/>
{body}
</g></svg>\n'''


def label(number, title, sub, y=37):
    return (text(28, y, number, 11, CYAN, 700, letter_spacing='2') +
            text(66, y, title, 13, WHITE, 700, letter_spacing='2') +
            text(932, y, sub, 11, MUTED, text_anchor='end'))


def render_hero():
    body = '''<rect x="1" y="1" width="958" height="306" rx="18" fill="url(#grid)"/>
<path d="M 625 1 L 958 1 L 958 306 L 790 306 Z" fill="#131d35" opacity="0.75"/>
<path d="M 710 1 L 560 306 M 800 1 L 650 306 M 890 1 L 740 306" stroke="#23314b" stroke-width="1"/>
<rect x="28" y="25" width="904" height="35" rx="8" fill="#10192b" stroke="#23314b"/>
<circle cx="46" cy="42" r="4" fill="#f778ba"/><circle cx="62" cy="42" r="4" fill="#f3c969"/><circle cx="78" cy="42" r="4" fill="#64ffda"/>
<g fill="none" stroke-linejoin="round"><path d="M 784 96 L 864 141 L 864 218 L 784 264 L 704 218 L 704 141 Z" stroke="#384c70"/>
<path d="M 784 117 L 844 151 L 844 207 L 784 242 L 724 207 L 724 151 Z" stroke="url(#accent)" stroke-width="2"/>
<path d="M 724 151 L 784 185 L 844 151 M 784 185 L 784 242" stroke="#64ffda" stroke-width="2"/>
<path d="M 744 143 L 804 177 L 804 229 M 765 131 L 824 165 L 824 218" stroke="#64ffda" opacity="0.22"/>
<path d="M 704 177 L 670 177 L 670 236 L 626 236 M 864 177 L 902 177 L 902 104 L 928 104" stroke="#384c70"/>
</g><circle cx="626" cy="236" r="4" fill="#b794ff"/><circle cx="928" cy="104" r="4" fill="#64ffda"/>
<rect x="28" y="287" width="904" height="2" rx="1" fill="#23314b"/>
<rect x="28" y="287" width="180" height="2" rx="1" fill="url(#accent)"><animate attributeName="x" values="28;752;28" dur="12s" repeatCount="indefinite"/></rect>'''
    body += text(106, 46, 'tomoya / developer-workspace', 12, MUTED)
    body += text(912, 46, 'PROFILE / 01', 10, CYAN, 600, text_anchor='end', letter_spacing='2')
    body += text(32, 102, 'HELLO, WORLD. I AM', 11, CYAN, 700, letter_spacing='3')
    body += text(28, 151, 'KUROSAWA', 47, WHITE, 800, letter_spacing='2')
    body += text(28, 204, 'TOMOYA', 47, WHITE, 800, letter_spacing='2')
    body += text(31, 239, 'Vietnamese developer / Minecraft enthusiast / anime fan', 14, MUTED)
    body += text(31, 266, '> exploring code, one block at a time_', 12, CYAN, font_family='Consolas, monospace')
    return document('Kurosawa Tomoya — developer workspace',
                    'Vietnamese developer who loves Minecraft and anime. Neon cyan and violet voxel-inspired terminal banner.', 308, body)


def render_stats(data, stamp):
    repos = data['repositories']
    originals = [r for r in repos if not r['fork']]
    forks = len(repos) - len(originals)
    stars = sum(r['stargazers_count'] for r in originals)
    cards = [('PUBLIC REPOS', len(repos), f'{len(originals)} original / {forks} forks'),
             ('STARS RECEIVED', stars, 'Original public repositories'),
             ('FOLLOWERS', data['user']['followers'], 'Public GitHub followers'),
             ('CONTRIBUTIONS', data['calendar']['totalContributions'], 'GitHub calendar / past year')]
    body = label('01', 'GITHUB TELEMETRY', 'PUBLIC DATA / ' + stamp)
    for i, (name, value, detail) in enumerate(cards):
        x = 28 + i * 230
        body += f'<rect x="{x}" y="59" width="214" height="126" rx="10" fill="{PANEL}" stroke="{BORDER}"/>'
        body += text(x+16, 85, name, 10, MUTED, 600, letter_spacing='1')
        body += text(x+16, 135, f'{value:,}', 37, CYAN if i % 2 == 0 else PURPLE, 700)
        body += text(x+16, 165, detail, 10, MUTED)
    return document('GitHub telemetry', '; '.join(f'{x[0]}: {x[1]}' for x in cards) + '. Snapshot ' + stamp, 208, body)


def render_activity(data, stamp):
    cal = data['calendar']
    weeks = cal['weeks']
    body = label('02', 'CONTRIBUTION MATRIX', 'GITHUB CALENDAR / ' + stamp)
    cell, gap, x0, y0 = 12, 4, 59, 91
    months = []
    previous = None
    for wi, week in enumerate(weeks):
        if wi >= 54:
            raise ValueError('Unexpected calendar width')
        for day in week['contributionDays']:
            d = datetime.strptime(day['date'], '%Y-%m-%d')
            month_key = d.strftime('%Y-%m')
            if previous != month_key:
                if not months or wi - months[-1][0] >= 3:
                    months.append((wi, d.strftime('%b')))
                previous = month_key
            x, y = x0+wi*(cell+gap), y0+day['weekday']*(cell+gap)
            color = LEVELS[day['contributionLevel']]
            tip = f"{day['date']}: {day['contributionCount']} contributions"
            body += f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{color}"><title>{escape(tip)}</title></rect>'
    for wi, month in months:
        body += text(x0+wi*16, 76, month, 10, MUTED)
    for day, row in [('Mon', 1), ('Wed', 3), ('Fri', 5)]:
        body += text(28, y0+row*16+9, day, 9, MUTED)
    body += text(28, 232, f"{cal['totalContributions']:,} contributions in the past year", 12, WHITE, 600)
    body += text(28, 253, 'GitHub-visible activity; not a measure of coding time or skill.', 10, MUTED)
    body += text(779, 248, 'Less', 10, MUTED)
    for i, color in enumerate(LEVELS.values()):
        body += f'<rect x="{810+i*17}" y="238" width="12" height="12" rx="3" fill="{color}"/>'
    body += text(900, 248, 'More', 10, MUTED)
    return document('Contribution matrix', f"{cal['totalContributions']} GitHub-visible contributions in the past year. Snapshot {stamp}.", 274, body)


def render_languages(data, stamp):
    originals = [r for r in data['repositories'] if not r['fork']]
    counts = Counter(r['language'] for r in originals if r.get('language'))
    entries = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:5]
    body = label('03', 'LANGUAGE SIGNAL', 'ORIGINAL PUBLIC REPOS / ' + stamp)
    body += text(28, 74, 'Primary language by repository count', 14, WHITE, 600)
    body += text(28, 97, 'Forks and repositories without a detected language are excluded.', 11, MUTED)
    total = sum(counts.values())
    colors = [CYAN, PURPLE, '#f3c969', '#79b8ff', '#f778ba']
    if not entries:
        body += text(28, 139, 'No primary language detected yet.', 14, MUTED)
    else:
        x = 28
        # Keep the bar honest if more than five languages appear in the future.
        if len(counts) > 5:
            entries = entries[:4] + [('Other', sum(v for _, v in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[4:]))]
        for i, (name, count) in enumerate(entries):
            width = 904*count/total
            body += f'<rect x="{x:.2f}" y="119" width="{width:.2f}" height="9" fill="{colors[i]}"/>'
            x += width
            lx = 28+i*180
            body += f'<circle cx="{lx+4}" cy="151" r="4" fill="{colors[i]}"/>'
            body += text(lx+15, 155, f'{name} / {count} repo' + ('s' if count != 1 else ''), 11, MUTED)
    return document('Language signal', 'Primary languages by number of original public repositories, not proficiency. ' + ', '.join(f'{k}: {v}' for k, v in entries), 181, body)


def fetch_data(login, gh='gh'):
    def api(*args):
        result = subprocess.run([gh, 'api', *args], check=True, capture_output=True, text=True, encoding='utf-8', timeout=90)
        payload = json.loads(result.stdout)
        if isinstance(payload, dict) and payload.get('errors'):
            raise RuntimeError('GitHub GraphQL returned errors')
        return payload
    user = api(f'users/{login}')
    pages = api(f'users/{login}/repos?type=owner&per_page=100', '--paginate', '--slurp')
    repos = list({r['id']: r for page in pages for r in page
                  if not r['private'] and r['owner']['login'].lower() == login.lower()}.values())
    graphql = api('graphql', '-f', 'query='+QUERY, '-f', 'login='+login)
    calendar = graphql['data']['user']['contributionsCollection']['contributionCalendar']
    return {'user': user, 'repositories': repos, 'calendar': calendar}


def write_widgets(data, output, stamp):
    output.mkdir(parents=True, exist_ok=True)
    widgets = {'hero.svg': render_hero(), 'telemetry.svg': render_stats(data, stamp),
               'activity.svg': render_activity(data, stamp), 'languages.svg': render_languages(data, stamp)}
    for filename, svg in widgets.items():
        (output/filename).write_text(svg, encoding='utf-8', newline='\n')
    return widgets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--user', default='KurosawaTomoya')
    parser.add_argument('--gh', default=shutil.which('gh') or 'gh')
    parser.add_argument('--output', type=Path, default=ROOT/'assets')
    parser.add_argument('--input', type=Path, help='Offline fixture JSON, for testing')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?', args.user):
        parser.error('Invalid GitHub username')
    # Fetch everything before touching assets: network failures preserve prior widgets.
    data = json.loads(args.input.read_text(encoding='utf-8')) if args.input else fetch_data(args.user, args.gh)
    stamp = datetime.now(timezone.utc).strftime('%Y-%m-%d UTC')
    widgets = write_widgets(data, args.output, stamp)
    print(f'Rendered {len(widgets)} SVG widgets for {args.user}; source: public GitHub APIs.')


if __name__ == '__main__':
    main()
