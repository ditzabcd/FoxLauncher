import base64
import hashlib
import os
from pathlib import Path
import re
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
POLICY = 'privapp-permissions-foxlauncher.xml'
APK = 'FoxlauncherClassic.apk'
# Reviewed against the SP09 framework. These don't have the privileged flag on API 36.
SP09_OTHER_PERMISSIONS = set('''
    ACCESS_HIDDEN_PROFILES ACCESS_NETWORK_STATE ACCESS_RESTRICTED_SETTINGS ACCESS_SHORTCUTS
    CALL_PHONE EXPAND_STATUS_BAR FLASHLIGHT FOREGROUND_SERVICE FOREGROUND_SERVICE_DATA_SYNC
    INTERACT_ACROSS_USERS_FULL INTERNAL_SYSTEM_WINDOW INTERNET MANAGE_ACCESSIBILITY
    MANAGE_EXTERNAL_STORAGE MANAGE_KEY_GESTURES POST_NOTIFICATIONS QUERY_ALL_PACKAGES
    READ_CONTACTS READ_DEVICE_CONFIG READ_EXTERNAL_STORAGE READ_FRAME_BUFFER READ_HISTORY_BOOKMARKS
    READ_MEDIA_AUDIO READ_MEDIA_IMAGES READ_MEDIA_VIDEO READ_MEDIA_VISUAL_USER_SELECTED
    RECEIVE_BOOT_COMPLETED REMOVE_TASKS REQUEST_DELETE_PACKAGES ROTATE_SURFACE_FLINGER
    SET_ORIENTATION SET_WALLPAPER SET_WALLPAPER_HINTS SUSPEND_APPS SYSTEM_APPLICATION_OVERLAY
    VIBRATE WAKE_LOCK WAKEUP_SURFACE_FLINGER WRITE_HISTORY_BOOKMARKS
'''.split())


def check_manifest(xml, run_number):
    manifest = ET.fromstring(xml)
    name = ANDROID + 'name'
    app = manifest.find('application')
    if manifest.get('package') != PACKAGE or app is None or app.get(name) != 'app.lawnchair.LawnchairApp':
        raise ValueError('Unexpected Foxlauncher package or application')
    if app.get(ANDROID + 'enabled', 'true') != 'true':
        raise ValueError('Application disabled')
    if app.get(ANDROID + 'debuggable', 'false') != 'false':
        raise ValueError('Debuggable release')
    if run_number <= 0 or int(manifest.get(ANDROID + 'versionCode', '0'), 0) != 16_00_02_01_00 + run_number:
        raise ValueError('Unexpected Classic versionCode')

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

    requested = {p.attrib[name] for p in manifest if p.tag in ('uses-permission', 'uses-permission-sdk-23', 'uses-permission-sdk-m')
                 and int(p.get(ANDROID + 'maxSdkVersion', '36'), 0) >= 36}
    policy = ET.parse(Path('xos') / POLICY).find('privapp-permissions')
    if policy is None or policy.get('package') != PACKAGE:
        raise ValueError('Unexpected privileged package')
    required = {p.attrib['name'] for p in policy} | {'android.permission.MONITOR_INPUT',
                'android.permission.MANAGE_ACTIVITY_TASKS', 'android.permission.STATUS_BAR_SERVICE'}
    missing = required - requested
    if missing:
        raise ValueError(f'Missing SP09 permission declarations: {sorted(missing)}')
    extra = {p.removeprefix('android.permission.') for p in requested - required
             if p.startswith('android.permission.')} - SP09_OTHER_PERMISSIONS
    if extra:
        raise ValueError(f'Review merged permissions against SP09 before packaging: {sorted(extra)}')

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


def signer(apksigner, apk):
    # Build Tools uses different signer labels across APK signature schemes.
    report = subprocess.check_output([apksigner, 'verify', '--print-certs-pem', apk], text=True)
    begin, end = '-----BEGIN CERTIFICATE-----', '-----END CERTIFICATE-----'
    if report.count(begin) != 1 or report.count(end) != 1:
        raise ValueError(f'Expected one signing certificate for {apk}')
    payload, marker, _ = report.partition(begin)[2].partition(end)
    if not marker or not payload.strip():
        raise ValueError(f'Invalid signing certificate for {apk}')
    der = base64.b64decode(payload.replace('\n', ''), validate=True)
    return hashlib.sha256(der).hexdigest()


def compare_signers(apksigner, reference, candidate):
    previous = signer(apksigner, reference)
    current = signer(apksigner, candidate)
    status = 'same-signer-as-6' if current == previous else 'different-signer-from-6'
    report = f'Build #6 certificate SHA-256: {previous}\nClassic certificate SHA-256: {current}\n{status}\n'
    print(report, end='')
    candidate.with_name('signing.txt').write_text(report)
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        print(f'compatibility={status}', file=output)


def stage_prebuilt(source, output):
    # Preprocessed privileged APKs must survive Soong checks without repacking.
    with ZipFile(source) as archive:
        if 'classes.dex' not in archive.namelist():
            raise ValueError('Missing classes.dex')
        native = False
        for entry in archive.infolist():
            if entry.filename.startswith('lib/') and entry.filename.endswith('.so'):
                if not re.fullmatch(r'lib/arm64-v8a/[^/]+\.so', entry.filename):
                    raise ValueError(f'Unexpected ABI: {entry.filename}')
                if entry.compress_type != ZIP_STORED:
                    raise ValueError(f'Compressed native library: {entry.filename}')
                native = True
            if re.fullmatch(r'classes\d*\.dex', entry.filename) and entry.compress_type != ZIP_STORED:
                raise ValueError(f'Compressed DEX: {entry.filename}')
        if not native:
            raise ValueError('Missing ARM64 native libraries')
    output.mkdir()
    for name in ('Android.bp', 'product.mk', 'README.md', POLICY, 'overlay-config.xml'):
        shutil.copyfile(Path('xos') / name, output / name)
    shutil.copytree('xos/overlay', output / 'overlay')
    shutil.copytree('xos/recents-overlay', output / 'recents-overlay')
    apk = output / APK
    shutil.copyfile(source, apk)
    with apk.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    apk.with_suffix('.apk.sha256').write_text(f'{digest}  {apk.name}\n')
    return digest


if __name__ == '__main__':
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('APK verification runs on GitHub Actions only')
    sdk = Path(os.environ['ANDROID_HOME'])
    outputs = Path('lawnchair/build/outputs')
    apks = list((outputs / 'apk').rglob('*.apk'))
    if len(apks) != 1:
        raise SystemExit(f'Expected one APK, found {len(apks)}')
    apk = apks[0]
    if not (outputs / 'mapping/lawnWithQuickstepGithubRelease/mapping.txt').stat().st_size:
        raise SystemExit('Empty R8 mapping')
    tools = sdk / 'build-tools/37.0.0'
    subprocess.run([tools / 'zipalign', '-c', '-P', '16', '4', apk], check=True)
    analyzer = sdk / 'cmdline-tools/latest/bin/apkanalyzer'
    check_manifest(subprocess.check_output([analyzer, 'manifest', 'print', apk]), int(os.environ['GITHUB_RUN_NUMBER']))
    print(f'HOME: {PACKAGE}/{HOME}\nSecondary HOME: {PACKAGE}/{SECONDARY}\n'
          f'Recents: {PACKAGE}/{RECENTS}\nQuickstep: {PACKAGE}/{SERVICE}')
    digest = stage_prebuilt(apk, Path('bundle'))
    compare_signers(tools / 'apksigner', Path(os.environ['RUNNER_TEMP']) / 'reference/FoxlauncherDebug.apk',
                    Path('bundle') / APK)
    print(f'Verified {APK} ({apk.stat().st_size} bytes), SHA-256: {digest}')
    shutil.copyfile('lawnchair/LICENSE.txt', 'bundle/LICENSE.txt')
