import hashlib
import os
from pathlib import Path
import subprocess
from xml.etree import ElementTree as ET


def check_manifest(xml):
    manifest = ET.fromstring(xml)
    android = '{http://schemas.android.com/apk/res/android}'
    name = android + 'name'
    if manifest.get('package') != 'app.lawnchair.debug':
        raise ValueError('Unexpected package for Lawnchair GitHub debug')
    for activity in manifest.findall('application/activity'):
        if activity.get(name) != 'app.lawnchair.LawnchairLauncher':
            continue
        if activity.get(android + 'exported') != 'true' or activity.get(android + 'enabled') == 'false':
            continue
        for intent in activity.findall('intent-filter'):
            actions = {item.get(name) for item in intent.findall('action')}
            categories = {item.get(name) for item in intent.findall('category')}
            if 'android.intent.action.MAIN' in actions and {
                'android.intent.category.HOME', 'android.intent.category.DEFAULT'
            } <= categories:
                return
    raise ValueError('Missing exported Lawnchair MAIN/HOME/DEFAULT activity')


if __name__ == '__main__':
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('APK verification runs on GitHub Actions only')
    sdk = Path(os.environ['ANDROID_HOME'])
    apks = list(Path('lawnchair/build/outputs/apk').rglob('*.apk'))
    if len(apks) != 1:
        raise SystemExit(f'Expected one APK, found {len(apks)}')
    apk = apks[0]
    subprocess.run([sdk / 'build-tools/37.0.0/apksigner', 'verify', apk], check=True)
    analyzer = sdk / 'cmdline-tools/latest/bin/apkanalyzer'
    check_manifest(subprocess.check_output([analyzer, 'manifest', 'print', apk]))
    with apk.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    apk.with_suffix('.apk.sha256').write_text(f'{digest}  {apk.name}\n')
    print(f'Verified {apk.name} ({apk.stat().st_size} bytes), SHA-256: {digest}')
