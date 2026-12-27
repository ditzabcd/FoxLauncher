import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import customize
from verify import PACKAGE, POLICY, RECENTS, check_manifest, compare_signers, stage_prebuilt


class Preflight(unittest.TestCase):
    def test_workflow(self):
        # Perl's core YAML reader keeps the offline check independent of pip.
        workflow = json.loads(subprocess.check_output([
            'perl', '-MCPAN::Meta::YAML', '-MJSON::PP', '-e',
            'print encode_json(CPAN::Meta::YAML->read($ARGV[0])->[0])',
            '.github/workflows/build.yml',
        ]))
        self.assertEqual(list(workflow['on']), ['workflow_dispatch'])
        self.assertEqual(workflow['permissions'], {'contents': 'read', 'actions': 'read'})
        job = workflow['jobs']['classic']
        self.assertEqual(job['runs-on'], 'ubuntu-latest')
        steps = job['steps']
        for step in steps:
            if 'uses' in step:
                self.assertRegex(step['uses'], r'@[0-9a-f]{40}$')
        source = next(s['with'] for s in steps if 'repository' in s.get('with', {}))
        self.assertEqual(source['repository'], 'LawnchairLauncher/lawnchair')
        self.assertEqual(source['ref'], customize.UPSTREAM)
        self.assertEqual(source['submodules'], 'true')
        self.assertEqual(source['persist-credentials'], 'false')
        build = next(s for s in steps if './gradlew' in s.get('run', ''))
        runs = [s.get('run') for s in steps]
        self.assertLess(steps.index(next(s for s in steps if s.get('with') == source)),
                         runs.index('python3 -B ci/customize.py'))
        self.assertLess(steps.index(next(s for s in steps if 'setup-java@' in s.get('uses', ''))),
                        runs.index('python3 -B ci/customize.py'))
        self.assertLess(runs.index('python3 -B ci/customize.py'), steps.index(build))
        self.assertLess(steps.index(build), runs.index('python3 -B ci/verify.py'))
        self.assertEqual(build['working-directory'], source['path'])
        self.assertIn(':assembleLawnWithQuickstepGithubRelease', build['run'].split())
        self.assertIn('--no-scan', build['run'].split())
        reference = next(r for r in runs if r and 'gh run download' in r)
        self.assertIn('gh run download 51941470026', reference)
        self.assertIn('Foxlauncher-quickstep-debug-6', reference)
        self.assertIn('87709239ccc7651d1666aadbdd75d17521ab4dfc50a19c3a46989fc7c04e3344', reference)
        self.assertIn('sha256sum --check', reference)
        self.assertLess(runs.index(reference), steps.index(build))
        self.assertEqual(steps[runs.index('python3 -B ci/verify.py')]['id'], 'verify')
        upload = steps[-1]['with']
        self.assertIn('${{ steps.verify.outputs.compatibility }}', upload['name'])
        self.assertEqual(upload['if-no-files-found'], 'error')
        self.assertEqual(upload['path'], 'bundle/')

    def test_classic_build(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(customize, 'ROOT', Path(tmp)):
            shell = Path(tmp) / 'wmshell/AndroidManifest.xml'
            shell.parent.mkdir()
            shell.write_text('''<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.CAPTURE_BLACKOUT_CONTENT" />
    <uses-permission android:name="android.permission.READ_FRAME_BUFFER" />
</manifest>''')
            gradle = Path(tmp) / 'build.gradle'
            gradle.write_text('''        versionCode 16_00_02_01_00
        generateLocaleConfig true
    packagingOptions.resources.excludes += []
            applicationIdSuffix ".debug"
            resValue("string", "derived_app_name", "Lawnchair (Debug)")
            resValue("string", "derived_app_name", "Lawnchair")
            minifyEnabled true
            shrinkResources true
            applicationId 'app.lawnchair'
            resValue("string", "launcher_component", "${applicationId}/launcher")
            output.outputFileName.set("Lawnchair.release.apk")
    debugImplementation libs.leakcanary.android
    debugImplementation libs.leakcanary.androidstudio
''')
            customize.classic_build()
            self.assertEqual([p.get('{http://schemas.android.com/apk/res/android}name') for p in ET.parse(shell).getroot()],
                             ['android.permission.READ_FRAME_BUFFER'])
            text = gradle.read_text()
            for token in (f"applicationId '{PACKAGE}'", 'ndk.abiFilters.add("arm64-v8a")',
                          'versionCode(16_00_02_01_00 + ciRunNumber.toInteger())', 'localeFilters',
                          'packaging.dex.useLegacyPackaging = false', 'minifyEnabled true', 'shrinkResources true'):
                self.assertIn(token, text)
            self.assertNotIn('applicationIdSuffix', text)
            self.assertNotIn('leakcanary', text)

    def test_signer_comparison(self):
        pem = '-----BEGIN CERTIFICATE-----\nYWJj\nZA==\n-----END CERTIFICATE-----\n'
        reference = 'V3.0 Signer (minSdkVersion=28, maxSdkVersion=2147483647): certificate DN: CN=Test\n' + pem
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'output'
            candidate = Path(tmp) / 'FoxlauncherClassic.apk'
            for cert, status in [(pem, 'same-signer-as-6'), (pem.replace('ZA==', 'ZQ=='), 'different-signer-from-6')]:
                output.write_text('')
                report = 'Signer #1 certificate DN: CN=Test\n' + cert
                with patch.dict(os.environ, GITHUB_OUTPUT=str(output)), patch('sys.stdout', new_callable=io.StringIO), \
                        patch('subprocess.check_output', side_effect=[reference, report]) as verify:
                    compare_signers('apksigner', 'reference.apk', candidate)
                    self.assertEqual(verify.call_args_list[1].args[0], ['apksigner', 'verify', '--print-certs-pem', candidate])
                self.assertEqual(output.read_text(), f'compatibility={status}\n')
                signing = (Path(tmp) / 'signing.txt').read_text()
                self.assertIn(hashlib.sha256(b'abcd').hexdigest(), signing)
                self.assertIn(status, signing)
            for invalid in ['', pem * 2, pem + '-----BEGIN CERTIFICATE-----', pem.replace('YWJj\nZA==', ''),
                            pem.replace('ZA==', 'Z'), pem.replace('CERTIFICATE', 'PUBLIC KEY')]:
                with patch('subprocess.check_output', side_effect=[reference, invalid]), self.assertRaises(ValueError):
                    compare_signers('apksigner', 'reference.apk', candidate)
            with patch('subprocess.check_output', side_effect=subprocess.CalledProcessError(1, 'apksigner')), \
                    self.assertRaises(subprocess.CalledProcessError):
                compare_signers('apksigner', 'reference.apk', candidate)

    def test_home_and_quickstep(self):
        xml = '''<manifest xmlns:android="http://schemas.android.com/apk/res/android"
          package="com.ditz.foxlauncher.debug" android:versionCode="1600020107">
          <uses-permission android:name="android.permission.MONITOR_INPUT"/>
          <uses-permission android:name="android.permission.INTERNET"/>
          <uses-permission-sdk-23 android:name="android.permission.WAKE_LOCK"/>
          <uses-permission android:name="com.ditz.foxlauncher.debug.permission.READ_SETTINGS"/>
          <uses-permission android:name="android.permission.MANAGE_ACTIVITY_TASKS"/>
          <uses-permission android:name="android.permission.STATUS_BAR_SERVICE"/>
          <!-- privileged -->
          <application android:name="app.lawnchair.LawnchairApp">
          <activity android:name="app.lawnchair.LawnchairLauncher" android:exported="true">
          <intent-filter><action android:name="android.intent.action.MAIN"/>
          <category android:name="android.intent.category.HOME"/>
          <category android:name="android.intent.category.DEFAULT"/></intent-filter>
          </activity>
          <activity android:name="com.android.launcher3.secondarydisplay.SecondaryDisplayLauncher" android:exported="true">
          <intent-filter><action android:name="android.intent.action.MAIN"/>
          <category android:name="android.intent.category.SECONDARY_HOME"/>
          <category android:name="android.intent.category.DEFAULT"/></intent-filter>
          </activity>
          <activity android:name="com.android.quickstep.RecentsActivity"/>
          <service android:name="com.android.quickstep.TouchInteractionService"
            android:exported="true" android:directBootAware="true"
            android:permission="android.permission.STATUS_BAR_SERVICE">
            <intent-filter><action android:name="android.intent.action.QUICKSTEP_SERVICE"/></intent-filter>
          </service>
          <meta-data android:name="xyz.paphonb.quickstepswitcher.minSdk" android:value="35"/>
          <meta-data android:name="xyz.paphonb.quickstepswitcher.maxSdk" android:value="37"/>
          <provider android:authorities="com.ditz.foxlauncher.debug.settings"/>
          </application></manifest>'''
        policy = ET.parse(Path('xos') / POLICY).find('privapp-permissions')
        xml = xml.replace('<!-- privileged -->', ''.join(f'<uses-permission android:name="{p.get("name")}"/>' for p in policy))
        check_manifest(xml, 7)
        with self.assertRaisesRegex(ValueError, 'CAPTURE_BLACKOUT_CONTENT'):
            check_manifest(xml.replace('android.permission.INTERNET', 'android.permission.CAPTURE_BLACKOUT_CONTENT'), 7)
        for tag in ('uses-permission', 'uses-permission-sdk-23', 'uses-permission-sdk-m'):
            extra = f'<{tag} android:name="android.permission.READ_LOGS" android:maxSdkVersion="36"/>'
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, 'READ_LOGS'):
                check_manifest(xml.replace('<application ', extra + '<application '), 7)
            check_manifest(xml.replace('<application ', extra.replace('36', '35') + '<application '), 7)
        with self.assertRaisesRegex(ValueError, 'Missing SP09 permission declarations'):
            check_manifest(xml.replace('android.permission.MONITOR_INPUT"',
                                       'android.permission.MONITOR_INPUT" android:maxSdkVersion="35"'), 7)
        for old, new in [('.debug', ''), ('true', 'false'),
                         ('1600020107', '1600020100'), ('<application ', '<application android:debuggable="true" '),
                         ('<category ', '</intent-filter><intent-filter><category '),
                         ('SECONDARY_HOME', 'HOME'), ('SecondaryDisplayLauncher', 'OtherLauncher'),
                         ('SecondaryDisplayLauncher" android:exported="true', 'SecondaryDisplayLauncher" android:exported="false'),
                         ('RecentsActivity', 'OtherActivity'), ('TouchInteractionService', 'OtherService'),
                         ('directBootAware="true"', 'directBootAware="false"'),
                         ('android:exported="true" android:direct', 'android:exported="false" android:direct'),
                         ('<service ', '<service android:enabled="false" '),
                         ('<service ', '<service android:process=":other" '),
                         ('MONITOR_INPUT', 'OTHER'), ('START_TASKS_FROM_RECENTS', 'OTHER'),
                         ('CONTROL_REMOTE_APP_TRANSITION_ANIMATIONS', 'OTHER'),
                         ('MANAGE_ACTIVITY_TASKS', 'OTHER'),
                         ('android:permission="android.permission.STATUS_BAR_SERVICE"',
                          'android:permission="android.permission.STATUS_BAR"'),
                         ('android:permission=', 'android:other='),
                         ('QUICKSTEP_SERVICE', 'OTHER'),
                         ('35', '0'), ('37', '100000'), ('maxSdk', 'missing'),
                         ('</service>', '''</service><service android:name="other"><intent-filter>
                          <action android:name="android.intent.action.QUICKSTEP_SERVICE"/></intent-filter></service>'''),
                         ('com.ditz.foxlauncher.debug.settings', 'app.lawnchair.debug.settings'),
                         ('com.ditz.foxlauncher.debug.settings', 'com.transsion.launcher3'),
                         ('.debug.settings', '.debug.settings;com.ditz.foxlauncher.debug.settings')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_manifest(xml.replace(old, new, 1), 7)

    def test_rom_target(self):
        resources = ET.parse('xos/overlay/frameworks/base/core/res/res/values/fox_recents.xml').getroot()
        self.assertEqual([(e.get('name'), e.text) for e in resources],
                         [('config_recentsComponentName', f'{PACKAGE}/{RECENTS}'),
                          ('config_secondaryHomePackage', PACKAGE)])
        root = ET.parse(Path('xos') / POLICY).getroot()
        self.assertEqual(root.tag, 'permissions')
        policy, = root
        self.assertEqual((policy.tag, policy.get('package')), ('privapp-permissions', PACKAGE))
        grants = ('ALLOW_SLIPPERY_TOUCHES BIND_APPWIDGET BROADCAST_CLOSE_SYSTEM_DIALOGS '
                  'CONTROL_REMOTE_APP_TRANSITION_ANIMATIONS MANAGE_ACTIVITY_TASKS MONITOR_INPUT '
                  'START_TASKS_FROM_RECENTS STATUS_BAR STATUS_BAR_SERVICE STOP_APP_SWITCHES')
        denials = ('ACCESS_CONTEXTUAL_SEARCH ACCESS_HIDDEN_PROFILES_FULL FORCE_STOP_PACKAGES '
                   'INTERACT_ACROSS_USERS MANAGE_USERS PACKAGE_USAGE_STATS WRITE_SECURE_SETTINGS')
        self.assertCountEqual([(p.tag, p.get('name')) for p in policy],
                               [(tag, 'android.permission.' + name) for tag, names in
                                [('permission', grants), ('deny-permission', denials)] for name in names.split()])
        overlay = ET.parse(Path('xos') / 'recents-overlay/AndroidManifest.xml').getroot()
        self.assertEqual(overlay.get('package'), 'com.ditz.foxlauncher.recents.overlay')
        self.assertEqual(overlay.find('overlay').get('{http://schemas.android.com/apk/res/android}targetPackage'), 'android')
        config = ET.parse(Path('xos') / 'overlay-config.xml').getroot().find('overlay')
        self.assertEqual(config.get('package'), 'com.ditz.foxlauncher.recents.overlay')
        self.assertEqual(config.get('enabled'), 'true')
        self.assertEqual(config.get('mutable'), 'false')
        values = ET.parse(Path('xos') / 'recents-overlay/res/values/config.xml').getroot()
        self.assertEqual([(e.get('name'), e.text) for e in values],
                         [('config_recentsComponentName', f'{PACKAGE}/{RECENTS}'),
                          ('config_secondaryHomePackage', PACKAGE)])

    def test_prebuilt_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, out = Path(tmp) / 'release.apk', Path(tmp) / 'bundle'
            lib = 'lib/arm64-v8a/libtest.so'
            for files, reason in [({'classes.dex': ZIP_STORED}, 'Missing ARM64'),
                                  ({lib: ZIP_STORED}, 'Missing classes.dex'),
                                  ({'classes.dex': ZIP_STORED, lib: ZIP_DEFLATED}, 'Compressed native'),
                                  ({'classes.dex': ZIP_STORED, lib: ZIP_STORED, 'classes2.dex': ZIP_DEFLATED}, 'Compressed DEX'),
                                  ({'classes.dex': ZIP_STORED, lib: ZIP_STORED, 'lib/x86/test.so': ZIP_STORED}, 'Unexpected ABI')]:
                with ZipFile(source, 'w') as archive:
                    for name, compression in files.items():
                        archive.writestr(name, b'fixture', compression)
                with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                    stage_prebuilt(source, out)
                self.assertFalse(out.exists())
            with ZipFile(source, 'w') as archive:
                archive.writestr('classes.dex', b'fixture')
                archive.writestr(lib, b'fixture')
            stage_prebuilt(source, out)
            bp = (out / 'Android.bp').read_text()
            for field in ('name: "FoxlauncherClassic"', 'apk: "FoxlauncherClassic.apk"',
                          'preprocessed: true', 'privileged: true', f'required: ["{POLICY}"]',
                          'name: "FoxlauncherRecentsOverlay"', 'runtime_resource_overlay',
                          'system_ext_specific: true', 'manifest: "recents-overlay/AndroidManifest.xml"',
                          f'name: "{POLICY}"', f'src: "{POLICY}"', 'sub_dir: "permissions"'):
                self.assertIn(field, bp)
            self.assertEqual(bp.count('system_ext_specific: true'), 3)
            self.assertEqual((out / POLICY).read_bytes(), (Path('xos') / POLICY).read_bytes())
            product = (out / 'product.mk').read_text()
            self.assertIn('PRODUCT_PACKAGES += FoxlauncherClassic FoxlauncherRecentsOverlay', product)
            self.assertIn('PRODUCT_PACKAGE_OVERLAYS += $(call my-dir)/overlay', product)
            self.assertIn('$(call my-dir)/overlay-config.xml:$(TARGET_COPY_OUT_SYSTEM_EXT)/overlay/config/config.xml', product)
            self.assertTrue((out / 'overlay/frameworks/base/core/res/res/values/fox_recents.xml').is_file())
            self.assertTrue((out / 'recents-overlay/AndroidManifest.xml').is_file())
            self.assertTrue((out / 'recents-overlay/res/values/config.xml').is_file())
            self.assertEqual((out / 'overlay-config.xml').read_bytes(), (Path('xos') / 'overlay-config.xml').read_bytes())
            self.assertEqual((out / 'FoxlauncherClassic.apk').read_bytes(), source.read_bytes())
            self.assertEqual((out / 'FoxlauncherClassic.apk.sha256').read_text(),
                             hashlib.sha256(source.read_bytes()).hexdigest() + '  FoxlauncherClassic.apk\n')

    def test_secondary_home(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(customize, 'ROOT', Path(tmp)), \
                patch.object(customize, 'APP', Path(tmp) / 'lawnchair'):
            manifest = customize.APP / 'AndroidManifest.xml'
            layout = customize.ROOT / 'res/layout/search_container_all_apps.xml'
            view = customize.ROOT / 'src/com/android/launcher3/allapps/SecondaryLauncherAllAppsContainerView.java'
            for file in (manifest, layout, view):
                file.parent.mkdir(parents=True)
            manifest.write_text('''        <activity
            android:name="com.android.launcher3.secondarydisplay.SecondaryDisplayLauncher"
            tools:node="remove" /><activity other="keep"/>''')
            layout.write_text('<AppsSearchContainerLayout id="@id/search_container_all_apps"/>')
            view.write_text('import android.util.AttributeSet;\n'
                            '    protected void updateBackgroundVisibility(DeviceProfile deviceProfile) {}')
            customize.secondary_home()
            self.assertEqual(manifest.read_text(), '<activity other="keep"/>')
            self.assertEqual((customize.APP / 'res/layout/fox_secondary_search.xml').read_bytes(), layout.read_bytes())
            self.assertIn('inflate(R.layout.fox_secondary_search, this, false)', view.read_text())

    def test_classic_home(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(customize, 'ROOT', Path(tmp)), \
                patch.object(customize, 'SRC', Path(tmp) / 'src'):
            model = customize.ROOT / 'src/com/android/launcher3/model'
            model.mkdir(parents=True)
            db, loader, task, finder = [model / (name + '.java') for name in
                                        ('ModelDbController', 'LoaderTask', 'AddWorkspaceItemsTask', 'WorkspaceItemSpaceFinder')]
            db.write_text('''    private LauncherPrefs mPrefs;
            Consumer<ModelDbController> restoreTask = RestoreDbTask.createRestoreTask(mContext);
            restoreTask.accept(this);''')
            loader.write_text('''        try (LauncherModel.LoaderTransaction transaction = mModel.beginLoader(this)) {
            transaction.commit();
            mIsRestoreFromBackup = false;
        }
        TraceHelper.INSTANCE.endSection();''')
            task.write_text('''    private final WorkspaceItemSpaceFinder mItemSpaceFinder;
        mItemList = itemList;
        if (new ApplicationInfoWrapper(context,
                FileLog.d(LOG, "Adding item info to workspace: " + itemInfo);''')
            finder.write_text('''            screenId = mModel.getModelDbController().getNewScreenId();
            workspaceScreens.add(screenId);''')
            settings = customize.SRC / 'ui/preferences/destinations/HomeScreenPreferences.kt'
            settings.parent.mkdir(parents=True)
            settings.write_text('''import app.lawnchair.ui.preferences.components.HomeLayoutSettings
        val showDeckLayout = prefs2.showDeckLayout.getAdapter().state.value

        if (showDeckLayout) {
            HomeLayoutSettings()
        }
            val addIconToHomeAdapter = prefs.addIconToHome.getAdapter()''')
            customize.classic_home()
            self.assertIn('!RestoreDbTask.isPending', db.read_text())
            self.assertIn('RESTORED_DB_FILE_NAME', db.read_text())
            self.assertIn('mNewHomeDb = null;', db.read_text())
            text = loader.read_text()
            order = [text.index(s) for s in ('transaction.commit()', '!mIsRestoreFromBackup',
                     'mIsRestoreFromBackup = false', 'endSection()', 'takeNewHome', 'enqueueModelUpdateTask')]
            self.assertEqual(order, sorted(order))
            self.assertIn('this(itemList, itemSpaceFinder, false)', task.read_text())
            self.assertIn('!mIncludeSystemApps && new ApplicationInfoWrapper', task.read_text())
            self.assertLess(finder.read_text().index('while (workspaceScreens.contains'),
                            finder.read_text().index('workspaceScreens.add'))
            self.assertNotIn('HomeLayoutSettings', settings.read_text())
            self.assertIn('confirmationText = ', settings.read_text())
            for folder in ('values', 'values-in'):
                strings = ET.parse(f'fox/res/{folder}/fox_home.xml').findall('string')
                self.assertEqual({s.get('name') for s in strings}, {'fox_add_missing', 'fox_add_missing_confirm'})
            harness = customize.home_test_source()
            self.assertIn('!placed.add(app.componentName)', harness)
            self.assertNotIn('new AddWorkspaceItemsTask', harness)

    def test_system_gesture_paths(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(customize, 'ROOT', Path(tmp)), \
                patch.object(customize, 'SRC', Path(tmp) / 'src'):
            handler = customize.ROOT / 'quickstep/src/com/android/quickstep/AbsSwipeUpHandler.java'
            local = customize.SRC / 'gestures/VerticalSwipeTouchController.kt'
            handler.parent.mkdir(parents=True)
            local.parent.mkdir(parents=True)
            handler.write_text('''if (isCancel) { endTarget = LAST_TASK; }
                final boolean isSwipeUp = endVelocity < 0;
                return willGoToNewTask ? NEW_TASK : HOME;
                else if (mIsMotionPaused) { return RECENTS; }
                if (mDeviceState.isOverviewDisabled() && endTarget == RECENTS) { return LAST_TASK; }''')
            local.write_text('if ((ev.edgeFlags and Utilities.EDGE_NAV_BAR) != 0) {\n return false }')
            customize.check_gestures()
            for path, token in [(handler, 'HOME'), (handler, 'mIsMotionPaused'), (handler, 'isCancel'),
                                (handler, 'isOverviewDisabled'), (local, 'return false')]:
                source = path.read_text()
                path.write_text(source.replace(token, 'changed'))
                with self.subTest(token=token), self.assertRaises(ValueError):
                    customize.check_gestures()
                path.write_text(source)

    def test_gesture_decision_extraction(self):
        decision = '    private GestureEndTarget calculateEndTarget(\n        int example) { return HOME; }\n'
        boundary = '    private boolean isScrollingToNewTask()'
        test = customize.gesture_test_source('other code\n' + decision + boundary + ' { return true; }')
        self.assertEqual(test.count(decision), 1)
        self.assertNotIn('other code', test)
        self.assertNotIn(boundary, test)
        for source in (decision, boundary, decision * 2 + boundary, boundary + decision):
            with self.assertRaises(ValueError):
                customize.gesture_test_source(source)

    def test_quickstep_adapter(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(customize, 'ROOT', Path(tmp)), \
                patch.object(customize, 'SRC', Path(tmp) / 'src'):
            gradle = Path(tmp) / 'build.gradle'
            gradle.write_text('''            manifestPlaceholders.quickstepMinSdk = quickstepMinSdk
            manifestPlaceholders.quickstepMinSdk = "0"
            manifestPlaceholders.quickstepMaxSdk = "100000"
            buildConfigField "int", "QUICKSTEP_MIN_SDK", "0"
            buildConfigField "int", "QUICKSTEP_MAX_SDK", "100000"
''')
            page = customize.SRC / 'ui/preferences/destinations/GesturePreferences.kt'
            page.parent.mkdir(parents=True)
            page.write_text('        PreferenceGroup {\n        }')
            app = customize.SRC / 'LawnchairApp.kt'
            app.write_text('''    private fun checkRecentsComponent(): Boolean {
        val resId = resources.getIdentifier("config_recentsComponentName", "string", "android")
        if (resId == 0) {
            Log.d(TAG, "config_recentsComponentName not found, disabling recents")
            return false
        }

        val recentsComponent = ComponentName.unflattenFromString(resources.getString(resId))
        return recentsComponent != null
    }''')
            java = Path(tmp) / 'quickstep/src/com/android'
            service = java / 'quickstep/TouchInteractionService.java'
            launcher = java / 'launcher3/uioverrides/QuickstepLauncher.java'
            service.parent.mkdir(parents=True)
            launcher.parent.mkdir(parents=True)
            service.write_text('''        private final WeakReference<TouchInteractionService> mTis;
                tis.initInputMonitor("TISBinder#onInitialize()");
                executeForTaskbarManager(TaskbarManager::destroy);
        @VisibleForTesting
        public void injectFakeTrackpadForTesting() {}''')
            launcher.write_text('    private void onTISConnected(TISBinder binder) {}')
            customize.quickstep()
            self.assertIn('val recentsComponent = configuredRecents()', app.read_text())
            self.assertIn('if (resId == 0) null else ComponentName.unflattenFromString', app.read_text())
            self.assertIn('mSystemUiInitialized = proxy != null;', service.read_text())
            self.assertIn('mSystemUiInitialized = false;', service.read_text())
            self.assertIn('return mSystemUiInitialized && tis != null', service.read_text())
            self.assertIn('tis.getInputEventReceiver(DEFAULT_DISPLAY) != null', service.read_text())
            self.assertIn('tis.getInputMonitorCompat(DEFAULT_DISPLAY) != null', service.read_text())
            self.assertIn('binder != null && binder.hasBottomGestureInput()', launcher.read_text())
            self.assertEqual(gradle.read_text().strip(), 'manifestPlaceholders.quickstepMinSdk = quickstepMinSdk')
            self.assertEqual(page.read_text().count('BottomNavigationStatus()'), 1)
            self.assertEqual(page.with_name('BottomNavigationStatus.kt').read_bytes(),
                             Path('fox/BottomNavigationStatus.kt').read_bytes())
            with self.assertRaises(ValueError):
                customize.quickstep()

    def test_branding_preserves_credits_and_links(self):
        xml = '''<!-- Lawnchair --><string name="license">Lawnchair</string>
          <string name="welcome">Welcome to Lawnchair!</string>
          <string name="help">https://github.com/LawnchairLauncher/Lawnchair</string>'''
        self.assertEqual(customize.brand_strings(xml), xml.replace('to Lawnchair!', 'to Foxlauncher!'))

    def test_navigation_strings(self):
        for path in Path('fox/res').rglob('*.xml'):
            ET.parse(path)
        en, id_ = [{s.get('name') for s in ET.parse(f'fox/res/{folder}/fox.xml').findall('string')}
                   for folder in ('values', 'values-in')]
        self.assertEqual(en, id_)
        status = Path('fox/BottomNavigationStatus.kt').read_text()
        for name in en:
            self.assertIn(f'R.string.{name}', status)
        for folder in ('values', 'values-in'):
            resources = ET.parse(f'fox/res/{folder}/fox.xml')
            for key in ('fox_recents_provider', 'fox_secondary_home'):
                self.assertEqual(resources.find(f'string[@name="{key}"]').text.count('%1$s'), 1)
