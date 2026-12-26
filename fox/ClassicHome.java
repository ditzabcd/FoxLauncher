package com.android.launcher3.model;

import static android.os.Process.myUserHandle;
import static com.android.launcher3.LauncherSettings.Favorites.ITEM_TYPE_APPLICATION;
import static com.android.launcher3.model.data.ItemInfoWithIcon.FLAG_NOT_PINNABLE;

import android.content.ComponentName;
import android.content.Context;
import android.util.Pair;

import app.lawnchair.preferences2.PreferenceCacheExtensionsKt;
import app.lawnchair.preferences2.PreferenceManager2;

import com.android.launcher3.InvariantDeviceProfile;
import com.android.launcher3.LauncherModel;
import com.android.launcher3.model.data.AppInfo;
import com.android.launcher3.model.data.ItemInfo;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Runs on the model thread for a fresh workspace or a confirmed request in Settings. */
public final class ClassicHome implements LauncherModel.ModelUpdateTask {
    @Override
    public void execute(ModelTaskController controller, BgDataModel data, AllAppsList apps) {
        Context context = controller.getContext();
        PreferenceManager2 prefs = PreferenceManager2.INSTANCE.get(context);
        if (PreferenceCacheExtensionsKt.firstCached(prefs.getLockHomeScreen())
                || context.getPackageManager().isSafeMode()) return;
        Set<?> hidden = PreferenceCacheExtensionsKt.firstCached(prefs.getHiddenApps());
        Set<ComponentName> placed = new HashSet<>();
        synchronized (data) {
            // Folder contents and dock icons count, shortcuts to specific actions do not.
            for (ItemInfo item : data.itemsIdMap) {
                if (item.itemType == ITEM_TYPE_APPLICATION && myUserHandle().equals(item.user)) {
                    placed.add(item.getTargetComponent());
                }
            }
        }
        List<Pair<ItemInfo, Object>> missing = new ArrayList<>();
        for (AppInfo app : apps.data) {
            if (app.componentName == null || !myUserHandle().equals(app.user)
                    || app.isDisabled() || app.isArchived() || !app.isAppStartable()
                    || (app.runtimeStatusFlags & FLAG_NOT_PINNABLE) != 0
                    || hidden.contains(app.toComponentKey().toString())
                    || !placed.add(app.componentName)) {
                continue;
            }
            missing.add(new Pair<>(app, null));
        }
        if (missing.isEmpty()) return;
        WorkspaceItemSpaceFinder finder = new WorkspaceItemSpaceFinder(data,
                InvariantDeviceProfile.INSTANCE.get(context), controller.getModel());
        new AddWorkspaceItemsTask(missing, finder, true /* includeSystemApps */)
                .execute(controller, data, apps);
    }
}
