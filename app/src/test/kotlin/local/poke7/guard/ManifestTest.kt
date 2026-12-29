package local.poke7.guard

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import javax.xml.parsers.DocumentBuilderFactory

class ManifestTest {
    @Test fun manifestMatchesCatalogWithoutBroadVisibilityOrInternet() {
        val xml = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(File("src/main/AndroidManifest.xml"))

        fun names(tag: String): Set<String> {
            val nodes = xml.getElementsByTagName(tag)
            return (0 until nodes.length)
                .map {
                    nodes
                        .item(it)
                        .attributes
                        .getNamedItem("android:name")
                        .nodeValue
                }.toSet()
        }
        assertEquals(queryNames, names("package"))
        assertTrue(names("uses-permission").none { it.endsWith(".INTERNET") || it.endsWith(".QUERY_ALL_PACKAGES") })
    }
}
