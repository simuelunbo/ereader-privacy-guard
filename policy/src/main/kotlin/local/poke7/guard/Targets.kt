package local.poke7.guard

private val poke7Targets =
    setOf(
        "com.onyx.dict",
        "com.onyx.kime",
        "com.onyx.mail",
        "com.onyx.android.onyxotaservice",
        "com.onyx.clock",
        "com.onyx.igetshop",
        "com.onyx.android.production.test",
        "com.onyx.latinime",
        "com.onyx.musicplayer",
        "com.onyx.android.ksync",
        "com.onyx",
        "com.onyx.easytransfer",
        "com.apkpure.aegon",
        "com.onyx.kreader",
        "com.onyx.gallery",
        "com.onyx.floatingbutton",
        "com.onyx.aiassistant",
        "com.onyx.voicerecorder",
        "com.onyx.appmarket",
        "com.onyx.calculator",
    )

internal val legacy = Profile("BOOX Poke7", setOf("com.onyx"), poke7Targets)

// Markers identify the firmware. They are never implicitly blocked.
internal val profiles =
    listOf(
        Profile(
            "BOOX",
            setOf("com.onyx"),
            setOf(
                "com.onyx.android.ksync",
                "com.onyx.aiassistant",
                "com.onyx.appmarket",
                "com.onyx.igetshop",
            ),
        ),
        Profile(
            "Bigme",
            setOf("com.xrz.ebook.launcher", "com.xrz.ebook.shelf"),
            setOf(
                "com.xrz.bigmecloud",
                "com.xrz.appstore",
                "com.xrz.bookmall",
                "com.xrz.ai",
            ),
        ),
        Profile(
            "Meebook",
            setOf("com.haoqing.app.hqreader"),
            setOf(
                "com.haoqing.app.fileCloud",
                "com.haoqing.appstore",
            ),
        ),
        Profile(
            "Moaan",
            setOf("com.moan.browser"),
            setOf(
                "com.moan.cloudservices",
                "com.moan.appstore",
            ),
        ),
    )

/** All firmware markers and candidate packages that the app checks on a reader. */
public val queryNames: Set<String> = (profiles + legacy).flatMap { it.markers + it.packages }.toSet()
