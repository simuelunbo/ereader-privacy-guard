package local.poke7.guard.ui

import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.launchIn
import kotlinx.coroutines.flow.onEach
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import local.poke7.guard.Plan
import local.poke7.guard.R
import local.poke7.guard.session.Blocking
import local.poke7.guard.session.FirewallStatus
import local.poke7.guard.session.Inactive
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class FirewallModelTest {
    private val dispatcher = StandardTestDispatcher()
    private val status = MutableStateFlow<FirewallStatus>(Inactive.OFF)
    private val store = Plan("Moaan", listOf("com.moan.appstore"), includesSharedUid = false)
    private var preview: Plan? = store
    private var previews = 0
    private lateinit var model: FirewallModel

    @Before fun setUp() {
        Dispatchers.setMain(dispatcher)
        model =
            FirewallModel(
                status,
                preview = { preview.also { previews++ } },
                label = { if (it == "com.moan.appstore") "Store" else "Cloud" },
                io = dispatcher,
            )
    }

    @After fun tearDown() {
        model.viewModelScope.cancel()
        Dispatchers.resetMain()
    }

    @Test fun loadingAndNoMatchNeverOfferToStart() =
        runTest {
            preview = null
            assertNull(model.screen.value)
            model.screen.launchIn(backgroundScope)
            runCurrent()
            val state = requireNotNull(model.screen.value)
            assertEquals(R.string.no_match, state.title)
            assertFalse(state.canStart)
            assertTrue(state.apps.isEmpty())
        }

    @Test fun activeTunnelOverridesPreviewUntilDisconnect() =
        runTest {
            model.screen.launchIn(backgroundScope)
            runCurrent()
            val off = requireNotNull(model.screen.value)
            assertEquals(R.string.off, off.title)
            assertTrue(off.canStart)
            assertEquals(listOf(TargetApp("Store", "com.moan.appstore")), off.apps)

            status.value = Blocking(store.copy(packages = listOf("com.moan.cloudservices"))) { 0L }
            runCurrent()
            val running = requireNotNull(model.screen.value)
            assertEquals(R.string.running, running.title)
            assertFalse(running.canStart)
            assertEquals(listOf(TargetApp("Cloud", "com.moan.cloudservices")), running.apps)

            status.value = Inactive.OFF
            runCurrent()
            assertEquals(off, model.screen.value)
        }

    @Test fun failedStartAllowsRetryOnlyWithTargets() =
        runTest {
            status.value = Inactive.FAILED
            val observer = model.screen.launchIn(backgroundScope)
            runCurrent()
            val failed = requireNotNull(model.screen.value)
            assertEquals(R.string.start_failed, failed.title)
            assertTrue(failed.canStart)

            observer.cancel()
            runCurrent()
            assertNull(model.screen.value)
            preview = null
            model.screen.launchIn(backgroundScope)
            runCurrent()
            assertFalse(requireNotNull(model.screen.value).canStart)
        }

    @Test fun droppedPacketsDoNotTriggerScreenUpdates() =
        runTest {
            var count = 0L
            val running = Blocking(store) { count }
            status.value = running
            var updates = 0
            model.screen.onEach { updates++ }.launchIn(backgroundScope)
            runCurrent()
            val before = updates
            count++
            runCurrent()
            assertEquals(before, updates)
            assertEquals(
                1L,
                model.screen.value
                    ?.readDroppedPackets
                    ?.invoke(),
            )
        }

    @Test fun blockingDoesNotReadANewPreviewOrExposeThePreviousCounterAfterStop() =
        runTest {
            status.value = Blocking(store.copy(includesSharedUid = true)) { 24L }
            model.screen.launchIn(backgroundScope)
            runCurrent()
            assertEquals(0, previews)
            val state = requireNotNull(model.screen.value)
            assertTrue(state.includesSharedUid)
            assertEquals(24L, state.readDroppedPackets?.invoke())
            status.value = Inactive.OFF
            runCurrent()
            assertEquals(1, previews)
            assertNull(model.screen.value?.readDroppedPackets)
            assertFalse(requireNotNull(model.screen.value).includesSharedUid)
        }
}
