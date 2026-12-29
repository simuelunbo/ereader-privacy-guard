package local.poke7.guard.inventory

import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.os.Build
import android.os.Process
import local.poke7.guard.Device
import local.poke7.guard.InstalledApp
import local.poke7.guard.Plan
import local.poke7.guard.planFor
import local.poke7.guard.queryNames

internal fun PackageManager.currentPlan(): Plan? {
    val installed =
        buildMap {
            for (name in queryNames) {
                lookup(name)?.let { put(name, it) }
            }
        }
    return planFor(Device(Build.MANUFACTURER, Build.MODEL, Build.VERSION.SDK_INT), installed)
}

@Suppress("DEPRECATION")
private fun PackageManager.lookup(name: String): InstalledApp? =
    try {
        val info = getPackageInfo(name, PackageManager.MATCH_DISABLED_COMPONENTS)
        info.applicationInfo?.let { app ->
            val systemFlags = ApplicationInfo.FLAG_SYSTEM or ApplicationInfo.FLAG_UPDATED_SYSTEM_APP
            InstalledApp(
                system = app.flags and systemFlags != 0,
                shared =
                    info.sharedUserId != null ||
                        app.uid < Process.FIRST_APPLICATION_UID ||
                        getPackagesForUid(app.uid)?.singleOrNull() != name,
                enabled = app.enabled,
            )
        }
    } catch (_: PackageManager.NameNotFoundException) {
        null
    } catch (_: SecurityException) {
        null
    }

@Suppress("DEPRECATION")
internal fun PackageManager.displayName(name: String): String =
    try {
        getApplicationInfo(name, PackageManager.MATCH_DISABLED_COMPONENTS)
            .loadLabel(this)
            .toString()
            .lineSequence()
            .first()
            .trim()
            .ifEmpty { name }
    } catch (_: PackageManager.NameNotFoundException) {
        // A package may disappear while an existing VPN still targets its ID.
        name
    } catch (_: SecurityException) {
        name
    }
