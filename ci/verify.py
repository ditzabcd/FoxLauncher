import hashlib
import os
from pathlib import Path
import shutil
import subprocess
from xml.etree import ElementTree as ET
from zipfile import ZIP_STORED, ZipFile


PACKAGE = 'com.ditz.foxlauncher.debug'
HOME = 'app.lawnchair.LawnchairLauncher'
SECONDARY = 'com.android.launcher3.secondarydisplay.SecondaryDisplayLauncher'
RECENTS = 'com.android.quickstep.RecentsActivity'
SERVICE = 'com.android.quickstep.TouchInteractionService'
ACTION = 'android.intent.action.QUICKSTEP_SERVICE'
ANDROID = '{http://schemas.android.com/apk/res/android}'


def check_manifest(xml):
    manifest = ET.fromstring(xml)
    name = ANDROID + 'name'
    app = manifest.find('application')
    if manifest.get('package') != PACKAGE or app is None or app.get(name) != 'app.lawnchair.LawnchairApp':
        raise ValueError('Unexpected Foxlauncher package or application')
    if app.get(ANDROID + 'enabled', 'true') != 'true':
        raise ValueError('Application disabled')

    def component(tag, target):
        matches = [item for item in app.findall(tag) if item.get(name) == target]
        if len(matches) != 1 or matches[0].get(ANDROID + 'enabled', 'true') != 'true':
            raise ValueError(f'Expected one enabled {target}')
        return matches[0]

    home = component('activity', HOME)
    for activity, category in [(home, 'HOME'), (component('activity', SECONDARY), 'SECONDARY_HOME')]:
        if activity.get(ANDROID + 'exported') != 'true' or not any(
            'android.intent.action.MAIN' in {a.get(name) for a in intent.findall('action')} and
            {f'android.intent.category.{category}', 'android.intent.category.DEFAULT'} <=
            {c.get(name) for c in intent.findall('category')} for intent in activity.findall('intent-filter')
        ):
            raise ValueError(f'Missing exported MAIN/{category}/DEFAULT activity')

    recents = component('activity', RECENTS)
    service = component('service', SERVICE)
    process = app.get(ANDROID + 'process', PACKAGE)
    if any(c.get(ANDROID + 'process', process) != process for c in (home, recents, service)):
        raise ValueError('Quickstep and Home must share the application process')
    handlers = [s for s in app.findall('service')
                if any(a.get(name) == ACTION for a in s.findall('intent-filter/action'))]
    if (handlers != [service] or service.get(ANDROID + 'exported') != 'true' or
            service.get(ANDROID + 'directBootAware') != 'true' or
            service.get(ANDROID + 'permission') != 'android.permission.STATUS_BAR_SERVICE'):
        raise ValueError('Missing, ambiguous or unprotected Quickstep service')

    requested = {p.get(name) for p in manifest.findall('uses-permission')}
    for permission in ('MONITOR_INPUT', 'START_TASKS_FROM_RECENTS', 'CONTROL_REMOTE_APP_TRANSITION_ANIMATIONS',
                       'MANAGE_ACTIVITY_TASKS'):
        if 'android.permission.' + permission not in requested:
            raise ValueError(f'Missing Quickstep permission declaration: {permission}')

    for key, expected in [('minSdk', 35), ('maxSdk', 37)]:
        entry = component('meta-data', 'xyz.paphonb.quickstepswitcher.' + key)
        if int(entry.get(ANDROID + 'value', '-1'), 0) != expected:
            raise ValueError(f'Unexpected Quickstep {key}')

    authorities = set()
    for provider in app.findall('provider'):
        for authority in provider.get(ANDROID + 'authorities', '').split(';'):
            if not authority or authority in authorities or (authority + '.').startswith(('app.lawnchair.', 'com.transsion.launcher3.')):
                raise ValueError(f'Unexpected provider authority: {authority}')
            authorities.add(authority)


def stage_prebuilt(source, output):
    # Android 16 Soong checks preprocessed APKs for uncompressed embedded JNI.
    with ZipFile(source) as archive:
        for entry in archive.infolist():
            if entry.filename.startswith('lib/') and entry.filename.endswith('.so') and entry.compress_type != ZIP_STORED:
                raise ValueError(f'Compressed native library: {entry.filename}')
    output.mkdir()
    for name in ('Android.bp', 'product.mk', 'README.md'):
        shutil.copyfile(Path('xos') / name, output / name)
    shutil.copytree('xos/overlay', output / 'overlay')
    apk = output / 'FoxlauncherDebug.apk'
    shutil.copyfile(source, apk)
    with apk.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    apk.with_suffix('.apk.sha256').write_text(f'{digest}  {apk.name}\n')
    return digest


if __name__ == '__main__':
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('APK verification runs on GitHub Actions only')
    sdk = Path(os.environ['ANDROID_HOME'])
    apks = list(Path('lawnchair/build/outputs/apk').rglob('*.apk'))
    if len(apks) != 1:
        raise SystemExit(f'Expected one APK, found {len(apks)}')
    apk = apks[0]
    tools = sdk / 'build-tools/37.0.0'
    subprocess.run([tools / 'apksigner', 'verify', apk], check=True)
    subprocess.run([tools / 'zipalign', '-c', '-p', '4', apk], check=True)
    analyzer = sdk / 'cmdline-tools/latest/bin/apkanalyzer'
    check_manifest(subprocess.check_output([analyzer, 'manifest', 'print', apk]))
    print(f'HOME: {PACKAGE}/{HOME}\nSecondary HOME: {PACKAGE}/{SECONDARY}\n'
          f'Recents: {PACKAGE}/{RECENTS}\nQuickstep: {PACKAGE}/{SERVICE}')
    digest = stage_prebuilt(apk, Path('bundle'))
    print(f'Verified FoxlauncherDebug.apk ({apk.stat().st_size} bytes), SHA-256: {digest}')
    shutil.copyfile('lawnchair/LICENSE.txt', 'bundle/LICENSE.txt')
