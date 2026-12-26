package app.lawnchair.ui.preferences.destinations

import android.app.role.RoleManager
import android.content.Context
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.os.Build
import android.view.Display
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import app.lawnchair.LawnchairApp
import app.lawnchair.ui.preferences.components.controls.ClickablePreference
import app.lawnchair.ui.preferences.components.layout.PreferenceGroup
import com.android.launcher3.BuildConfig
import com.android.launcher3.R
import com.android.launcher3.util.DisplayController
import com.android.launcher3.util.NavigationMode
import com.android.quickstep.OverviewComponentObserver
import com.android.quickstep.RecentsAnimationDeviceState
import com.android.quickstep.SystemUiProxy

@Composable
internal fun BottomNavigationStatus() {
    val context = LocalContext.current
    var status by remember(context) { mutableStateOf(navigationStatus(context)) }
    PreferenceGroup(
        heading = stringResource(R.string.fox_bottom_edge),
        description = stringResource(R.string.fox_bottom_gestures),
    ) {
        ClickablePreference(
            label = stringResource(R.string.fox_check_navigation),
            subtitle = stringResource(status),
            onClick = { status = navigationStatus(context) },
        )
    }
}

private fun navigationStatus(context: Context): Int {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q ||
        Build.VERSION.SDK_INT !in BuildConfig.QUICKSTEP_MIN_SDK..BuildConfig.QUICKSTEP_MAX_SDK
    ) {
        return R.string.fox_unsupported_sdk
    }
    return try {
        when {
            context.getSystemService(RoleManager::class.java)?.isRoleHeld(RoleManager.ROLE_HOME) != true ->
                R.string.fox_missing_home
            DisplayController.getNavigationMode(context) != NavigationMode.NO_BUTTON ->
                R.string.fox_missing_gestures
            !LawnchairApp.isRecentsEnabled -> R.string.fox_missing_recents
            context.applicationInfo.flags and (ApplicationInfo.FLAG_SYSTEM or ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) == 0 ->
                R.string.fox_missing_system_app
            listOf("MONITOR_INPUT", "START_TASKS_FROM_RECENTS", "CONTROL_REMOTE_APP_TRANSITION_ANIMATIONS", "MANAGE_ACTIVITY_TASKS")
                .any { context.checkSelfPermission("android.permission.$it") != PackageManager.PERMISSION_GRANTED } ->
                R.string.fox_missing_permissions
            !SystemUiProxy.INSTANCE.get(context).isActive() -> R.string.fox_missing_system_ui
            LawnchairApp.launcher?.hasBottomGestureInput() != true -> R.string.fox_missing_input
            else -> {
                val state = RecentsAnimationDeviceState.REPOSITORY_INSTANCE.get(context).get(Display.DEFAULT_DISPLAY)
                    ?: return R.string.fox_status_unknown
                when {
                    state.isHomeDisabled || state.isOverviewDisabled || !state.canStartSystemGesture() ->
                        R.string.fox_gesture_blocked
                    !OverviewComponentObserver.INSTANCE.get(context).isHomeAndOverviewSame ->
                        R.string.fox_separate_overview
                    else -> R.string.fox_connected
                }
            }
        }
    } catch (_: RuntimeException) {
        R.string.fox_status_unknown
    }
}
