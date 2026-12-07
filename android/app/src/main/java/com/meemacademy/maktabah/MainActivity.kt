package com.meemacademy.maktabah

import android.annotation.SuppressLint
import android.app.Activity
import android.app.DownloadManager
import android.content.Context
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.webkit.URLUtil
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast

/**
 * Maktabah Al-Irshad — WebView shell (no AndroidX dependency).
 *
 * Loads the bundled HTML (app/src/main/assets/) starting at splash.html,
 * which links on to home.html. All navigation stays inside the WebView.
 *
 * CONTENT / API NOTE: the bundled pages fetch the backend API through
 * window.MAKTABA_API_BASE (assets/js/api.js, default
 * http://127.0.0.1:8000). On a real phone that address is the phone
 * itself, so lists stay empty until the API base is pointed at a
 * reachable host:
 *   - Android emulator: http://10.0.2.2:8000 (host loopback)
 *   - Production: the hosted HTTPS API origin, e.g. https://api.example.com
 * Change the default in assets/js/api.js at deploy time (one line) and
 * set android:usesCleartextTraffic="false" once the API is HTTPS.
 * See android/README.md and DEPLOYMENT.md.
 */
class MainActivity : Activity() {

    private lateinit var webView: WebView

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        webView = WebView(this)
        setContentView(webView)

        with(webView.settings) {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true
            allowFileAccess = true
            allowContentAccess = true
            // Local asset pages need to reach the API host (http) and load
            // local media; both file-URL access flags are required for that.
            allowFileAccessFromFileURLs = true
            allowUniversalAccessFromFileURLs = true
            mediaPlaybackRequiresUserGesture = false
            mixedContentMode = android.webkit.WebSettings.MIXED_CONTENT_ALWAYS_ALLOW
            cacheMode = android.webkit.WebSettings.LOAD_DEFAULT
            useWideViewPort = true
            loadWithOverviewMode = true
            builtInZoomControls = false
            displayZoomControls = false
        }

        // Keep every link inside the WebView.
        webView.webViewClient = WebViewClient()
        webView.webChromeClient = WebChromeClient()

        // Route WebView downloads (audio/video/PDF) through DownloadManager.
        webView.setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
            try {
                val fileName = URLUtil.guessFileName(url, contentDisposition, mimeType)
                val request = DownloadManager.Request(Uri.parse(url))
                    .setMimeType(mimeType)
                    .addRequestHeader("User-Agent", userAgent)
                    .setTitle(fileName)
                    .setNotificationVisibility(
                        DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED
                    )
                    .setDestinationInExternalPublicDir(
                        Environment.DIRECTORY_DOWNLOADS, fileName
                    )
                (getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager)
                    .enqueue(request)
                Toast.makeText(this, "ڈاؤن لوڈ شروع ہو گیا", Toast.LENGTH_SHORT).show()
            } catch (e: Exception) {
                Toast.makeText(this, "ڈاؤن لوڈ ناکام", Toast.LENGTH_SHORT).show()
            }
        }

        if (savedInstanceState == null) {
            webView.loadUrl("file:///android_asset/splash.html")
        } else {
            webView.restoreState(savedInstanceState)
        }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        webView.saveState(outState)
    }

    // Back button: go back in the WebView first, exit only at the start.
    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (webView.canGoBack()) webView.goBack() else super.onBackPressed()
    }
}
