package com.easycrypt.keyboard

import android.animation.ValueAnimator
import android.app.AlertDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.res.ColorStateList
import android.os.Bundle
import android.view.HapticFeedbackConstants
import android.view.View
import android.widget.Button
import android.widget.ImageButton
import android.widget.TextView
import android.widget.Toast
import java.util.concurrent.Executors

/**
 * Voci "Decifra" e "Cifra" nel menu di selezione del testo (ACTION_PROCESS_TEXT), con sostituzione della
 * selezione se il testo è modificabile. Si cifra per la conversazione aperta, che si può cambiare; per
 * decifrare si provano tutte, perché la password giusta si riconosce da sola. Lo sfondo è oro se il risultato è cifrato, carta se è leggibile.
 */
class ProcessTextActivity : LockedActivity() {
    private val worker = Executors.newSingleThreadExecutor()
    private var readOnly = true
    private var awaitingPassword = false
    private var incoming = ""
    private var encrypt = false
    private var revision = 0
    private var reveal: ValueAnimator? = null
    private var picker: AlertDialog? = null

    override fun onCreateUnlocked(savedInstanceState: Bundle?) {
        setContentView(R.layout.activity_process_text)
        // Una finestra piena mantiene il task visibile anche mentre Android mostra BiometricPrompt.
        applyInsets(findViewById(R.id.root))
        findViewById<View>(R.id.close).setOnClickListener { finish() }

        awaitingPassword = savedInstanceState?.getBoolean("awaitingPassword", false) ?: false
        readOnly = intent.getBooleanExtra(Intent.EXTRA_PROCESS_TEXT_READONLY, false)
        incoming = intent.getCharSequenceExtra(Intent.EXTRA_PROCESS_TEXT)?.toString().orEmpty()
        if (incoming.isBlank()) {
            finish()
            return
        }
        encrypt = intent.component?.className?.endsWith("EncryptTextAlias") == true
        paint()
    }

    private fun paint() {
        val result = findViewById<TextView>(R.id.result)
        val content = getColor(if (encrypt) R.color.on_cipher else R.color.ink)
        findViewById<View>(R.id.root).setBackgroundColor(getColor(if (encrypt) R.color.cipher else R.color.paper))
        findViewById<TextView>(R.id.title).apply {
            setText(if (encrypt) R.string.encrypted_title else R.string.decrypted_title)
            setTextColor(content)
        }
        findViewById<TextView>(R.id.conversation).apply {
            setTextColor(content)
            if (!encrypt) return@apply
            setCompoundDrawablesRelativeWithIntrinsicBounds(0, 0, R.drawable.ic_expand, 0)
            compoundDrawableTintList = ColorStateList.valueOf(content)
            setOnClickListener { picker = pickConversation(::process) }
        }
        findViewById<ImageButton>(R.id.close).imageTintList = ColorStateList.valueOf(content)
        result.setTextColor(content)
        result.typeface = resources.getFont(if (encrypt) R.font.space_mono else R.font.bricolage_text)
        result.textSize = if (encrypt) 16f else 24f
        findViewById<SealView>(R.id.seal).apply {
            if (encrypt) colors(getColor(R.color.on_cipher), getColor(R.color.cipher))
            setOpen(encrypt, animate = false)
        }
        // Il primo pulsante visibile è quello principale.
        val primary = findViewById<Button>(if (readOnly) R.id.copy else R.id.replace)
        val secondary = findViewById<Button>(if (readOnly) R.id.replace else R.id.copy)
        if (encrypt) primary.tint(getColor(R.color.on_cipher), getColor(R.color.cipher))
        secondary.tint(getColor(if (encrypt) R.color.cipher_tonal else R.color.tonal), content)
    }

    override fun onResumeUnlocked() {
        if (isFinishing) return
        val dark = lightTheme || encrypt
        barIcons(dark, dark)
        // Per cifrare serve la password della conversazione aperta, per decifrare ne basta una qualsiasi.
        val store = PasswordStore(this)
        val ready = if (encrypt) store.current()?.password?.isNotEmpty() == true else store.all().any { it.password.isNotEmpty() }
        if (!ready) {
            if (awaitingPassword) {
                finish()
                return
            }
            Toast.makeText(this, R.string.no_conversation, Toast.LENGTH_SHORT).show()
            awaitingPassword = true
            startActivityForResult(Intent(this, SettingsActivity::class.java)
                .putExtra(SettingsActivity.RETURN_AFTER_SAVE, true), 1)
            return
        }
        awaitingPassword = false
        process()
    }

    private fun process() {
        if (!isAppUnlocked) return
        val store = PasswordStore(this)
        val current = store.current() ?: return
        val conversations = if (encrypt) listOf(current) else listOf(current) + store.all().filter { it.id != current.id }
        val request = ++revision
        val result = findViewById<TextView>(R.id.result)
        reveal?.cancel()
        result.setText(R.string.working)
        showConversation(if (encrypt) current else null)

        worker.execute {
            val found = conversations.filter { it.password.isNotEmpty() }.firstNotNullOfOrNull { conversation ->
                runCatching {
                    if (encrypt) EasyCrypt.encrypt(incoming, conversation.password)
                    else EasyCrypt.decrypt(incoming.trim(), conversation.password)
                }.getOrNull()?.let { conversation to it }
            }
            runOnUiThread {
                if (isDestroyed || !isAppUnlocked || request != revision) return@runOnUiThread
                if (found == null) {
                    result.setText(if (encrypt) R.string.encrypt_error else R.string.decrypt_error_all)
                    return@runOnUiThread
                }
                val (conversation, output) = found
                showConversation(conversation)
                // Il lucchetto scatta insieme al testo: si chiude cifrando, si apre decifrando.
                findViewById<SealView>(R.id.seal).setOpen(!encrypt)
                reveal = result.resolve(output)
                findViewById<Button>(R.id.copy).apply {
                    visibility = View.VISIBLE
                    setOnClickListener {
                        val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                        clipboard.setPrimaryClip(ClipData.newPlainText("EasyCrypt", output))
                        performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)
                        Toast.makeText(context, R.string.copied, Toast.LENGTH_SHORT).show()
                        finish()
                    }
                }
                if (!readOnly) findViewById<View>(R.id.replace).apply {
                    visibility = View.VISIBLE
                    setOnClickListener {
                        setResult(RESULT_OK, Intent().putExtra(Intent.EXTRA_PROCESS_TEXT, output))
                        finish()
                    }
                }
            }
        }
    }

    private fun showConversation(conversation: Conversation?) = findViewById<TextView>(R.id.conversation).run {
        visibility = if (conversation == null) View.GONE else View.VISIBLE
        text = conversation?.let { getString(R.string.conversation_label, it.name) }
    }

    override fun onSaveInstanceState(state: Bundle) {
        if (isContentCreated) state.putBoolean("awaitingPassword", awaitingPassword)
        super.onSaveInstanceState(state)
    }

    override fun onAppLocked() {
        revision++
        picker?.dismiss()  // altrimenti resterebbe sopra la schermata di blocco
        if (!isContentCreated) return
        reveal?.cancel()
        findViewById<TextView>(R.id.result).text = ""
        showConversation(null)
        findViewById<View>(R.id.copy).visibility = View.GONE
        findViewById<View>(R.id.replace).visibility = View.GONE
    }

    override fun onDestroy() {
        reveal?.cancel()
        picker?.dismiss()
        worker.shutdown()
        super.onDestroy()
    }
}
