package com.easycrypt.keyboard

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.security.KeyStore
import java.util.UUID
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Una conversazione con la sua password, che si decifra solo quando serve; vuota se non è più leggibile. */
class Conversation(val id: String, val name: String, val sealedPassword: String) {
    val password by lazy { PasswordStore.open(sealedPassword) }
}

/** Conserva le conversazioni nelle SharedPreferences, ogni password cifrata con una chiave dell'Android Keystore. */
class PasswordStore(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("easycrypt", Context.MODE_PRIVATE)

    init {
        // Fino alla 1.0.15 c'era una sola password per tutta l'app: diventa la prima conversazione.
        prefs.getString(PREF_OLD_PASSWORD, null)?.let {
            write(all() + Conversation(newId(), context.getString(R.string.conversation_old), it))
        }
    }

    fun all(): List<Conversation> {
        val list = JSONArray(prefs.getString(PREF_CONVERSATIONS, "[]"))
        return List(list.length()) { i ->
            val item = list.getJSONObject(i)
            Conversation(item.getString("id"), item.getString("name"), item.getString("password"))
        }
    }

    /** La conversazione aperta, oppure null se non ce n'è nessuna. */
    fun current(): Conversation? {
        val id = prefs.getString(PREF_CURRENT, null)
        return all().let { list -> list.find { it.id == id } ?: list.firstOrNull() }
    }

    fun select(id: String) = prefs.edit().putString(PREF_CURRENT, id).apply()

    /** Crea una conversazione, o modifica quella indicata, e la apre. Una password vuota lascia quella che c'è. */
    fun save(existing: Conversation?, name: String, password: String) {
        val saved = Conversation(existing?.id ?: newId(), name,
            if (password.isEmpty() && existing != null) existing.sealedPassword else seal(password))
        write(if (existing == null) all() + saved else all().map { if (it.id == saved.id) saved else it })
        select(saved.id)
    }

    fun remove(id: String) = write(all().filter { it.id != id })

    private fun write(list: List<Conversation>) {
        val json = JSONArray(list.map {
            JSONObject().put("id", it.id).put("name", it.name).put("password", it.sealedPassword)
        })
        prefs.edit().putString(PREF_CONVERSATIONS, json.toString()).remove(PREF_OLD_PASSWORD).apply()
    }

    private fun newId() = UUID.randomUUID().toString()

    companion object {
        private const val PREF_OLD_PASSWORD = "password"
        private const val PREF_CONVERSATIONS = "conversations"
        private const val PREF_CURRENT = "current"
        private const val KEY_ALIAS = "easycrypt_password_key"
        private const val TRANSFORMATION = "AES/GCM/NoPadding"
        private const val IV_LENGTH = 12

        fun open(stored: String): String = try {
            val data = Base64.decode(stored, Base64.NO_WRAP)
            val cipher = Cipher.getInstance(TRANSFORMATION)
            cipher.init(Cipher.DECRYPT_MODE, wrappingKey(), GCMParameterSpec(128, data, 0, IV_LENGTH))
            String(cipher.doFinal(data, IV_LENGTH, data.size - IV_LENGTH), Charsets.UTF_8)
        } catch (e: Exception) {
            ""
        }

        private fun seal(password: String): String {
            val cipher = Cipher.getInstance(TRANSFORMATION)
            cipher.init(Cipher.ENCRYPT_MODE, wrappingKey())
            return Base64.encodeToString(cipher.iv + cipher.doFinal(password.toByteArray(Charsets.UTF_8)), Base64.NO_WRAP)
        }

        private fun wrappingKey(): SecretKey {
            val keyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
            (keyStore.getKey(KEY_ALIAS, null) as? SecretKey)?.let { return it }
            val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
            generator.init(
                KeyGenParameterSpec.Builder(KEY_ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                    .setKeySize(256)
                    .build()
            )
            return generator.generateKey()
        }
    }
}

/** Elenco per entrare in un'altra conversazione o crearne una; se non ce n'è nessuna si crea subito. */
fun Activity.pickConversation(onPick: () -> Unit): AlertDialog? {
    val store = PasswordStore(this)
    val list = store.all()
    val create = {
        startActivity(Intent(this, SettingsActivity::class.java)
            .putExtra(SettingsActivity.NEW_CONVERSATION, true).putExtra(SettingsActivity.RETURN_AFTER_SAVE, true))
    }
    if (list.isEmpty()) {
        create()
        return null
    }
    val current = store.current()?.id
    return AlertDialog.Builder(this)
        .setTitle(R.string.conversations)
        .setSingleChoiceItems(list.map { it.name }.toTypedArray(), list.indexOfFirst { it.id == current }) { dialog, index ->
            dialog.dismiss()
            store.select(list[index].id)
            onPick()
        }
        .setNegativeButton(R.string.cancel, null)
        .setPositiveButton(R.string.conversation_new) { _, _ -> create() }
        .show()
}
