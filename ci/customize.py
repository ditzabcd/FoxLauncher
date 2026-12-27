"""Apply the reviewed Foxlauncher changes to a disposable, pinned Actions checkout."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


UPSTREAM = '1ca9f981d8a37955118801e244d944262ae44274'
ROOT = Path('lawnchair')
APP = ROOT / 'lawnchair'
SRC = APP / 'src/app/lawnchair'
FOX = Path('fox')


def change(path, *pairs):
    text = path.read_text()
    for old, new in pairs:
        if text.count(old) != 1:
            raise ValueError(f'{path}: expected one occurrence of {old!r}')
        text = text.replace(old, new)
    path.write_text(text)


def section(path, start, end, replacement):
    text = path.read_text()
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) >= text.index(end):
        raise ValueError(f'{path}: review section {start!r} to {end!r}')
    change(path, (text[text.index(start):text.index(end)], replacement))


def add(source, target):
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


# Only display strings. Leave license notices, sponsorship, links and identifiers intact.
def brand_strings(xml):
    def rename(match):
        start, name, text = match.groups()
        if not name or re.search(
                r'copyright|license|credit|contributor|attribution|sponsor|team', name, re.I):
            return match[0]
        text = re.sub(r'<[^>]+>|https?://[^\s<]+|(?<![\w./@])Lawnchair(?![\w/]|\.\w)',
                      lambda m: 'Foxlauncher' if m[0] == 'Lawnchair' else m[0], text)
        return start + text + '</string>'
    return re.sub(r'<!--.*?-->|(<string\s+name="([\w.]+)"[^>]*(?<!/)>)(.*?)</string>',
                  rename, xml, flags=re.S)


def classic_build():
    gradle = ROOT / 'build.gradle'
    if not all(flag in gradle.read_text() for flag in ('minifyEnabled true', 'shrinkResources true')):
        raise ValueError('Review upstream release shrinking')
    # WM Shell contributes this request to the merged APK. Home and Recents don't need it.
    change(ROOT / 'wmshell/AndroidManifest.xml',
           ('    <uses-permission android:name="android.permission.CAPTURE_BLACKOUT_CONTENT" />\n', ''))
    change(gradle,
           ("applicationId 'app.lawnchair'", "applicationId 'com.ditz.foxlauncher.debug'"),
           ('            applicationIdSuffix ".debug"\n', ''),
           ('        versionCode 16_00_02_01_00',
            '        versionCode(16_00_02_01_00 + ciRunNumber.toInteger())\n'
            '        ndk.abiFilters.add("arm64-v8a")'),
           ('        generateLocaleConfig true',
            '        generateLocaleConfig true\n        localeFilters.addAll(["en", "in", "id"])'),
           ('    packagingOptions.resources.excludes += [',
            '    packaging.dex.useLegacyPackaging = false\n'
            '    packagingOptions.resources.excludes += ['),
           ('"derived_app_name", "Lawnchair (Debug)"', '"derived_app_name", "Foxlauncher"'),
           ('"derived_app_name", "Lawnchair"', '"derived_app_name", "Foxlauncher"'),
           ('            resValue("string", "launcher_component",',
            '            if (applicationId != null) resValue("string", "launcher_component",'),
           ('output.outputFileName.set("Lawnchair.', 'output.outputFileName.set("Foxlauncher.'),
           ('    debugImplementation libs.leakcanary.android\n', ''),
           ('    debugImplementation libs.leakcanary.androidstudio\n', ''))


def identity():
    for manifest in ('AndroidManifest-common.xml', 'quickstep/AndroidManifest.xml',
                     'quickstep/AndroidManifest-launcher.xml'):
        change(ROOT / manifest, ('android:icon="@drawable/ic_launcher_home"',
                                 'android:icon="@mipmap/fox_home"'))
    change(APP / 'AndroidManifest.xml', ('@mipmap/ic_launcher_home', '@mipmap/fox_home'),
           ('@mipmap/ic_settings', '@mipmap/fox_home'),
           ('android:scheme="lawnchair"', 'android:scheme="foxlauncher"'),
           ('app.lawnchair.START_ACTION', '${applicationId}.START_ACTION'))
    change(SRC / 'gestures/ui/LawnchairShortcutActivity.kt',
           ('const val START_ACTION = "app.lawnchair.START_ACTION"',
            'const val START_ACTION = com.android.launcher3.BuildConfig.APPLICATION_ID + ".START_ACTION"'))
    change(SRC / 'ui/preferences/navigation/PreferenceRoutes.kt',
           ('private const val URI = "lawnchair://settings"',
            'private const val URI = "foxlauncher://settings"'))
    change(SRC / 'ui/preferences/about/About.kt', ('R.drawable.ic_launcher_home_comp', 'R.drawable.fox_mark'))
    for path in (FOX / 'res').rglob('*.xml'):
        add(path, APP / path.relative_to(FOX))
    for base in (APP, ROOT, ROOT / 'quickstep'):
        for path in base.glob('res/values*/strings*.xml'):
            xml = path.read_text()
            branded = brand_strings(xml)
            if branded != xml:
                path.write_text(branded)
    if 'Welcome to Foxlauncher!' not in (APP / 'res/values/strings.xml').read_text():
        raise ValueError('Check the onboarding strings')


def quickstep():
    # Use the same SDK bounds as release for both QuickSwitch and LawnchairApp.
    change(ROOT / 'build.gradle', ('''            manifestPlaceholders.quickstepMinSdk = "0"
            manifestPlaceholders.quickstepMaxSdk = "100000"
            buildConfigField "int", "QUICKSTEP_MIN_SDK", "0"
            buildConfigField "int", "QUICKSTEP_MAX_SDK", "100000"
''', ''))
    destinations = SRC / 'ui/preferences/destinations'
    add(FOX / 'BottomNavigationStatus.kt', destinations / 'BottomNavigationStatus.kt')
    change(destinations / 'GesturePreferences.kt',
           ('        PreferenceGroup {', '        BottomNavigationStatus()\n        PreferenceGroup {'))
    # Settings re-reads the framework resource; the running Quickstep uses its startup value.
    change(SRC / 'LawnchairApp.kt',
           ('    private fun checkRecentsComponent(): Boolean {',
            '    internal fun configuredRecents(): ComponentName? {'),
           ('''        if (resId == 0) {
            Log.d(TAG, "config_recentsComponentName not found, disabling recents")
            return false
        }

        val recentsComponent = ComponentName.unflattenFromString(resources.getString(resId))''',
            '''        return if (resId == 0) null else ComponentName.unflattenFromString(resources.getString(resId))
    }

    private fun checkRecentsComponent(): Boolean {
        val recentsComponent = configuredRecents()'''))
    # Read the existing connection on demand; never bind a second service from Settings.
    java = ROOT / 'quickstep/src/com/android'
    change(java / 'quickstep/TouchInteractionService.java',
           ('        private final WeakReference<TouchInteractionService> mTis;',
            '        private final WeakReference<TouchInteractionService> mTis;\n'
            '        private boolean mSystemUiInitialized;'),
           ('                tis.initInputMonitor("TISBinder#onInitialize()");',
            '                tis.initInputMonitor("TISBinder#onInitialize()");\n'
            '                mSystemUiInitialized = proxy != null;'),
           ('                executeForTaskbarManager(TaskbarManager::destroy);',
            '                mSystemUiInitialized = false;\n'
            '                executeForTaskbarManager(TaskbarManager::destroy);'),
           ('        @VisibleForTesting\n        public void injectFakeTrackpadForTesting()',
            '''        public boolean hasBottomGestureInput() {
            TouchInteractionService tis = mTis.get();
            return mSystemUiInitialized && tis != null && tis.getInputMonitorCompat(DEFAULT_DISPLAY) != null
                    && tis.getInputEventReceiver(DEFAULT_DISPLAY) != null;
        }

        @VisibleForTesting
        public void injectFakeTrackpadForTesting()'''))
    change(java / 'launcher3/uioverrides/QuickstepLauncher.java',
           ('    private void onTISConnected(TISBinder binder) {',
            '''    public boolean hasBottomGestureInput() {
        TISBinder binder = mTISBindHelper == null ? null : mTISBindHelper.getBinder();
        return binder != null && binder.hasBottomGestureInput();
    }

    private void onTISConnected(TISBinder binder) {'''))


def secondary_home():
    # The common manifest already declares MAIN/SECONDARY_HOME. Lawnchair removes it.
    change(APP / 'AndroidManifest.xml', ('''        <activity
            android:name="com.android.launcher3.secondarydisplay.SecondaryDisplayLauncher"
            tools:node="remove" />''', ''))
    # Lawnchair's primary search view assumes a LawnchairLauncher context.
    layout = ROOT / 'res/layout/search_container_all_apps.xml'
    add(layout, APP / 'res/layout/fox_secondary_search.xml')
    view = ROOT / 'src/com/android/launcher3/allapps/SecondaryLauncherAllAppsContainerView.java'
    change(view, ('import android.util.AttributeSet;', '''import android.util.AttributeSet;
import android.view.View;
import com.android.launcher3.R;'''),
           ('    protected void updateBackgroundVisibility(DeviceProfile deviceProfile) {}',
            '''    protected void updateBackgroundVisibility(DeviceProfile deviceProfile) {}

    @Override
    protected View inflateSearchBar() {
        return getLayoutInflater().inflate(R.layout.fox_secondary_search, this, false);
    }'''))


def defaults():
    change(SRC / 'preferences/PreferenceManager.kt',
           ('"pref_launcherTheme", "system"', '"pref_launcherTheme", "dark"'),
           ('"pref_wallpaperScrolling", true', '"pref_wallpaperScrolling", false'))
    change(SRC / 'preferences2/PreferenceManager2.kt', *[
        (f'"{key}"),\n        defaultValue = true,', f'"{key}"),\n        defaultValue = false,')
        for key in ('enable_global_prediction', 'enable_wallpaper_depth_effect')])
    change(APP / 'res/values/config.xml',
           ('"config_default_accent_color" translatable="false">no_default',
            '"config_default_accent_color" translatable="false">custom|#FFC5CBD3'),
           *[(f'"config_default_{key}">true</bool>', f'"config_default_{key}">false</bool>')
             for key in ('enable_smartspace', 'always_reload_icons', 'show_scrollbar', 'live_information_enabled',
                          'live_information_show_announcements', 'show_suggested_apps_at_drawer_top')])
    change(APP / 'res/values/colors.xml', *[
        (f'"{name}">@color/system_{old}', f'"{name}">@color/fox_{new}')
        for name, old, new in [('background_device_default_dark', 'neutral1_900', 'background'),
                               ('background_floating_device_default_dark', 'neutral2_900', 'surface'),
                               ('surface_dark', 'neutral1_800', 'surface'),
                               ('surface_header_dark', 'neutral1_700', 'elevated'),
                               ('surface_variant_dark', 'neutral1_700', 'card')]])
    change(SRC / 'ui/theme/Theme.kt',
           ('import android.graphics.Color\n', 'import android.graphics.Color\nimport com.android.launcher3.R\n'),
           ('    return colorScheme.toComposeColorScheme(isDark = darkTheme)',
             (FOX / 'Theme.kt.inc').read_text().rstrip()))


def classic_home():
    model = ROOT / 'src/com/android/launcher3/model'
    add(FOX / 'ClassicHome.java', model / 'ClassicHome.java')
    # A reset during grid migration also sets EMPTY_DATABASE_CREATED. Only arm on first open.
    change(model / 'ModelDbController.java',
           ('    private LauncherPrefs mPrefs;', '''    private LauncherPrefs mPrefs;
    private String mNewHomeDb;

    boolean takeNewHome(String dbName) {
        boolean fresh = dbName != null && dbName.equals(mNewHomeDb);
        mNewHomeDb = null;
        return fresh;
    }'''),
           ('            Consumer<ModelDbController> restoreTask = RestoreDbTask.createRestoreTask(mContext);',
            '''            boolean firstOpen = !(mContext instanceof SandboxContext)
                    && !(mContext instanceof PreviewContext) && mPrefs.get(DB_FILE).isEmpty()
                    && !RestoreDbTask.isPending(mContext)
                    && !mPrefs.get(LauncherPrefs.IS_FIRST_LOAD_AFTER_RESTORE)
                    && java.util.Arrays.stream(mContext.databaseList()).noneMatch(name ->
                            name.startsWith("launcher.") || name.startsWith("launcher_")
                            || name.equals(app.lawnchair.backup.LawnchairBackup.RESTORED_DB_FILE_NAME));
            Consumer<ModelDbController> restoreTask = RestoreDbTask.createRestoreTask(mContext);'''),
           ('            restoreTask.accept(this);', '''            restoreTask.accept(this);
            if (firstOpen && mPrefs.get(getEmptyDbCreatedKey())) {
                mNewHomeDb = dbFile;
            }'''))
    # The model rejects update tasks until LoaderTransaction.close() has cleared mLoaderTask.
    change(model / 'LoaderTask.java',
           ('        try (LauncherModel.LoaderTransaction transaction = mModel.beginLoader(this)) {',
            '''        boolean loadedHome = false;
        try (LauncherModel.LoaderTransaction transaction = mModel.beginLoader(this)) {'''),
           ('            transaction.commit();', '''            transaction.commit();
            loadedHome = !mIsRestoreFromBackup && !mIsSafeModeEnabled
                    && mUserManager.isUserUnlocked() && mParams.getLoadNonWorkspaceItems()
                    && mParams.getSanitizeData()
                    && mParams.getWorkspaceSelection().isEmpty() && Objects.equals(mIDP.dbFile, mDbName);'''),
           ('        TraceHelper.INSTANCE.endSection();', '''        TraceHelper.INSTANCE.endSection();
        if (loadedHome && mModel.isModelLoaded()
                && mModel.getModelDbController().takeNewHome(mDbName)) {
            mModel.enqueueModelUpdateTask(new ClassicHome());
        }'''))
    change(model / 'AddWorkspaceItemsTask.java',
           ('    private final WorkspaceItemSpaceFinder mItemSpaceFinder;',
            '''    private final WorkspaceItemSpaceFinder mItemSpaceFinder;
    private final boolean mIncludeSystemApps;'''),
           ('        mItemList = itemList;', '''        this(itemList, itemSpaceFinder, false);
    }

    AddWorkspaceItemsTask(List<Pair<ItemInfo, Object>> itemList,
            WorkspaceItemSpaceFinder itemSpaceFinder, boolean includeSystemApps) {
        mIncludeSystemApps = includeSystemApps;
        mItemList = itemList;'''),
           ('if (new ApplicationInfoWrapper(context,', 'if (!mIncludeSystemApps && new ApplicationInfoWrapper(context,'),
           ('                FileLog.d(LOG, "Adding item info to workspace: " + itemInfo);',
            '''                if (!mIncludeSystemApps) {
                    FileLog.d(LOG, "Adding item info to workspace: " + itemInfo);
                }'''))
    change(model / 'WorkspaceItemSpaceFinder.java',
           ('            screenId = mModel.getModelDbController().getNewScreenId();',
            '''            screenId = mModel.getModelDbController().getNewScreenId();
            // Pages allocated in this batch are not in the database yet.
            while (workspaceScreens.contains(screenId)) screenId++;'''))
    change(SRC / 'ui/preferences/destinations/HomeScreenPreferences.kt',
           ('import app.lawnchair.ui.preferences.components.HomeLayoutSettings\n', ''),
           ('''        val showDeckLayout = prefs2.showDeckLayout.getAdapter().state.value

        if (showDeckLayout) {
            HomeLayoutSettings()
        }
''', ''),
           ('            val addIconToHomeAdapter = prefs.addIconToHome.getAdapter()',
            '''            val model = LawnchairApp.launcher?.model
            if (!lockHomeScreenAdapter.state.value && model != null && model.isModelLoaded()) {
                ClickablePreference(
                    label = stringResource(R.string.fox_add_missing),
                    confirmationText = stringResource(R.string.fox_add_missing_confirm),
                    onClick = { model.enqueueModelUpdateTask(com.android.launcher3.model.ClassicHome()) },
                )
            }
            val addIconToHomeAdapter = prefs.addIconToHome.getAdapter()'''))


def home_test_source():
    code = (FOX / 'ClassicHome.java').read_text()
    loop = code[code.index('        Set<ComponentName> placed'):code.index('        if (missing.isEmpty())')]
    return Path('ci/HomeCases.java.in').read_text().replace('// SELECT_ICONS', loop)


def workspace_swipes():
    # Both local vertical actions and the default shade use this workspace hit test.
    change(ROOT / 'src/com/android/launcher3/Workspace.java',
           ('child instanceof BubbleTextView || child instanceof FolderIcon)\n'
            '                    || child.getVisibility() != VISIBLE',
            'child instanceof BubbleTextView || child instanceof FolderIcon\n'
            '                    || child instanceof AppWidgetHostView)\n'
            '                    || child.getVisibility() != VISIBLE'),
           ('        View touchedIcon = findIconAtPosition(x, y);',
            '        View touchedIcon = findIconAtPosition(x, y);\n'
            '        if (vertical && touchedIcon instanceof AppWidgetHostView) return true;'))
    shade = ROOT / 'quickstep/src/com/android/launcher3/uioverrides/touchcontrollers/StatusBarTouchController.java'
    change(shade, ('    private boolean canInterceptTouch(MotionEvent ev) {',
                   '''    private boolean canInterceptTouch(MotionEvent ev) {
        if ((ev.getEdgeFlags() & Utilities.EDGE_NAV_BAR) != 0) return false;
        if (mLauncher instanceof Launcher home && home.getHotseat() != null
                && home.getHotseat().isTouchOnIconWithSwipeGesture(ev.getX(), ev.getY(), true)) {
            return false;
        }'''))
    local = SRC / 'gestures/VerticalSwipeTouchController.kt'
    change(local, ('it != prefs.swipeUpGestureHandler.defaultValue && it !is GestureHandlerConfig.OpenAppDrawer',
                   'it !is GestureHandlerConfig.NoOp'))
    section(local, '    private var currentMillis', '    // LC: a touch',
            '''    private var released = false
    private var dragY = 0f
    private var maxPointerCount = 0

''')
    section(local, '        } else if (downOnPagedDock', '        onControllerTouchEvent(ev)',
            '''        } else if (!noIntercept && ev.actionMasked == MotionEvent.ACTION_MOVE) {
            val dx = ev.x - downX
            val dy = ev.y - downY
            noIntercept = if (downOnPagedDock) {
                HorizontalSwipeFilter.isHorizontalSwipe(dx, dy, touchSlop / 2f)
            } else {
                dx.absoluteValue >= touchSlop && dx.absoluteValue >= dy.absoluteValue
            }
        }
        if (noIntercept) return false
        detector.setDetectableScrollConditions(getSwipeDirection(maxOf(maxPointerCount, ev.pointerCount)), false)
''')
    section(local, '        // We don\'t need to check', '        return detector.onTouchEvent(ev)',
            '''        maxPointerCount = maxOf(maxPointerCount, ev.pointerCount)
        // BaseSwipeDetector also invokes onDragEnd for ACTION_CANCEL.
        released = ev.actionMasked == MotionEvent.ACTION_UP
''')
    section(local, '    override fun onDragStart', '    private fun getSwipeDirection',
            '''    override fun onDragStart(start: Boolean) {
        dragY = 0f
    }

    override fun onDrag(displacement: PointF, motionEvent: MotionEvent): Boolean {
        dragY = displacement.y
        return true
    }

    override fun onDragEnd(velocity: PointF) {
        val pointers = maxPointerCount
        maxPointerCount = 0
        detector.finishedScrolling()
        if (!released || velocity.y.absoluteValue <= TRIGGER_VELOCITY ||
            velocity.y.absoluteValue <= velocity.x.absoluteValue || velocity.y * dragY <= 0f
        ) return
        val up = velocity.y < 0f
        when {
            pointers == 1 && up && overrideSwipeUp -> gestureController.onSwipeUp()
            pointers == 1 && !up && overrideSwipeDown -> gestureController.onSwipeDown()
            pointers == 2 && up && overrideTwoFingerSwipeUp -> gestureController.onTwoFingerSwipeUp()
            pointers == 2 && !up && overrideTwoFingerSwipeDown -> gestureController.onTwoFingerSwipeDown()
        }
    }

''')
    section(local, '    private fun computeVelocity(', '        private const val TRIGGER_VELOCITY',
            '    companion object {\n')


def classic_search():
    java = ROOT / 'src/com/android/launcher3'
    # Keep the search state, work tab, private space and secondary display intact.
    change(java / 'allapps/AlphabeticalAppsList.java',
           ('            boolean addApps = true;',
            '            boolean addApps = !(mActivityContext instanceof com.android.launcher3.Launcher);'))
    change(java / 'touch/AbstractStateChangeTouchController.java',
           ('''        return (isDragTowardPositive && !mIsTrackpadReverseScroll)
                || (!isDragTowardPositive && mIsTrackpadReverseScroll);''',
            '        return false; // Classic Home opens search through the configured gesture.'))
    change(java / 'Launcher.java',
           ('        DiscoveryBounce.showForHomeIfNeeded(this);\n', ''),
           ('mAppsView.getSearchUiManager().getEditText().requestFocus();',
            'mAppsView.getSearchUiManager().getEditText().showKeyboard();'),
           ('        getStateManager().goToState(ALL_APPS, alreadyOnHome);',
            '''        if (tab == ActivityAllAppsContainerView.AdapterHolder.MAIN) {
            mAppsView.getSearchUiManager().setDirectFocus(true);
        }
        getStateManager().goToState(ALL_APPS, alreadyOnHome);'''))
    label = 'R.string.gesture_handler_open_app_search'
    for file, receiver in [('views/OptionsPopupView.java', 'launcher'),
                           ('views/AccessibilityActionsView.java', 'l'),
                           ('util/KeyboardShortcutsDelegate.java', 'mLauncher')]:
        change(java / file, (f'{receiver}.getStateManager().goToState(ALL_APPS);',
                             f'{receiver}.toggleAllApps(true);'))
    change(java / 'util/KeyboardShortcutsDelegate.java', ('R.string.all_apps_button_label', label))
    # Keep stored popup IDs and the old serialized drawer gesture usable after upgrades.
    popup = SRC / 'ui/popup/LauncherOptionsPopup.kt'
    for anchor in ('"all_apps" to OptionItem(', '"enterAllApps" to OptionItem('):
        prefix = anchor + '\n                launcher,\n                '
        change(popup, (prefix + 'R.string.all_apps_button_label', prefix + label))
    change(popup, ('label = R.string.all_apps_button_label', 'label = ' + label))
    change(SRC / 'preferences2/PreferenceManager2.kt',
           ('defaultValue = GestureHandlerConfig.OpenAppDrawer,', 'defaultValue = GestureHandlerConfig.OpenAppSearch,'))
    change(SRC / 'gestures/config/GestureHandlerOptions.kt',
           ('    GestureHandlerOption.OpenAppDrawer,\n    GestureHandlerOption.OpenAppSearch,\n    GestureHandlerOption.OpenSearch,',
            '    GestureHandlerOption.OpenAppSearch,\n    GestureHandlerOption.OpenSearch,'))
    change(SRC / 'gestures/config/GestureHandlerConfig.kt',
           ('Simple(R.string.gesture_handler_open_app_drawer, ::OpenAppDrawerGestureHandler)',
            'Simple(R.string.gesture_handler_open_app_search, ::OpenAppSearchGestureHandler)'))
    change(SRC / 'allapps/AllAppsSearchInput.kt', ('hideSearchBar = prefs2.hideAppDrawerSearchBar.firstCached()',
                                                  'hideSearchBar = false'))
    change(java / 'allapps/ActivityAllAppsContainerView.java',
           ('return PreferenceCacheExtensionsKt.firstCached(pref2.getHideAppDrawerSearchBar());',
            'return !(mActivityContext instanceof com.android.launcher3.Launcher)\n'
            '                && PreferenceCacheExtensionsKt.firstCached(pref2.getHideAppDrawerSearchBar());'))
    prefs = SRC / 'ui/preferences'
    search = prefs / 'components/search/DrawerSearchPreferences.kt'
    change(search, ('    val showDrawerSearchBar = !prefs2.hideAppDrawerSearchBar.getAdapter()\n', ''))
    section(search, '    MainSwitchPreference(', '        PreferenceGroup(heading = stringResource(R.string.general_label))',
            '    androidx.compose.foundation.layout.Column(modifier = modifier) {\n')
    dashboard = prefs / 'destinations/PreferencesDashboard.kt'
    section(dashboard, '            ExpandAndShrink(\n                visible = !deckLayout.state.value,',
            '            PreferenceCategory(\n                label = stringResource(R.string.search_bar_label)', '')
    change(dashboard, ('        val deckLayout = prefs2.deckLayout.getAdapter()\n', ''),
           ('import app.lawnchair.ui.preferences.navigation.AppDrawer\n', ''))
    change(prefs / 'destinations/HomeScreenPreferences.kt',
           ('            val addIconToHomeAdapter = prefs.addIconToHome.getAdapter()',
            '''            NavigationActionPreference(
                label = stringResource(R.string.hidden_apps_label),
                destination = app.lawnchair.ui.preferences.navigation.AppDrawerHiddenApps,
            )
            val addIconToHomeAdapter = prefs.addIconToHome.getAdapter()'''))


def check_gestures():
    # Keep upstream's dispatch, cancellation and policy checks together when rebasing.
    handler = ROOT / 'quickstep/src/com/android/quickstep/AbsSwipeUpHandler.java'
    local = SRC / 'gestures/VerticalSwipeTouchController.kt'
    for path, required in [
        (handler, ('if (isCancel) { endTarget = LAST_TASK;',
                   'final boolean isSwipeUp = endVelocity < 0;',
                   'return willGoToNewTask ? NEW_TASK : HOME;',
                   'else if (mIsMotionPaused) { return RECENTS;',
                   'if (mDeviceState.isOverviewDisabled() && endTarget == RECENTS) { return LAST_TASK;')),
        (local, ('if ((ev.edgeFlags and Utilities.EDGE_NAV_BAR) != 0) { return false',)),
    ]:
        source = ' '.join(path.read_text().split())
        for branch in required:
            if branch not in source:
                raise ValueError(f'{path}: review gesture handling: {branch}')


def gesture_test_source(source):
    start = '    private GestureEndTarget calculateEndTarget('
    end = '    private boolean isScrollingToNewTask()'
    if source.count(start) != 1 or source.count(end) != 1:
        raise ValueError('Review Quickstep decision methods')
    methods = source[source.index(start):source.index(end, source.index(start))]
    return Path('ci/GestureCases.java.in').read_text().replace('// QUICKSTEP_METHODS', methods)


if __name__ == '__main__':
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Use the manual GitHub Actions workflow')
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() != UPSTREAM:
        raise SystemExit('Unexpected Lawnchair commit')
    classic_build()
    identity()
    quickstep()
    secondary_home()
    defaults()
    classic_home()
    workspace_swipes()
    classic_search()
    check_gestures()
    with tempfile.TemporaryDirectory() as directory:
        test = Path(directory) / 'GestureCases.java'
        handler = ROOT / 'quickstep/src/com/android/quickstep/AbsSwipeUpHandler.java'
        test.write_text(gesture_test_source(handler.read_text()))
        subprocess.run(['java', '-ea', test], check=True)
        home = Path(directory) / 'HomeCases.java'
        home.write_text(home_test_source())
        subprocess.run(['java', '-ea', home], check=True)
