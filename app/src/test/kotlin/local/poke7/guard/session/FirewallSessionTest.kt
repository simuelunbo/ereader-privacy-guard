package local.poke7.guard.session

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import local.poke7.guard.Plan
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.IOException
import java.io.InputStream
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

@OptIn(ExperimentalCoroutinesApi::class)
class FirewallSessionTest {
    private val plan = Plan("BOOX", listOf("com.onyx.appmarket"), false)
    private val dispatcher = StandardTestDispatcher()
    private val events = mutableListOf<FirewallStatus>()
    private var stops = 0

    private fun session(
        resolve: () -> Plan? = { plan },
        connect: (Plan) -> InputStream?,
    ) = FirewallSession(resolve, connect, events::add, { stops++ }, dispatcher, dispatcher)

    @Test fun emptyOrMissingPlansNeverOpenATunnel() =
        runTest(dispatcher) {
            for (target in listOf(null, plan.copy(packages = emptyList()))) {
                session({ target }) { throw AssertionError("unexpected connection") }.use {
                    it.start()
                    runCurrent()
                }
            }
            assertEquals(listOf(Inactive.FAILED, Inactive.FAILED), events)
            assertEquals(2, stops)
        }

    @Test fun rejectedAndRevokedConnectionsNeverShowBlocking() =
        runTest(dispatcher) {
            session { null }.use {
                it.start()
                runCurrent()
            }
            session { throw SecurityException() }.use {
                it.start()
                runCurrent()
            }
            assertEquals(listOf(Inactive.FAILED, Inactive.FAILED), events)
            assertEquals(2, stops)
        }

    @Test fun repeatedStartsUseOneTunnelAndCountPacketsInsteadOfBytes() =
        runTest(dispatcher) {
            var connections = 0
            session {
                connections++
                assertEquals(plan, it)
                ByteArrayInputStream(byteArrayOf(1, 2, 3))
            }.use {
                it.start()
                it.start()
                runCurrent()
            }
            assertEquals(1, connections)
            assertEquals(2, events.size)
            val blocking = events.first() as Blocking
            assertEquals(plan, blocking.plan)
            assertEquals(1L, blocking.readDroppedPackets())
            assertEquals(Inactive.OFF, events.last())
            assertEquals(1, stops)
        }

    @Test fun closingBeforeDiscoveryPreventsAStaleStart() =
        runTest(dispatcher) {
            session { throw AssertionError("unexpected connection") }.use { it.start() }
            runCurrent()
            assertTrue(events.isEmpty())
            assertEquals(0, stops)
        }

    @Test fun closeDuringConnectionReleasesTheDescriptorWithoutPublishingBlocking() =
        runTest(dispatcher) {
            var released = false
            lateinit var pending: FirewallSession
            pending =
                session {
                    pending.close()
                    object : InputStream() {
                        override fun read(): Int = throw AssertionError("unexpected read")

                        override fun close() {
                            released = true
                        }
                    }
                }
            pending.start()
            runCurrent()
            assertTrue(released)
            assertTrue(events.isEmpty())
            assertEquals(0, stops)
        }

    @Test fun cancelledStartCannotReplaceANewerVpn() =
        runTest(dispatcher) {
            val nextDispatcher = StandardTestDispatcher()
            val connections = mutableListOf<String>()
            val next =
                FirewallSession(
                    resolve = { plan },
                    connect = {
                        connections.add("new")
                        ByteArrayInputStream(byteArrayOf())
                    },
                    publish = events::add,
                    stop = { stops++ },
                    main = nextDispatcher,
                    io = nextDispatcher,
                )
            lateinit var old: FirewallSession
            old =
                session {
                    // Android may recreate the service during a synchronous establish call.
                    old.close()
                    next.start()
                    nextDispatcher.scheduler.runCurrent()
                    connections.add("old")
                    ByteArrayInputStream(byteArrayOf())
                }
            old.start()
            runCurrent()
            nextDispatcher.scheduler.runCurrent()
            next.close()
            assertEquals(listOf("old", "new"), connections)
            assertEquals(1, events.filterIsInstance<Blocking>().size)
            assertEquals(1, stops)
        }

    @Test fun disconnectUnblocksTheReadAndPreventsLateStatusUpdates() {
        val reading = CountDownLatch(1)
        val closed = CountDownLatch(1)
        val stream =
            object : InputStream() {
                override fun read(): Int {
                    reading.countDown()
                    check(closed.await(5, TimeUnit.SECONDS))
                    throw IOException("closed")
                }

                override fun close() = closed.countDown()
            }
        val main = Executors.newSingleThreadExecutor()
        val io = Executors.newSingleThreadExecutor()
        main.asCoroutineDispatcher().use { ui ->
            io.asCoroutineDispatcher().use { worker ->
                val session = FirewallSession({ plan }, { stream }, events::add, { stops++ }, ui, worker)
                main.submit { session.start() }.get(5, TimeUnit.SECONDS)
                assertTrue(reading.await(5, TimeUnit.SECONDS))
                main.submit { session.close() }.get(5, TimeUnit.SECONDS)
                assertTrue(closed.await(5, TimeUnit.SECONDS))
                // Drain the worker, then any completion it dispatched to main.
                assertNull(io.submit {}.get(5, TimeUnit.SECONDS))
                assertNull(main.submit {}.get(5, TimeUnit.SECONDS))
                assertEquals(2, events.size)
                assertTrue(events.first() is Blocking)
                assertEquals(Inactive.OFF, events.last())
                assertEquals(0, stops)
            }
        }
    }
}
