package com.ybsync.share

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast

/** Setup checklist + manual "paste link → Upload". */
class MainActivity : Activity() {

    private lateinit var termuxStatus: TextView
    private lateinit var permissionStatus: TextView
    private lateinit var grantButton: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        termuxStatus = findViewById(R.id.termux_status)
        permissionStatus = findViewById(R.id.permission_status)
        grantButton = findViewById(R.id.btn_grant)
        val linkInput = findViewById<EditText>(R.id.link_input)

        findViewById<TextView>(R.id.setup_command).text = Termux.SETUP_COMMAND
        findViewById<TextView>(R.id.version).text = "v${packageManager.getPackageInfo(packageName, 0).versionName}"

        grantButton.setOnClickListener { requestPermissions(arrayOf(Termux.PERMISSION), REQ_PERMISSION) }

        findViewById<Button>(R.id.btn_copy).setOnClickListener {
            val cm = getSystemService(ClipboardManager::class.java)
            cm.setPrimaryClip(ClipData.newPlainText("Termux setup", Termux.SETUP_COMMAND))
            toast("Copied. Paste it in Termux and press Enter.")
        }

        findViewById<Button>(R.id.btn_open_termux).setOnClickListener { Termux.openApp(this) }

        findViewById<Button>(R.id.btn_test).setOnClickListener {
            if (checkReady()) {
                runCatching { Termux.test(this) }
                    .onSuccess { toast("Sent. You should see \"YB-Sync connected\" in a moment.") }
                    .onFailure { toast("Couldn't reach Termux: ${it.message}") }
            }
        }

        findViewById<Button>(R.id.btn_upload).setOnClickListener {
            val url = Termux.extractUrl(linkInput.text.toString())
            when {
                url == null -> toast("No link found")
                checkReady() -> runCatching { Termux.upload(this, url) }
                    .onSuccess { toast("Queued for YouTube upload"); linkInput.setText("") }
                    .onFailure { toast("Couldn't reach Termux: ${it.message}") }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        refresh()
    }

    private fun refresh() {
        val installed = Termux.isInstalled(this)
        val granted = Termux.hasPermission(this)
        termuxStatus.text = if (installed) "✅  Termux installed" else "❌  Termux not installed (get it from F-Droid)"
        permissionStatus.text = if (granted) "✅  Permission granted" else "❌  Permission to run commands in Termux"
        grantButton.isEnabled = installed && !granted
    }

    private fun checkReady(): Boolean {
        if (!Termux.isInstalled(this)) toast("Install Termux first")
        else if (!Termux.hasPermission(this)) toast("Tap \"Grant permission\" first")
        else return true
        return false
    }

    @Deprecated("Deprecated in Java")
    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != REQ_PERMISSION) return
        refresh()
        if (!Termux.hasPermission(this) && !shouldShowRequestPermissionRationale(Termux.PERMISSION)) {
            // Permanently denied or not offered: send the user to the app's settings page.
            toast("Allow \"Run commands in Termux environment\" under Permissions")
            startActivity(
                Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null))
            )
        }
    }

    private fun toast(msg: String) = Toast.makeText(this, msg, Toast.LENGTH_LONG).show()

    companion object {
        private const val REQ_PERMISSION = 1
    }
}
