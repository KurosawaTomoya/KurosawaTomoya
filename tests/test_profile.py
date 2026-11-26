"""Offline regression tests. All numbers below are synthetic test fixtures."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('update_profile', ROOT/'scripts/update_profile.py')
assert spec is not None and spec.loader is not None
profile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(profile)
NS = {'s': 'http://www.w3.org/2000/svg'}


def fixture():
    return {
        'user': {'followers': 7},
        'repositories': [
            {'fork': False, 'language': 'Java', 'stargazers_count': 3},
            {'fork': False, 'language': None, 'stargazers_count': 2},
            {'fork': True, 'language': 'Kotlin', 'stargazers_count': 999},
        ],
        'calendar': {'totalContributions': 5, 'weeks': [
            {'contributionDays': [
                {'date': '2026-01-04', 'weekday': 0, 'contributionCount': 0, 'contributionLevel': 'NONE'},
                {'date': '2026-01-05', 'weekday': 1, 'contributionCount': 5, 'contributionLevel': 'FOURTH_QUARTILE'},
            ]}
        ]},
    }


class ProfileTests(unittest.TestCase):
    def test_all_widgets_are_accessible_valid_svg(self):
        with tempfile.TemporaryDirectory() as folder:
            widgets = profile.write_widgets(fixture(), Path(folder), '2026-01-06 UTC')
            self.assertEqual(set(widgets), {'hero.svg', 'telemetry.svg', 'activity.svg', 'languages.svg'})
            for name, svg in widgets.items():
                with self.subTest(widget=name):
                    root = ET.fromstring(svg)
                    self.assertEqual(root.attrib['viewBox'].split()[:3], ['0', '0', '960'])
                    self.assertIsNotNone(root.find('s:title', NS))
                    self.assertIsNotNone(root.find('s:desc', NS))
                    self.assertEqual((Path(folder)/name).read_text(encoding='utf-8'), svg)
                    for element in root.iter():
                        self.assertNotIn(element.tag.split('}')[-1], ['script', 'foreignObject', 'image'])
                        self.assertFalse(any(k.lower().startswith('on') for k in element.attrib))

    def test_stats_exclude_upstream_stars(self):
        svg = profile.render_stats(fixture(), '2026-01-06 UTC')
        self.assertIn('STARS RECEIVED: 5', svg)
        self.assertNotIn('999', svg)
        self.assertIn('2 original / 1 forks', svg)
        self.assertIn('FOLLOWERS: 7', svg)

    def test_language_signal_excludes_forks_and_undetected(self):
        svg = profile.render_languages(fixture(), '2026-01-06 UTC')
        self.assertIn('Java / 1 repo', svg)
        self.assertNotIn('Kotlin', svg)
        self.assertNotIn('None', svg)

    def test_language_signal_empty(self):
        data = fixture()
        data['repositories'] = []
        self.assertIn('No primary language detected yet.', profile.render_languages(data, 'DATE'))

    def test_language_signal_handles_many_languages(self):
        data = fixture()
        data['repositories'] = [{'fork': False, 'language': f'Language {n}', 'stargazers_count': 0} for n in range(9)]
        svg = profile.render_languages(data, 'DATE')
        self.assertIn('Other / 5 repos', svg)
        ET.fromstring(svg)

    def test_calendar_uses_actual_dates_counts_and_levels(self):
        root = ET.fromstring(profile.render_activity(fixture(), 'DATE'))
        cells = [e for e in root.findall('.//s:rect', NS) if e.find('s:title', NS) is not None]
        self.assertEqual(len(cells), 2)
        self.assertEqual(cells[1].attrib['fill'], profile.CYAN)
        title = cells[1].find('s:title', NS)
        self.assertIsNotNone(title)
        assert title is not None
        self.assertEqual(title.text, '2026-01-05: 5 contributions')

    def test_calendar_full_width_fits(self):
        data = fixture()
        data['calendar']['weeks'] = [fixture()['calendar']['weeks'][0] for _ in range(54)]
        root = ET.fromstring(profile.render_activity(data, 'DATE'))
        for e in root.findall('.//s:rect', NS):
            if e.find('s:title', NS) is not None:
                self.assertLessEqual(float(e.attrib['x']) + float(e.attrib['width']), 932)

    def test_text_is_xml_escaped(self):
        value = '<script>&"test"'
        node = ET.fromstring('<svg>'+profile.text(0, 0, value)+'</svg>')
        self.assertEqual(node[0].text, value)

    def test_fetch_only_uses_public_owned_repositories(self):
        responses = [
            mock.Mock(stdout='{"followers": 7}'),
            mock.Mock(stdout='[[{"id":1,"private":false,"owner":{"login":"KurosawaTomoya"}},{"id":2,"private":true,"owner":{"login":"KurosawaTomoya"}},{"id":3,"private":false,"owner":{"login":"Other"}}],[{"id":1,"private":false,"owner":{"login":"KurosawaTomoya"}}]]'),
            mock.Mock(stdout='{"data":{"user":{"contributionsCollection":{"contributionCalendar":{"totalContributions":0,"weeks":[]}}}}}'),
        ]
        with mock.patch.object(profile.subprocess, 'run', side_effect=responses) as run:
            data = profile.fetch_data('KurosawaTomoya')
            self.assertEqual([r['id'] for r in data['repositories']], [1])
            command = run.call_args_list[1].args[0]
            self.assertIn('users/KurosawaTomoya/repos?type=owner&per_page=100', command)
            self.assertIn('--paginate', command)
            self.assertIn('--slurp', command)

    def test_graphql_errors_fail_closed(self):
        responses = [mock.Mock(stdout='{}'), mock.Mock(stdout='[[]]'), mock.Mock(stdout='{"errors":[{"message":"unavailable"}]}')]
        with mock.patch.object(profile.subprocess, 'run', side_effect=responses):
            with self.assertRaisesRegex(RuntimeError, 'GraphQL'):
                profile.fetch_data('KurosawaTomoya')

    def test_failed_fetch_preserves_existing_assets(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            sentinel = output/'telemetry.svg'
            sentinel.write_text('last successful widget', encoding='utf-8')
            with mock.patch('sys.argv', ['update_profile.py', '--output', folder]), mock.patch.object(profile, 'fetch_data', side_effect=RuntimeError('network unavailable')):
                with self.assertRaisesRegex(RuntimeError, 'network unavailable'):
                    profile.main()
            self.assertEqual(sentinel.read_text(encoding='utf-8'), 'last successful widget')

    def test_readme_local_assets_exist(self):
        import re
        readme = (ROOT/'README.md').read_text(encoding='utf-8')
        refs = re.findall(r'src="(assets/[^\"]+)"', readme)
        self.assertEqual(len(refs), 4)
        # A clean checkout includes generated assets, so validation needs no network.
        for ref in refs:
            self.assertTrue((ROOT/ref).is_file(), ref)
            ET.parse(ROOT/ref)


if __name__ == '__main__':
    unittest.main()
