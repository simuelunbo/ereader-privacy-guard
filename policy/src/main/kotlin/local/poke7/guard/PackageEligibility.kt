package local.poke7.guard

internal fun Profile.eligiblePackages(installed: Map<String, InstalledApp>): List<String> =
    packages.filter { name ->
        val app = installed[name] ?: return@filter false
        if (this == legacy) {
            app.system || (name == "com.apkpure.aegon" && !app.shared)
        } else {
            app.system && !app.shared && app.enabled
        }
    }
