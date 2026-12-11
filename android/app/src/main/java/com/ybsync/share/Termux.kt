package com.ybsync.share

import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager

/** Talks to Termux through its RUN_COMMAND intent. */
object Termux {
    const val PACKAGE = "com.termux"
    const val PERMISSION = "com.termux.permission.RUN_COMMAND"

    private const val HOME = "/data/data/com.termux/files/home"
    private const val BASH = "/data/data/com.termux/files/usr/bin/bash"
    private const val YB_DIR = "$HOME/yb-sync"
    private const val JOB_SCRIPT = "$YB_DIR/termux/yb-job.sh"

    /** Paste once in Termux so other apps may run commands there. */
    const val SETUP_COMMAND =
        "mkdir -p ~/.termux && echo 'allow-external-apps = true' >> ~/.termux/termux.properties && termux-reload-settings"

    private val URL_REGEX = Regex("""https?://\S+""")

    fun isInstalled(ctx: Context): Boolean = try {
        ctx.packageManager.getPackageInfo(PACKAGE, 0)
        true
    } catch (e: PackageManager.NameNotFoundException) {
        false
    }

    fun hasPermission(ctx: Context): Boolean =
        ctx.checkSelfPermission(PERMISSION) == PackageManager.PERMISSION_GRANTED

    fun isReady(ctx: Context) = isInstalled(ctx) && hasPermission(ctx)

    /** Shared text is often "Title https://youtu.be/xyz" -> first link only. */
    fun extractUrl(text: String?): String? = text?.let { URL_REGEX.find(it)?.value }

    /** Queue one upload: runs yb-job.sh in the background inside Termux. */
    fun upload(ctx: Context, url: String) = run(ctx, arrayOf(JOB_SCRIPT, url, "from-app"))

    /** Shows a Toast from inside Termux if everything is connected. */
    fun test(ctx: Context) = run(ctx, arrayOf("-c", "termux-toast 'YB-Sync connected to Termux'"))

    fun openApp(ctx: Context) {
        ctx.packageManager.getLaunchIntentForPackage(PACKAGE)?.let { ctx.startActivity(it) }
    }

    private fun run(ctx: Context, args: Array<String>) {
        val intent = Intent("com.termux.RUN_COMMAND")
            .setClassName(PACKAGE, "com.termux.app.RunCommandService")
            .putExtra("com.termux.RUN_COMMAND_PATH", BASH)
            .putExtra("com.termux.RUN_COMMAND_ARGUMENTS", args)
            .putExtra("com.termux.RUN_COMMAND_WORKDIR", YB_DIR)
            .putExtra("com.termux.RUN_COMMAND_BACKGROUND", true)
        // Called from a visible activity, so a plain startService is allowed.
        ctx.startService(intent)
    }
}
