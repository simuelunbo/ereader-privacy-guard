package local.poke7.guard

/** Returns no plan if the reader profile is ambiguous or no packages qualify. */
public fun planFor(
    device: Device,
    installed: Map<String, InstalledApp>,
): Plan? {
    val profile = profileFor(device, installed) ?: return null
    val selected = profile.eligiblePackages(installed)
    return selected.takeIf { it.isNotEmpty() }?.let { names ->
        Plan(
            profile = profile.name,
            packages = names.sorted(),
            includesSharedUid = names.any { installed.getValue(it).shared },
        )
    }
}
