import json
import subprocess
import unittest

from verify import check_manifest


class Preflight(unittest.TestCase):
    def test_workflow(self):
        # Perl's core YAML reader keeps the offline check independent of pip.
        workflow = json.loads(subprocess.check_output([
            'perl', '-MCPAN::Meta::YAML', '-MJSON::PP', '-e',
            'print encode_json(CPAN::Meta::YAML->read($ARGV[0])->[0])',
            '.github/workflows/build.yml',
        ]))
        self.assertEqual(list(workflow['on']), ['workflow_dispatch'])
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        job = workflow['jobs']['debug']
        self.assertEqual(job['runs-on'], 'ubuntu-latest')
        steps = job['steps']
        for step in steps:
            if 'uses' in step:
                self.assertRegex(step['uses'], r'@[0-9a-f]{40}$')
        source = next(s['with'] for s in steps if 'repository' in s.get('with', {}))
        self.assertEqual(source['repository'], 'LawnchairLauncher/lawnchair')
        self.assertRegex(source['ref'], r'^[0-9a-f]{40}$')
        self.assertEqual(source['submodules'], 'true')
        self.assertEqual(source['persist-credentials'], 'false')
        build = next(s for s in steps if './gradlew' in s.get('run', ''))
        self.assertEqual(build['working-directory'], source['path'])
        self.assertIn(':assembleLawnWithQuickstepGithubDebug', build['run'].split())
        self.assertIn('--no-scan', build['run'].split())
        upload = steps[-1]['with']
        self.assertEqual(upload['if-no-files-found'], 'error')
        self.assertEqual(set(upload['path'].splitlines()), {
            'lawnchair/build/outputs/apk/**/*.apk',
            'lawnchair/build/outputs/apk/**/*.apk.sha256',
            'lawnchair/LICENSE.txt',
        })

    def test_home_filter(self):
        xml = '''<manifest xmlns:android="http://schemas.android.com/apk/res/android"
          package="app.lawnchair.debug"><application>
          <activity android:name="app.lawnchair.LawnchairLauncher" android:exported="true">
          <intent-filter><action android:name="android.intent.action.MAIN"/>
          <category android:name="android.intent.category.HOME"/>
          <category android:name="android.intent.category.DEFAULT"/></intent-filter>
          </activity></application></manifest>'''
        check_manifest(xml)
        for invalid in (xml.replace('.debug', ''), xml.replace('true', 'false'),
                        xml.replace('<category ', '</intent-filter><intent-filter><category ', 1)):
            with self.assertRaises(ValueError):
                check_manifest(invalid)
