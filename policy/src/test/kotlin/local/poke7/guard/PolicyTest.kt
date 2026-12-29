package local.poke7.guard

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PolicyTest {
    private val generic = Device("unknown", "reader", 34)
    private val poke = Device("ONYX", "Poke7", 30)
    private val system = InstalledApp(system = true, shared = false)

    private fun resolve(vararg names: String) = planFor(generic, names.associateWith { system })

    @Test fun legacyFirmwareKeepsExistingPolicy() {
        val packages = legacy.packages.associateWith { system }.toMutableMap()
        packages["com.onyx"] = system.copy(shared = true)
        packages["com.apkpure.aegon"] = system.copy(system = false)
        assertEquals(20, planFor(poke, packages)?.packages?.size)
        assertEquals(true, planFor(poke, packages)?.includesSharedUid)
        assertEquals(false, planFor(generic, packages)?.includesSharedUid)
        assertEquals(4, planFor(poke.copy(sdk = 31), packages)?.packages?.size)
        assertEquals(4, planFor(poke.copy(model = "Leaf5"), packages)?.packages?.size)
    }

    @Test fun poke7KeepsDisabledSystemAppsAndExcludesUserAppsWithSharedIds() {
        val packages =
            mapOf(
                "com.onyx" to system.copy(shared = true),
                "com.onyx.dict" to system.copy(enabled = false),
                "com.onyx.kime" to system.copy(system = false),
                "com.apkpure.aegon" to system.copy(system = false, shared = true),
            )
        assertEquals(listOf("com.onyx", "com.onyx.dict"), planFor(poke, packages)?.packages)
        assertNull(planFor(poke.copy(manufacturer = "other"), packages))
    }

    @Test fun poke7RequiresAnUnambiguousSystemMarker() {
        val packages = mapOf("com.onyx.dict" to system, "com.onyx" to system.copy(system = false))
        assertNull(planFor(poke, packages))
        val ambiguous = packages + mapOf("com.onyx" to system, "com.moan.browser" to system)
        assertNull(planFor(poke, ambiguous))
    }

    @Test fun poke7DoesNotOverrideAnotherFirmwareProfile() {
        val packages =
            mapOf(
                "com.moan.browser" to system,
                "com.moan.appstore" to system,
                "com.onyx.dict" to system,
            )
        assertEquals(
            Plan("Moaan", listOf("com.moan.appstore"), includesSharedUid = false),
            planFor(poke, packages),
        )
    }

    @Test fun disabledSharedSystemMarkerIdentifiesFirmwareWithoutAffectingSelectedApps() {
        val packages =
            mapOf(
                "com.onyx" to system.copy(shared = true, enabled = false),
                "com.onyx.igetshop" to system,
                "com.onyx.appmarket" to system,
                "com.onyx.aiassistant" to system.copy(shared = true),
            )
        assertEquals(
            Plan("BOOX", listOf("com.onyx.appmarket", "com.onyx.igetshop"), includesSharedUid = false),
            planFor(generic, packages),
        )
    }

    @Test fun booxSkipsSharedSyncAndCoreApps() {
        val packages = legacy.packages.associateWith { system }.toMutableMap()
        packages["com.onyx.android.ksync"] = system.copy(shared = true)
        assertEquals(
            listOf("com.onyx.aiassistant", "com.onyx.appmarket", "com.onyx.igetshop"),
            planFor(generic, packages)?.packages,
        )
    }

    @Test fun bigmeRequiresBothReaderMarkers() {
        assertNull(resolve("com.xrz.ebook.launcher", "com.xrz.ai"))
        assertEquals(
            listOf("com.xrz.ai", "com.xrz.bigmecloud"),
            resolve(
                "com.xrz.ebook.launcher",
                "com.xrz.ebook.shelf",
                "com.xrz.ai",
                "com.xrz.bigmecloud",
                "com.xrz.dictapp",
                "com.xrz.weichat.filetransfer",
            )?.packages,
        )
    }

    @Test fun meebookUsesExactCaseAndLeavesTransfersAlone() {
        assertEquals(
            listOf("com.haoqing.app.fileCloud"),
            resolve(
                "com.haoqing.app.hqreader",
                "com.haoqing.app.fileCloud",
                "com.haoqing.app.filecloud",
                "com.haoqing.wifitransfer",
                "com.haoqing.accountmanagement",
            )?.packages,
        )
    }

    @Test fun moaanBrowserIsOnlyAMarker() {
        assertEquals(
            listOf("com.moan.appstore", "com.moan.cloudservices"),
            resolve("com.moan.browser", "com.moan.cloudservices", "com.moan.appstore")?.packages,
        )
    }

    @Test fun ambiguousOrEmptyInventoryNeverStartsVpn() {
        assertNull(resolve())
        assertNull(resolve("com.onyx"))
        assertNull(resolve("com.onyx", "com.moan.browser", "com.onyx.aiassistant"))
        assertNull(resolve("com.apkpure.aegon", "com.android.settings"))
    }

    @Test fun noRulesForReaderOnlyEvidence() {
        assertNull(resolve("hanvon.aebr.hvLauncher", "com.Hanovn.HanovnBrowser"))
        assertNull(resolve("com.zhangyue.iReader.Eink", "com.szzy.ireader.ink.translatelexicon"))
    }

    @Test fun neverTrustUserInstalledMarkersOrTargets() {
        val user = system.copy(system = false)
        assertNull(planFor(generic, mapOf("com.onyx" to user, "com.onyx.appmarket" to system)))
        for (target in listOf(user, system.copy(enabled = false), system.copy(shared = true))) {
            assertNull(planFor(generic, mapOf("com.onyx" to system, "com.onyx.appmarket" to target)))
        }
    }
}
