package com.ybsync.share

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.widget.Toast

/** Receives Share → YB-Sync Upload, hands the link to Termux, closes at once. */
class ShareActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val url = Termux.extractUrl(intent?.getStringExtra(Intent.EXTRA_TEXT))

        when {
            url == null -> toast("YB-Sync: no link found")
            !Termux.isReady(this) -> {
                toast("YB-Sync: finish setup first")
                startActivity(Intent(this, MainActivity::class.java))
            }
            else -> try {
                Termux.upload(this, url)
                toast("Queued for YouTube upload")
            } catch (e: Exception) {
                toast("YB-Sync: couldn't reach Termux (${e.message})")
            }
        }
        finish()
    }

    private fun toast(msg: String) =
        Toast.makeText(applicationContext, msg, Toast.LENGTH_SHORT).show()
}
