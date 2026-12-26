import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import customize
from verify import PACKAGE, RECENTS, check_manifest, stage_prebuilt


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
        self.assertIn(':assembleLawnWithQuickstepGithubDebug', build['run'].split())
        self.assertIn('--no-scan', build['run'].split())
        upload = steps[-1]['with']
        self.assertEqual(upload['if-no-files-found'], 'error')
        self.assertEqual(upload['path'], 'bundle/')

    def test_home_and_quickstep(self):
        xml = '''<manifest xmlns:android="http://schemas.android.com/apk/res/android"
          package="com.ditz.foxlauncher.debug">
          <uses-permission android:name="android.permission.MONITOR_INPUT"/>
          <uses-permission android:name="android.permission.START_TASKS_FROM_RECENTS"/>
          <uses-permission android:name="android.permission.CONTROL_REMOTE_APP_TRANSITION_ANIMATIONS"/>
          <uses-permission android:name="android.permission.MANAGE_ACTIVITY_TASKS"/>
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
        check_manifest(xml)
        for old, new in [('.debug', ''), ('true', 'false'),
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
                         ('STATUS_BAR_SERVICE', 'STATUS_BAR'), ('QUICKSTEP_SERVICE', 'OTHER'),
                         ('35', '0'), ('37', '100000'), ('maxSdk', 'missing'),
                         ('</service>', '''</service><service android:name="other"><intent-filter>
                          <action android:name="android.intent.action.QUICKSTEP_SERVICE"/></intent-filter></service>'''),
                         ('com.ditz.foxlauncher.debug.settings', 'app.lawnchair.debug.settings'),
                         ('com.ditz.foxlauncher.debug.settings', 'com.transsion.launcher3'),
                         ('.debug.settings', '.debug.settings;com.ditz.foxlauncher.debug.settings')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_manifest(xml.replace(old, new, 1))

    def test_rom_target(self):
        resources = ET.parse('xos/overlay/frameworks/base/core/res/res/values/fox_recents.xml').getroot()
        self.assertEqual([(e.get('name'), e.text) for e in resources],
                         [('config_recentsComponentName', f'{PACKAGE}/{RECENTS}'),
                          ('config_secondaryHomePackage', PACKAGE)])

    def test_prebuilt_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, out = Path(tmp) / 'debug.apk', Path(tmp) / 'bundle'
            for compression in (ZIP_DEFLATED, ZIP_STORED):
                with ZipFile(source, 'w', compression) as archive:
                    archive.writestr('lib/arm64-v8a/libtest.so', b'fixture')
                if compression == ZIP_DEFLATED:
                    with self.assertRaisesRegex(ValueError, 'Compressed native'):
                        stage_prebuilt(source, out)
                    self.assertFalse(out.exists())
                else:
                    stage_prebuilt(source, out)
            bp = (out / 'Android.bp').read_text()
            for field in ('name: "FoxlauncherDebug"', 'apk: "FoxlauncherDebug.apk"',
                          'preprocessed: true', 'system_ext_specific: true'):
                self.assertIn(field, bp)
            product = (out / 'product.mk').read_text()
            self.assertIn('PRODUCT_PACKAGES += FoxlauncherDebug', product)
            self.assertIn('PRODUCT_PACKAGE_OVERLAYS += $(call my-dir)/overlay', product)
            self.assertTrue((out / 'overlay/frameworks/base/core/res/res/values/fox_recents.xml').is_file())
            self.assertEqual((out / 'FoxlauncherDebug.apk').read_bytes(), source.read_bytes())
            self.assertEqual((out / 'FoxlauncherDebug.apk.sha256').read_text(),
                             hashlib.sha256(source.read_bytes()).hexdigest() + '  FoxlauncherDebug.apk\n')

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
