package local.poke7.guard

internal data class Profile(
    val name: String,
    val markers: Set<String>,
    val packages: Set<String>,
)
