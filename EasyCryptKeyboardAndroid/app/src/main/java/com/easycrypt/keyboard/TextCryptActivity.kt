package com.easycrypt.keyboard

import android.animation.ValueAnimator
import android.app.AlertDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.res.ColorStateList
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.Editable
import android.text.InputType
import android.text.TextWatcher
import android.view.HapticFeedbackConstants
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.ImageButton
import android.widget.TextView
import android.widget.Toast
import java.util.concurrent.Executors

/** Editor con la tastiera di sistema e risultato aggiornato dopo ogni modifica. */
class TextCryptActivity : LockedActivity() {
    private val worker = Executors.newSingleThreadExecutor()
    private val handler = Handler(Looper.getMainLooper())
    private lateinit var input: EditText
    private lateinit var result: TextView
    private lateinit var message: TextView
    private lateinit var copy: Button
    private lateinit var modes: ModeSwitch
    private lateinit var layout: CipherLayout
    private var reveal: ValueAnimator? = null
    private var picker: AlertDialog? = null
    private var output = ""
    private var failed = false
    private var encrypt = true
    @Volatile private var revision = 0
    // Accessibili solo dal worker: si evita PBKDF2 a ogni tasto.
    private var sessionPassword = ""
    private var sessionKey: EasyCrypt.SessionKey? = null
    private val update = Runnable { process() }
    private val resetCopy = Runnable { copyLabel(R.string.copy, R.drawable.ic_copy) }

    override fun onCreateUnlocked(savedInstanceState: Bundle?) {
        setContentView(R.layout.activity_text_crypt)
        layout = findViewById(R.id.root)
        applyInsets(layout)
        input = findViewById(R.id.input)
        result = findViewById(R.id.result)
        message = findViewById(R.id.message)
        copy = findViewById(R.id.copy)
        modes = findViewById(R.id.modes)
        layout.onMove = ::paint
        encrypt = savedInstanceState?.getBoolean("encrypt", true) ?: true
        if (savedInstanceState != null) input.setText(savedInstanceState.getString("input", ""))
        modes.check(if (encrypt) R.id.encrypt else R.id.decrypt)
        showMode(animate = false)
        modes.setOnCheckedChangeListener { _, id -> chooseMode(id == R.id.encrypt) }
        input.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                // Incollando in un campo vuoto si riconosce il testo cifrato e si passa a Decifra.
                if (encrypt && before == 0 && count == s?.length && EasyCrypt.looksEncrypted(s)) setMode(false)
                schedule()
            }
            override fun afterTextChanged(s: Editable?) = showInputState()
        })
        // Quando la tastiera restringe il campo, il cursore resta visibile.
        input.addOnLayoutChangeListener { _, _, top, _, bottom, _, oldTop, _, oldBottom ->
            if (bottom - top != oldBottom - oldTop && input.hasFocus()) input.post { input.bringPointIntoView(input.selectionEnd) }
        }
        val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        findViewById<Button>(R.id.paste).setOnClickListener {
            val text = clipboard.primaryClip?.takeIf { it.itemCount > 0 }?.getItemAt(0)?.coerceToText(this)
            if (text.isNullOrEmpty()) Toast.makeText(this, R.string.clipboard_empty, Toast.LENGTH_SHORT).show()
            else load(text)
        }
        findViewById<View>(R.id.clear).setOnClickListener { input.text.clear() }
        findViewById<View>(R.id.settings).setOnClickListener {
            startActivity(Intent(this, SettingsActivity::class.java))
        }
        findViewById<View>(R.id.brand).setOnClickListener {
            picker = pickConversation {
                showConversation()
                schedule()
            }
        }
        findViewById<View>(R.id.fix_password).setOnClickListener {
            startActivity(Intent(this, SettingsActivity::class.java).putExtra(SettingsActivity.RETURN_AFTER_SAVE, true)
                .putExtra(SettingsActivity.NEW_CONVERSATION, PasswordStore(this).current() == null))
        }
        copy.setOnClickListener {
            clipboard.setPrimaryClip(ClipData.newPlainText("EasyCrypt", output))
            copy.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)
            copyLabel(R.string.copied, R.drawable.ic_check)
            handler.removeCallbacks(resetCopy)
            handler.postDelayed(resetCopy, 1600)
        }
        findViewById<View>(R.id.share).setOnClickListener {
            startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain")
                .putExtra(Intent.EXTRA_TEXT, output), null))
        }
        if (savedInstanceState == null) {
            if (intent.action == Intent.ACTION_SEND) intent.getCharSequenceExtra(Intent.EXTRA_TEXT)?.let(::load)
            layout.enter()
        }
        showInputState()
    }

    override fun onResumeUnlocked() {
        showMode(animate = false)
        showConversation()
        schedule() // Ricalcola anche quando si cambia la password nelle impostazioni.
    }

    private fun showConversation() {
        val name = PasswordStore(this).current()?.name
        findViewById<TextView>(R.id.brand).apply {
            text = name ?: getString(R.string.app_name)
            contentDescription = if (name == null) getString(R.string.conversation_new)
                else getString(R.string.conversation_change, name)
        }
    }

    /** Sostituisce il testo e sceglie da solo se va cifrato o decifrato. */
    private fun load(text: CharSequence) {
        setMode(!EasyCrypt.looksEncrypted(text))
        input.setText(text)
        input.setSelection(input.text.length)
    }

    private fun chooseMode(value: Boolean) {
        if (encrypt == value) return
        modes.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)
        // Il messaggio segue il blocco: il risultato diventa il nuovo testo di partenza.
        val swapped = output
        setMode(value)
        if (swapped.isNotEmpty() && (value || !EasyCrypt.looksEncrypted(input.text))) {
            input.setText(swapped)
            input.setSelection(input.text.length)
        } else schedule()
    }

    private fun setMode(value: Boolean) {
        if (encrypt == value) return
        encrypt = value
        modes.check(if (value) R.id.encrypt else R.id.decrypt)
        clearResult()
        showMode(animate = true)
    }

    private fun showMode(animate: Boolean) {
        layout.moveTo(encrypt, animate)
        modes.moveTo(encrypt, animate)
        findViewById<SealView>(R.id.seal).setOpen(!encrypt, animate)
        input.setHint(if (encrypt) R.string.hint_encrypt else R.string.hint_decrypt)
        // Niente correttore sul testo cifrato.
        input.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE or
            (if (encrypt) InputType.TYPE_TEXT_FLAG_CAP_SENTENCES else InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS)
        // Il testo cifrato è sempre a spaziatura fissa, quello leggibile mai.
        val clear = resources.getFont(R.font.bricolage_text)
        val cipher = resources.getFont(R.font.space_mono)
        result.typeface = if (encrypt) cipher else clear
        result.textSize = if (encrypt) 15f else 21f
        showInputState()
        val light = lightTheme
        barIcons(darkTop = light || !encrypt, darkBottom = light || encrypt)
    }

    private fun showInputState() {
        val empty = input.text.isEmpty()
        input.typeface = resources.getFont(if (encrypt || empty) R.font.bricolage_text else R.font.space_mono)
        findViewById<View>(R.id.paste).visibility = if (empty) View.VISIBLE else View.GONE
        findViewById<View>(R.id.clear).visibility = if (empty) View.GONE else View.VISIBLE
        input.textSize = when {
            empty || (encrypt && input.text.length < 90) -> 26f
            encrypt -> 19f
            else -> 15f
        }
    }

    /** Colora i testi mentre il blocco si sposta: 0 cifrato sotto, 1 cifrato sopra. */
    private fun paint(position: Float) {
        val ink = getColor(R.color.ink)
        val soft = getColor(R.color.ink_soft)
        val cipher = getColor(R.color.cipher)
        val onCipher = getColor(R.color.on_cipher)
        val onCipherSoft = getColor(R.color.on_cipher_soft)
        val top = mix(ink, onCipher, position)
        input.setTextColor(top)
        input.setHintTextColor(mix(soft, onCipherSoft, position))
        findViewById<TextView>(R.id.brand).apply {
            setTextColor(top)
            compoundDrawableTintList = ColorStateList.valueOf(top)
        }
        findViewById<SealView>(R.id.seal).colors(mix(cipher, onCipher, position), mix(onCipher, cipher, position))
        for (id in intArrayOf(R.id.clear, R.id.settings)) findViewById<ImageButton>(id).imageTintList = ColorStateList.valueOf(top)
        findViewById<Button>(R.id.paste).tint(mix(getColor(R.color.tonal), getColor(R.color.cipher_tonal), position), top)
        result.setTextColor(mix(onCipher, ink, position))
        message.setTextColor(if (failed) mix(getColor(R.color.danger_on_cipher), getColor(R.color.danger), position)
            else mix(onCipherSoft, soft, position))
        val primary = mix(onCipher, cipher, position)
        val onPrimary = mix(cipher, onCipher, position)
        copy.tint(primary, onPrimary)
        findViewById<Button>(R.id.fix_password).tint(primary, onPrimary)
        findViewById<Button>(R.id.share).tint(
            mix(getColor(R.color.cipher_tonal), getColor(R.color.tonal), position), mix(onCipher, ink, position))
    }

    private fun copyLabel(text: Int, icon: Int) {
        copy.setText(text)
        copy.setCompoundDrawablesRelativeWithIntrinsicBounds(icon, 0, 0, 0)
    }

    private fun schedule() {
        revision++
        handler.removeCallbacks(update)
        if (input.text.isBlank()) clearResult()
        else {
            // Resta leggibile ma sbiadito: non permette di copiare un risultato ormai superato.
            output = ""
            result.alpha = 0.45f
            setActions(false)
        }
        if (!isAppUnlocked) return
        handler.postDelayed(update, 180)
    }

    private fun process() {
        if (!isAppUnlocked) return
        val text = input.text.toString().let { if (encrypt) it else it.trim() }
        if (text.isBlank()) return
        val conversation = PasswordStore(this).current()
        if (conversation == null) {
            showMessage(R.string.no_conversation, R.string.conversation_new)
            return
        }
        val password = conversation.password
        if (password.isEmpty()) {
            showMessage(R.string.no_password, R.string.set_password)
            return
        }
        val current = revision
        val mode = encrypt
        worker.execute {
            if (current != revision) return@execute
            val computed = runCatching {
                if (mode) {
                    if (sessionPassword != password || sessionKey == null) {
                        sessionKey = EasyCrypt.newSessionKey(password)
                        sessionPassword = password
                    }
                    EasyCrypt.encrypt(text, sessionKey!!)
                } else EasyCrypt.decrypt(text, password)
            }.getOrNull()
            runOnUiThread {
                if (current != revision || isDestroyed || !isAppUnlocked) return@runOnUiThread
                when {
                    computed != null -> showResult(computed)
                    mode -> showMessage(R.string.encrypt_error, null, error = true)
                    else -> showMessage(R.string.decrypt_error, R.string.check_password, error = true)
                }
            }
        }
    }

    private fun showResult(text: String) {
        val first = result.text.isEmpty()
        output = text
        message.visibility = View.GONE
        findViewById<View>(R.id.fix_password).visibility = View.GONE
        findViewById<View>(R.id.result_actions).visibility = View.VISIBLE
        setActions(true)
        result.alpha = 1f
        reveal?.cancel()
        // Mentre si scrive il testo cifrato cambia già da solo: l'effetto serve solo alla prima comparsa.
        if (first) reveal = result.resolve(text) else result.text = text
    }

    private fun clearResult() = showMessage(if (encrypt) R.string.empty_encrypt else R.string.empty_decrypt, null)

    private fun showMessage(text: Int, action: Int?, error: Boolean = false) {
        output = ""
        if (failed != error) {
            failed = error
            layout.repaint()
        }
        reveal?.cancel()
        result.text = ""
        findViewById<View>(R.id.result_actions).visibility = View.GONE
        message.setText(text)
        message.visibility = View.VISIBLE
        findViewById<Button>(R.id.fix_password).apply {
            visibility = if (action == null) View.GONE else View.VISIBLE
            action?.let(::setText)
        }
    }

    private fun setActions(enabled: Boolean) {
        copy.isEnabled = enabled
        findViewById<View>(R.id.share).isEnabled = enabled
    }

    override fun onSaveInstanceState(state: Bundle) {
        if (isContentCreated) {
            state.putString("input", input.text.toString())
            state.putBoolean("encrypt", encrypt)
        }
        super.onSaveInstanceState(state)
    }

    override fun onAppLocked() {
        revision++
        handler.removeCallbacks(update)
        picker?.dismiss()  // altrimenti resterebbe sopra la schermata di blocco
        if (isContentCreated) clearResult()
        worker.execute {
            sessionPassword = ""
            sessionKey = null
        }
    }

    override fun onDestroy() {
        revision++
        reveal?.cancel()
        picker?.dismiss()
        handler.removeCallbacksAndMessages(null)
        worker.shutdownNow()
        super.onDestroy()
    }
}

/** Colore di fondo e di contenuto di un pulsante a D. */
fun Button.tint(background: Int, content: Int) {
    backgroundTintList = ColorStateList.valueOf(background)
    setTextColor(content)
    compoundDrawableTintList = ColorStateList.valueOf(content)
}
