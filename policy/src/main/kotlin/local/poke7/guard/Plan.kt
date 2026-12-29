package local.poke7.guard

/** Reader profile and the nonempty list of package names selected for the VPN. */
public data class Plan(
    val profile: String,
    val packages: List<String>,
    val includesSharedUid: Boolean,
)
