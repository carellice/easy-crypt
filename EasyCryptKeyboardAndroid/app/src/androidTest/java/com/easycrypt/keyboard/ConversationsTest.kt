package com.easycrypt.keyboard

import android.app.Activity
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.view.View
import android.widget.EditText
import android.widget.TextView
import androidx.test.core.app.ActivityScenario
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/** Ogni conversazione cifra e decifra solo con la propria password. */
@RunWith(AndroidJUnit4::class)
class ConversationsTest {
    private val context get() = ApplicationProvider.getApplicationContext<EasyCryptApplication>()
    private val prefs get() = context.getSharedPreferences("easycrypt", Context.MODE_PRIVATE)
    private val store get() = PasswordStore(context)

    @Before @After fun reset() {
        prefs.edit().clear().commit()
        context.getSharedPreferences("app_lock", Context.MODE_PRIVATE).edit().clear().commit()
    }

    @Test fun oldSinglePasswordBecomesFirstConversation() {
        store.save(null, "x", "vecchia password")
        val sealed = store.current()!!.sealedPassword
        prefs.edit().clear().putString("password", sealed).commit()

        assertEquals(listOf("Generale" to "vecchia password"), store.all().map { it.name to it.password })
        assertFalse(prefs.contains("password"))
        assertEquals(1, store.all().size)
    }

    @Test fun conversationsAreSavedSelectedAndRemoved() {
        store.save(null, "Marco", "uno")
        store.save(null, "Anna", "due")
        assertEquals("Anna", store.current()?.name)
        store.save(store.all().first(), "Marco R.", "")
        assertEquals(listOf("Marco R." to "uno", "Anna" to "due"), store.all().map { it.name to it.password })
        assertEquals("Marco R.", store.current()?.name)
        store.remove(store.current()!!.id)
        assertEquals("Anna", store.current()?.name)
        store.remove(store.current()!!.id)
        assertNull(store.current())
    }

    @Test fun editorUsesOnlyThePasswordOfTheOpenConversation() {
        store.save(null, "Marco", "uno")
        store.save(null, "Anna", "due")
        ActivityScenario.launch(TextCryptActivity::class.java).use { scenario ->
            scenario.onActivity {
                assertEquals("Anna", it.findViewById<TextView>(R.id.brand).text.toString())
                it.findViewById<EditText>(R.id.input).setText("ciao")
            }
            var encrypted = ""
            await(scenario) { it.text(R.id.result).also { text -> encrypted = text }.length >= 60 && EasyCrypt.looksEncrypted(encrypted) &&
                runCatching { EasyCrypt.decrypt(encrypted, "due") }.isSuccess }
            assertEquals("ciao", EasyCrypt.decrypt(encrypted, "due"))
            assertTrue(runCatching { EasyCrypt.decrypt(encrypted, "uno") }.isFailure)
        }
        store.select(store.all().first().id)
        val forAnna = EasyCrypt.encrypt("ciao", "due")
        ActivityScenario.launch<TextCryptActivity>(Intent(context, TextCryptActivity::class.java)
            .setAction(Intent.ACTION_SEND).putExtra(Intent.EXTRA_TEXT, forAnna)).use { scenario ->
            await(scenario) { it.text(R.id.message) == it.getString(R.string.decrypt_error) }
        }
    }

    @Test fun selectionMenuFindsTheConversationThatDecrypts() {
        store.save(null, "Marco", "uno")
        store.save(null, "Anna", "due")
        ActivityScenario.launch<ProcessTextActivity>(selection("ProcessTextActivity", EasyCrypt.encrypt("ciao", "uno"))).use { scenario ->
            await(scenario) { it.text(R.id.result) == "ciao" && it.text(R.id.conversation) == "Conversazione: Marco" }
        }
        assertEquals("Anna", store.current()?.name)
        ActivityScenario.launch<ProcessTextActivity>(selection("EncryptTextAlias", "ciao")).use { scenario ->
            await(scenario) { it.text(R.id.conversation) == "Conversazione: Anna" &&
                runCatching { EasyCrypt.decrypt(it.text(R.id.result), "due") }.getOrNull() == "ciao" }
        }
    }

    @Test fun passwordAlreadyUsedByAnotherConversationIsRefused() {
        store.save(null, "Marco", "uno")
        ActivityScenario.launch<SettingsActivity>(Intent(context, SettingsActivity::class.java)
            .putExtra(SettingsActivity.NEW_CONVERSATION, true)).use { scenario ->
            scenario.onActivity {
                it.findViewById<EditText>(R.id.name).setText("Anna")
                assertFalse(it.findViewById<View>(R.id.save).isEnabled)
                it.findViewById<EditText>(R.id.password).setText("uno")
                it.findViewById<View>(R.id.save).performClick()
                assertNotNull(it.findViewById<EditText>(R.id.password).error)
                assertEquals(1, store.all().size)
                it.findViewById<EditText>(R.id.password).setText("due")
                it.findViewById<View>(R.id.save).performClick()
            }
        }
        assertEquals(listOf("Marco" to "uno", "Anna" to "due"), store.all().map { it.name to it.password })
    }

    private fun selection(name: String, text: String) = Intent(Intent.ACTION_PROCESS_TEXT).setType("text/plain")
        .setComponent(ComponentName(context, "com.easycrypt.keyboard.$name")).putExtra(Intent.EXTRA_PROCESS_TEXT, text)

    private fun Activity.text(id: Int) = findViewById<TextView>(id)?.text?.toString().orEmpty()

    private fun <T : Activity> await(scenario: ActivityScenario<T>, condition: (T) -> Boolean) {
        val deadline = System.currentTimeMillis() + 20_000
        while (System.currentTimeMillis() < deadline) {
            var ready = false
            scenario.onActivity { ready = condition(it) }
            if (ready) return
            Thread.sleep(100)
        }
        fail("Condizione non raggiunta entro 20 secondi")
    }
}
