package com.easycrypt.keyboard

import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageInstaller
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.text.Editable
import android.text.TextWatcher
import android.text.method.HideReturnsTransformationMethod
import android.text.method.PasswordTransformationMethod
import android.view.HapticFeedbackConstants
import android.view.View
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.Button
import android.widget.CheckBox
import android.widget.CompoundButton
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import java.util.concurrent.Executors

/** Nome e password della conversazione aperta (o di una nuova), istruzioni e aggiornamento dell'app dalle release su GitHub. */
class SettingsActivity : LockedActivity() {
    private lateinit var passwordStore: PasswordStore
    private var conversation: Conversation? = null  // null: se ne crea una nuova
    private val worker = Executors.newSingleThreadExecutor()
    private lateinit var updateStatus: TextView
    private lateinit var updateButton: Button
    private lateinit var updateProgress: ProgressBar
    private lateinit var name: EditText
    private lateinit var password: EditText
    private lateinit var save: Button
    private var removeDialog: AlertDialog? = null
    private var release: Updater.Release? = null

    override fun onCreateUnlocked(savedInstanceState: Bundle?) {
        setContentView(R.layout.activity_settings)
        passwordStore = PasswordStore(this)
        applyInsets(findViewById(R.id.root))
        val creating = intent.getBooleanExtra(NEW_CONVERSATION, false)
        conversation = if (creating) null else passwordStore.current()
        if (creating) {
            findViewById<TextView>(R.id.page_title).setText(R.string.conversation_new)
            findViewById<View>(R.id.options).visibility = View.GONE
        }
        name = findViewById(R.id.name)
        password = findViewById(R.id.password)
        conversation?.let { name.setText(it.name) }
        save = findViewById(R.id.save)
        findViewById<View>(R.id.back).setOnClickListener { finish() }
        findViewById<CheckBox>(R.id.show_password).setOnCheckedChangeListener { _, checked ->
            val selection = password.selectionEnd
            password.transformationMethod =
                if (checked) HideReturnsTransformationMethod.getInstance() else PasswordTransformationMethod.getInstance()
            password.setSelection(selection)
        }
        val watcher = object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = showSave()
            override fun afterTextChanged(s: Editable?) = Unit
        }
        name.addTextChangedListener(watcher)
        password.addTextChangedListener(watcher)
        password.setOnEditorActionListener { _, action, _ ->
            if (action == EditorInfo.IME_ACTION_DONE && save.isEnabled) savePassword()
            true
        }
        save.setOnClickListener { savePassword() }
        findViewById<View>(R.id.remove).setOnClickListener { confirmRemoval() }
        findViewById<CompoundButton>(R.id.biometric_lock).apply {
            isChecked = AppLock(this@SettingsActivity).enabled
            setOnClickListener {
                val enable = isChecked
                isChecked = AppLock(this@SettingsActivity).enabled
                changeAppLock(enable)
            }
        }
        updateStatus = findViewById(R.id.update_status)
        updateButton = findViewById(R.id.update)
        updateProgress = findViewById(R.id.update_progress)
        updateStatus.text = getString(R.string.update_installed, installedVersion())
        updateButton.setOnClickListener { release?.let(::install) ?: check() }
        handleInstallStatus(intent)
        showSave()
        if (savedInstanceState == null) enterSections()
    }

    /** Le sezioni salgono in sequenza alla prima apertura. */
    private fun enterSections() {
        val sections = findViewById<LinearLayout>(R.id.sections)
        for (i in 1 until sections.childCount) sections.getChildAt(i).apply {
            glide(0f, 1f, 420L + i * 160L) { value ->
                alpha = value
                translationY = (1f - value) * dp(40f)
            }
        }
    }

    private fun showSave() {
        val newName = name.text.trim().toString()
        save.isEnabled = newName.isNotEmpty() &&
            (password.text.isNotEmpty() || conversation.let { it != null && it.password.isNotEmpty() && it.name != newName })
        save.alpha = if (save.isEnabled) 1f else 0.5f
    }

    private fun savePassword() {
        val value = password.text.toString()
        val other = passwordStore.all().find { it.id != conversation?.id && it.password == value && value.isNotEmpty() }
        if (other != null) {
            password.error = getString(R.string.password_taken, other.name)
            password.requestFocus()
            return
        }
        passwordStore.save(conversation, name.text.trim().toString(), value)
        conversation = passwordStore.current()
        password.text.clear()
        password.clearFocus()
        getSystemService(InputMethodManager::class.java).hideSoftInputFromWindow(password.windowToken, 0)
        save.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)
        updateStatus()
        // Arrivati qui perché mancava la password: si torna al testo dopo aver visto chiudersi il lucchetto.
        if (intent.getBooleanExtra(RETURN_AFTER_SAVE, false)) save.postDelayed({ if (isAppUnlocked) finish() }, 650)
    }

    private fun confirmRemoval() {
        removeDialog = AlertDialog.Builder(this)
            .setTitle(getString(R.string.conversation_remove_title, conversation?.name))
            .setMessage(R.string.conversation_remove_body)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.conversation_remove) { _, _ ->
                conversation?.let { passwordStore.remove(it.id) }
                finish()
            }
            .show()
    }

    override fun onAppLocked() {
        removeDialog?.dismiss()  // altrimenti resterebbe sopra la schermata di blocco
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (isAppUnlocked) handleInstallStatus(intent)
    }

    override fun onDestroy() {
        removeDialog?.dismiss()
        worker.shutdownNow()
        super.onDestroy()
    }

    private fun installedVersion(): String = packageManager.getPackageInfo(packageName, 0).versionName ?: "?"

    private fun check() {
        updateButton.isEnabled = false
        updateStatus.setText(R.string.update_checking)
        val current = installedVersion()
        worker.execute {
            val result = runCatching { Updater.check(current) }
            runOnUiThread {
                if (isDestroyed) return@runOnUiThread
                updateButton.isEnabled = true
                result.onSuccess { found ->
                    release = found
                    if (found == null) {
                        updateStatus.text = getString(R.string.update_latest, current)
                    } else {
                        updateStatus.text = getString(R.string.update_available, found.version)
                        updateButton.text = getString(R.string.update_install, found.version)
                    }
                }.onFailure { showError(it) }
            }
        }
    }

    private fun install(found: Updater.Release) {
        if (!packageManager.canRequestPackageInstalls()) {
            // Android chiede una volta di permettere a EasyCrypt di installare app.
            updateStatus.setText(R.string.update_permission)
            startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName")))
            return
        }
        updateButton.isEnabled = false
        updateStatus.text = getString(R.string.update_downloading, 0)
        updateProgress.progress = 0
        updateProgress.visibility = View.VISIBLE
        worker.execute {
            val result = runCatching {
                Updater.install(applicationContext, found) { percent ->
                    runOnUiThread {
                        updateStatus.text = getString(R.string.update_downloading, percent)
                        updateProgress.setProgress(percent, true)
                    }
                }
            }
            runOnUiThread {
                if (isDestroyed) return@runOnUiThread
                updateProgress.visibility = View.GONE
                result.onFailure {
                    updateButton.isEnabled = true
                    showError(it)
                }
            }
        }
    }

    /** Esito della sessione di PackageInstaller: conferma da mostrare all'utente o errore. */
    private fun handleInstallStatus(intent: Intent?) {
        if (intent?.action != Updater.ACTION_STATUS) return
        setIntent(Intent(this, SettingsActivity::class.java))  // non rielabora l'esito dopo una rotazione
        when (intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)) {
            PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                val confirm = if (Build.VERSION.SDK_INT >= 33) intent.getParcelableExtra(Intent.EXTRA_INTENT, Intent::class.java)
                else @Suppress("DEPRECATION") intent.getParcelableExtra(Intent.EXTRA_INTENT)
                updateStatus.setText(R.string.update_confirm)
                confirm?.let { startActivity(it) }
            }
            PackageInstaller.STATUS_SUCCESS -> updateStatus.text = getString(R.string.update_installed, installedVersion())
            PackageInstaller.STATUS_FAILURE_ABORTED -> {
                updateButton.isEnabled = true
                updateStatus.setText(R.string.update_cancelled)
            }
            else -> {
                updateButton.isEnabled = true
                val message = intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE) ?: "errore sconosciuto"
                updateStatus.text = getString(R.string.update_error, message)
            }
        }
    }

    private fun showError(error: Throwable) {
        updateStatus.text = getString(R.string.update_error, error.message ?: error.javaClass.simpleName)
    }

    override fun onResumeUnlocked() {
        barIcons(lightTheme, lightTheme)
        updateStatus()
        onAppLockChanged()
        handleInstallStatus(intent)
    }

    override fun onAppLockChanged() {
        if (isContentCreated) findViewById<CompoundButton>(R.id.biometric_lock).isChecked = AppLock(this).enabled
    }

    private fun updateStatus() {
        val missing = conversation?.password.isNullOrEmpty()
        findViewById<TextView>(R.id.password_status).setText(if (missing) R.string.password_unset else R.string.password_set)
        findViewById<View>(R.id.remove).visibility = if (conversation == null) View.GONE else View.VISIBLE
        findViewById<SealView>(R.id.password_seal).setOpen(missing)
    }

    companion object {
        /** Chiude le impostazioni dopo il salvataggio, per tornare al testo in sospeso. */
        const val RETURN_AFTER_SAVE = "returnAfterSave"
        /** Crea una conversazione invece di modificare quella aperta. */
        const val NEW_CONVERSATION = "newConversation"
    }
}
