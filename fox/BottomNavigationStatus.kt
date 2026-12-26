package app.lawnchair.ui.preferences.destinations

import android.app.role.RoleManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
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
import com.android.quickstep.RecentsActivity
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
            subtitle = stringResource(status.message) + (status.provider?.let {
                "\n" + stringResource(R.string.fox_recents_provider, it)
            } ?: "") + (status.secondaryHome?.let {
                "\n" + stringResource(R.string.fox_secondary_home, it)
            } ?: ""),
            onClick = { status = navigationStatus(context) },
        )
    }
}

private data class NavigationStatus(val message: Int, val provider: String? = null, val secondaryHome: String? = null)

@Suppress("DEPRECATION")
private fun hasQuickstepService(context: Context): Boolean {
    val intent = Intent("android.intent.action.QUICKSTEP_SERVICE").setPackage(context.packageName)
    val service = context.packageManager.resolveService(intent, PackageManager.MATCH_SYSTEM_ONLY)?.serviceInfo
        ?: return false
    return service.packageName == context.packageName && service.name == "com.android.quickstep.TouchInteractionService" &&
        service.exported && service.permission == "android.permission.STATUS_BAR_SERVICE"
}

private fun navigationStatus(context: Context): NavigationStatus {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q ||
        Build.VERSION.SDK_INT !in BuildConfig.QUICKSTEP_MIN_SDK..BuildConfig.QUICKSTEP_MAX_SDK
    ) {
        return NavigationStatus(R.string.fox_unsupported_sdk)
    }
    return try {
        val recents = LawnchairApp.instance.configuredRecents()
        @Suppress("DiscouragedApi")
        val secondaryId = context.resources.getIdentifier("config_secondaryHomePackage", "string", "android")
        val secondaryHome = if (secondaryId == 0) null else context.getString(secondaryId)
        val message = when {
            context.getSystemService(RoleManager::class.java)?.isRoleHeld(RoleManager.ROLE_HOME) != true ->
                R.string.fox_missing_home
            DisplayController.getNavigationMode(context) != NavigationMode.NO_BUTTON ->
                R.string.fox_missing_gestures
            recents != ComponentName(context, RecentsActivity::class.java) -> R.string.fox_missing_recents
            !LawnchairApp.isRecentsEnabled -> R.string.fox_recents_changed
            context.applicationInfo.flags and (ApplicationInfo.FLAG_SYSTEM or ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) == 0 ->
                R.string.fox_missing_system_app
            !hasQuickstepService(context) -> R.string.fox_missing_service
            listOf("MONITOR_INPUT", "START_TASKS_FROM_RECENTS", "CONTROL_REMOTE_APP_TRANSITION_ANIMATIONS", "MANAGE_ACTIVITY_TASKS")
                .any { context.checkSelfPermission("android.permission.$it") != PackageManager.PERMISSION_GRANTED } ->
                R.string.fox_missing_permissions
            !SystemUiProxy.INSTANCE.get(context).isActive() -> R.string.fox_missing_system_ui
            LawnchairApp.launcher?.hasBottomGestureInput() != true -> R.string.fox_missing_input
            else -> {
                val state = RecentsAnimationDeviceState.REPOSITORY_INSTANCE.get(context).get(Display.DEFAULT_DISPLAY)
                when {
                    state == null -> R.string.fox_status_unknown
                    state.isScreenPinningActive || state.isHomeDisabled || state.isOverviewDisabled || !state.canStartSystemGesture() ->
                        R.string.fox_gesture_blocked
                    !OverviewComponentObserver.INSTANCE.get(context).isHomeAndOverviewSame ->
                        R.string.fox_separate_overview
                    else -> R.string.fox_connected
                }
            }
        }
        NavigationStatus(message, recents?.packageName, secondaryHome)
    } catch (_: RuntimeException) {
        NavigationStatus(R.string.fox_status_unknown)
    }
}
