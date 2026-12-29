#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PocketLLama — генератор полного Android-проекта (Samsung Galaxy S25, arm64-v8a).

Запуск:  python3 setup.py   (в пустой папке)

Создаёт Kotlin + Jetpack Compose (Material 3) приложение com.local.pocketllama:
локальный llama.cpp-инференс через готовую AAR dev.ffmpegkit-maintained:llama-android:0.1.1,
foreground-сервис, OpenAI-совместимый HTTP-сервер на 127.0.0.1:8080, песочницу html/fs,
изолированный WebView, загрузчик GGUF с Hugging Face и GitHub Actions workflow.
Только стандартная библиотека: pathlib, os, textwrap.
"""
import os
import textwrap
from pathlib import Path

FILES = {
    "settings.gradle.kts": r'''
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
        maven(url = "https://jitpack.io")
    }
}
rootProject.name = "PocketLLama"
include(":app")
''',
    "build.gradle.kts": r'''
plugins {
    id("com.android.application") version "8.7.3" apply false
    id("org.jetbrains.kotlin.android") version "2.0.21" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.0.21" apply false
}
''',
    "gradle.properties": r'''
org.gradle.jvmargs=-Xmx4g -Dfile.encoding=UTF-8
android.useAndroidX=true
android.nonTransitiveRClass=true
kotlin.code.style=official
''',
    ".gitignore": r'''
.gradle/
build/
app/build/
local.properties
.idea/
*.iml
captures/
.externalNativeBuild/
.cxx/
''',
    ".github/workflows/build.yml": r'''
name: build

on:
  push:
  workflow_dispatch:

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4
        with:
          gradle-version: '8.9'

      - name: Assemble debug APK
        run: gradle assembleDebug --no-daemon

      - name: Upload APK
        uses: actions/upload-artifact@v4
        with:
          name: PocketLLama-debug-apk
          path: app/build/outputs/apk/debug/app-debug.apk
''',
    "app/build.gradle.kts": r'''
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

android {
    namespace = "com.local.pocketllama"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.local.pocketllama"
        minSdk = 28
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
        // Galaxy S25 — только arm64. AAR llama-android тоже содержит только arm64-v8a.
        ndk { abiFilters += "arm64-v8a" }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { compose = true }
    packaging { resources.excludes += "/META-INF/{AL2.0,LGPL2.1}" }
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2024.12.01"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
    // Готовая prebuilt llama.cpp AAR: без NDK, без CMake, без ручной компиляции C++.
    implementation("dev.ffmpegkit-maintained:llama-android:0.1.1")
}
''',
    "app/src/main/AndroidManifest.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_SPECIAL_USE" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <uses-permission android:name="android.permission.WAKE_LOCK" />

    <application
        android:label="PocketLLama"
        android:icon="@mipmap/ic_launcher"
        android:roundIcon="@mipmap/ic_launcher_round"
        android:theme="@style/Theme.PocketLLama"
        android:usesCleartextTraffic="true"
        android:allowBackup="false"
        android:supportsRtl="true">

        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:configChanges="orientation|screenSize|keyboardHidden">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <activity
            android:name=".WebViewActivity"
            android:exported="false"
            android:configChanges="orientation|screenSize|keyboardHidden" />

        <service
            android:name=".LlamaService"
            android:exported="false"
            android:foregroundServiceType="specialUse">
            <property
                android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"
                android:value="local_llm_inference_and_http_server" />
        </service>
    </application>
</manifest>
''',
    "app/src/main/res/values/themes.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <style name="Theme.PocketLLama" parent="android:Theme.Material.NoActionBar">
        <item name="android:windowBackground">#000000</item>
        <item name="android:statusBarColor">#000000</item>
        <item name="android:navigationBarColor">#000000</item>
        <item name="android:colorAccent">#E5E5E5</item>
    </style>
</resources>
''',
    "app/src/main/res/drawable/ic_launcher_background.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp" android:height="108dp"
    android:viewportWidth="108" android:viewportHeight="108">
    <path android:fillColor="#0A0A0A" android:pathData="M0,0h108v108h-108z" />
    <path android:fillColor="#00000000" android:strokeColor="#2E2E2E"
        android:strokeWidth="2" android:pathData="M22,22h64v64h-64z" />
</vector>
''',
    "app/src/main/res/drawable/ic_launcher_foreground.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp" android:height="108dp"
    android:viewportWidth="108" android:viewportHeight="108">
    <!-- Геометрический глиф: контур терминального окна, приглашение '>' и '_'. -->
    <path android:fillColor="#00000000" android:strokeColor="#FFFFFF"
        android:strokeWidth="2.5" android:pathData="M30,34h48v40h-48z" />
    <path android:fillColor="#00000000" android:strokeColor="#FFFFFF"
        android:strokeWidth="2.5" android:pathData="M30,42h48" />
    <path android:fillColor="#00000000" android:strokeColor="#FFFFFF"
        android:strokeWidth="2.5" android:strokeLineCap="square"
        android:pathData="M38,52l8,7l-8,7" />
    <path android:fillColor="#00000000" android:strokeColor="#FFFFFF"
        android:strokeWidth="2.5" android:pathData="M52,66h12" />
</vector>
''',
    "app/src/main/res/drawable/ic_stat.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp" android:height="24dp"
    android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#00000000" android:strokeColor="#FFFFFF"
        android:strokeWidth="1.5"
        android:pathData="M3,5h18v14h-18z M3,9h18 M7,12l3,2.5l-3,2.5 M13,17h4" />
</vector>
''',
    "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_background" />
    <foreground android:drawable="@drawable/ic_launcher_foreground" />
    <monochrome android:drawable="@drawable/ic_launcher_foreground" />
</adaptive-icon>
''',
    "app/src/main/res/mipmap-anydpi-v26/ic_launcher_round.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_background" />
    <foreground android:drawable="@drawable/ic_launcher_foreground" />
    <monochrome android:drawable="@drawable/ic_launcher_foreground" />
</adaptive-icon>
''',
    "app/src/main/assets/demo.html": r'''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PocketLLama demo</title>
<style>
  body { background:#000; color:#E5E5E5; font-family:monospace; margin:16px; }
  h1 { font-size:16px; color:#FFF; border-bottom:1px solid #2E2E2E; padding-bottom:8px; }
  button { background:#141414; color:#FFF; border:1px solid #2E2E2E;
           font-family:monospace; padding:8px 14px; margin:4px 4px 4px 0; }
  pre { background:#0A0A0A; border:1px solid #2E2E2E; padding:10px;
        white-space:pre-wrap; font-size:12px; min-height:120px; }
  input { background:#1F1F1F; color:#FFF; border:1px solid #2E2E2E;
          font-family:monospace; padding:8px; width:70%; }
</style>
</head>
<body>
<h1>POCKETLLAMA // HTML SANDBOX DEMO</h1>
<input id="q" value="Say hello in one sentence.">
<button onclick="chat()">CHAT</button>
<button onclick="models()">MODELS</button>
<button onclick="fsDemo()">FS DEMO</button>
<pre id="out">ready. same-origin API: /v1/* and /fs/*</pre>
<script>
var out = document.getElementById('out');
function log(s) { out.textContent = typeof s === 'string' ? s : JSON.stringify(s, null, 2); }
function models() {
  fetch('/v1/models').then(function (r) { return r.json(); }).then(log).catch(log);
}
function chat() {
  log('thinking...');
  fetch('/v1/chat/completions', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      model: 'local',
      messages: [{ role: 'user', content: document.getElementById('q').value }],
      max_tokens: 128, temperature: 0.7
    })
  }).then(function (r) { return r.json(); })
    .then(function (j) { log(j.choices[0].message.content); })
    .catch(log);
}
function fsDemo() {
  fetch('/fs/write', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path: 'demo/note.txt', content: 'hello from sandbox ' + new Date().toISOString() })
  })
    .then(function () { return fetch('/fs/read?path=demo/note.txt'); })
    .then(function (r) { return r.json(); })
    .then(function (j) { return fetch('/fs/list?path=demo').then(function (r) { return r.json(); })
        .then(function (l) { log({ read: j, list: l }); }); })
    .catch(log);
}
</script>
</body>
</html>
''',
    "README.md": r'''
# PocketLLama

Локальный LLM-сервер на Android (Galaxy S25, arm64-v8a): llama.cpp через готовую AAR,
OpenAI-совместимый API на 127.0.0.1:8080, HTML-песочница, HF-загрузчик GGUF.

## Сборка
- JDK 17, Gradle 8.9+: `gradle assembleDebug --no-daemon`
- или просто запушьте репозиторий на GitHub: workflow `.github/workflows/build.yml`
  соберёт APK и приложит его как artifact `PocketLLama-debug-apk`.

## Использование
1. Вкладка HF: найдите GGUF-модель (например Qwen2.5-0.5B-Instruct-GGUF), скачайте.
2. Вкладка CFG -> MODEL: выберите .gguf.
3. Вкладка CHAT: общайтесь. API: `POST http://127.0.0.1:8080/v1/chat/completions`.
4. Вкладка HTML: открывайте локальные .html-скрипты в изолированном WebView.
''',
    "app/src/main/java/com/local/pocketllama/Prefs.kt": r'''
package com.local.pocketllama

import android.content.Context
import android.content.SharedPreferences
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.setValue

// Системный промпт по умолчанию и пресеты для чата.
const val D_SYS = "You are PocketLLama, a concise offline assistant running on a phone. Answer directly and technically."
const val SYS_CODER = "You are a senior Kotlin/Android engineer. Answer with precise code and short explanations."
const val SYS_TERSE = "Answer in one or two sentences. No preamble."

// Счётчик ревизий настроек: любая запись в Prefs увеличивает его,
// и Compose-экраны, читающие Bus.rev, автоматически рекомпонуются.
object Bus {
    var rev by mutableIntStateOf(0)
}

// Единая точка доступа к SharedPreferences. Все настройки приложения живут здесь.
object Prefs {
    private lateinit var sp: SharedPreferences

    fun init(ctx: Context) {
        sp = ctx.applicationContext.getSharedPreferences("pocketllama", Context.MODE_PRIVATE)
    }

    fun str(k: String, d: String): String = sp.getString(k, d) ?: d
    fun setStr(k: String, v: String) { sp.edit().putString(k, v).apply(); Bus.rev++ }

    fun int(k: String, d: Int): Int = sp.getInt(k, d)
    fun setInt(k: String, v: Int) { sp.edit().putInt(k, v).apply(); Bus.rev++ }

    fun flt(k: String, d: Float): Float = sp.getFloat(k, d)
    fun setFlt(k: String, v: Float) { sp.edit().putFloat(k, v).apply(); Bus.rev++ }

    fun bool(k: String, d: Boolean): Boolean = sp.getBoolean(k, d)
    fun setBool(k: String, v: Boolean) { sp.edit().putBoolean(k, v).apply(); Bus.rev++ }
}
''',
    "app/src/main/java/com/local/pocketllama/LlamaEngine.kt": r'''
package com.local.pocketllama

import dev.ffmpegkit.llama.Llama
import dev.ffmpegkit.llama.LlamaConfig
import dev.ffmpegkit.llama.LlamaModel
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.io.File
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.coroutines.coroutineContext

// Параметры генерации одного запроса. Часть полей (minP, repeatPenalty,
// presencePenalty, frequencyPenalty) free-версия AAR 0.1.1 не экспортирует
// в нативный сэмплер — они хранятся, передаются по API и применяются здесь,
// как только мост их поддержит; stop-последовательности применяются адаптером.
data class GenParams(
    val maxTokens: Int,
    val temperature: Float,
    val topP: Float,
    val topK: Int,
    val minP: Float,
    val repeatPenalty: Float,
    val presencePenalty: Float,
    val frequencyPenalty: Float,
    val seed: Int,
    val stop: List<String>,
) {
    companion object {
        fun fromPrefs(): GenParams = GenParams(
            maxTokens = Prefs.int("max_tokens", 512),
            temperature = Prefs.flt("temperature", 0.8f),
            topP = Prefs.flt("top_p", 0.95f),
            topK = Prefs.int("top_k", 40),
            minP = Prefs.flt("min_p", 0.05f),
            repeatPenalty = Prefs.flt("repeat_penalty", 1.1f),
            presencePenalty = Prefs.flt("presence_penalty", 0f),
            frequencyPenalty = Prefs.flt("frequency_penalty", 0f),
            seed = Prefs.int("seed", -1),
            stop = Prefs.str("stop", "").split("||").map { it.trim() }.filter { it.isNotEmpty() },
        )
    }
}

/**
 * Чистый адаптер к готовой AAR dev.ffmpegkit-maintained:llama-android:0.1.1.
 *
 * Реальный публичный API библиотеки (проверен по исходникам):
 *   Llama.loadModel(modelPath: String, config: LlamaConfig): LlamaModel   [suspend]
 *   Llama.complete(model, prompt, systemPrompt, maxTokens): LlamaResult   [suspend]
 *   Llama.releaseModel(model)
 *   LlamaConfig(contextSize, threads, gpuLayers, temperature, topP, topK, seed)
 *   LlamaResult(text, tokensGenerated, tokensPerSecond, ...)
 *
 * Особенности free-версии, учтённые здесь:
 *  - complete() блокирующий и возвращает текст целиком (нативного стриминга нет),
 *    поэтому адаптер сам нарезает ответ на чанки для потокового UX и SSE;
 *  - нативного abort нет: "отмена устаревшего запроса" реализована флагом stale —
 *    старый результат отбрасывается, SSE-клиент отключается, новый запрос
 *    ждёт освобождения runMutex (модель не thread-safe);
 *  - gpuLayers > 0 требует Pro-сборку; в free безопасно держать 0 (CPU/NEON);
 *  - n_batch/n_ubatch/flash_attn/mmap/mlock/kv_cache free AAR не принимает —
 *    они сохраняются в настройках и зарезервированы для Pro-моста.
 * Все обращения к библиотеке сосредоточены в этом файле.
 */
object LlamaEngine {
    private var model: LlamaModel? = null
    private var loadedKey: String? = null
    private var lastError: String? = null
    private val stateLock = Any()
    private val runMutex = Mutex()
    @Volatile private var current: AtomicBoolean? = null
    @Volatile var thermalBlocked = false
    @Volatile var lastTps = 0f
    @Volatile var lastTokens = 0

    fun cancelCurrent() {
        synchronized(stateLock) { current?.set(true) }
    }

    fun unload() {
        model?.let { Llama.releaseModel(it) }
        model = null
        loadedKey = null
    }

    fun modelName(): String {
        val p = Prefs.str("model_path", "")
        return if (p.isEmpty()) "no model" else File(p).name
    }

    // Загрузка/перезагрузка модели при смене пути или конфигурации.
    private suspend fun ensureLoaded(p: GenParams): Boolean {
        val path = Prefs.str("model_path", "")
        if (path.isEmpty() || !File(path).exists()) {
            unload()
            lastError = null
            return false
        }
        val cfg = LlamaConfig(
            contextSize = Prefs.int("n_ctx", 4096),
            threads = Prefs.int("n_threads", 4),
            gpuLayers = Prefs.int("n_gpu_layers", 0),
            temperature = p.temperature,
            topP = p.topP,
            topK = p.topK,
            seed = p.seed,
        )
        val key = path + "#" + cfg.hashCode()
        if (key == loadedKey && model?.isLoaded == true) return true
        unload()
        return try {
            model = Llama.loadModel(path, cfg)
            loadedKey = key
            lastError = null
            true
        } catch (e: Throwable) {
            lastError = "load failed: " + (e.message ?: e.javaClass.simpleName)
            false
        }
    }

    /**
     * Генерация ответа. [onToken] вызывается последовательно чанками текста.
     * Возвращает итоговый текст (пустая строка = запрос отменён/устарел).
     */
    suspend fun generate(system: String, prompt: String, p: GenParams, onToken: (String) -> Unit): String {
        if (thermalBlocked && Prefs.bool("thermal_guard", true)) {
            return "[engine] thermal guard: device is hot, generation paused until cooldown."
        }
        val stale = AtomicBoolean(false)
        synchronized(stateLock) {
            if (Prefs.bool("cancel_old", true)) current?.set(true)
            current = stale
        }
        return runMutex.withLock {
            if (stale.get()) return@withLock ""
            if (!ensureLoaded(p)) {
                return@withLock "[engine] " + (lastError
                    ?: "no .gguf selected — download a model in HF tab or import one in CFG -> MODEL.")
            }
            val m = model ?: return@withLock "[engine] model unloaded."
            val res = try {
                Llama.complete(m, prompt, system, p.maxTokens)
            } catch (e: Throwable) {
                return@withLock "[engine] inference failed: " + (e.message ?: e.javaClass.simpleName)
            }
            if (stale.get()) return@withLock ""
            lastTps = res.tokensPerSecond
            lastTokens = res.tokensGenerated
            val text = applyStops(res.text, p.stop)
            var i = 0
            while (i < text.length && !stale.get()) {
                coroutineContext.ensureActive()
                val end = minOf(text.length, i + 16)
                onToken(text.substring(i, end))
                i = end
            }
            if (stale.get()) "" else text
        }
    }

    // Обрезка ответа по первой найденной stop-последовательности.
    private fun applyStops(text: String, stops: List<String>): String {
        var cut = text.length
        for (s in stops) {
            val i = text.indexOf(s)
            if (i >= 0 && i < cut) cut = i
        }
        return text.substring(0, cut)
    }

    /**
     * OpenAI messages -> (systemPrompt, prompt). AAR сама применяет chat-шаблон
     * модели к prompt, поэтому историю сериализуем в текст, а system отдаём отдельно.
     */
    fun promptFromMessages(system: String, messages: List<Pair<String, String>>): Pair<String, String> {
        val extraSys = messages.filter { it.first == "system" }.joinToString("\n") { it.second }
        val fullSys = listOf(system, extraSys).filter { it.isNotBlank() }.joinToString("\n")
        val turns = messages.filter { it.first != "system" }
        val last = turns.lastOrNull { it.first == "user" }?.second ?: turns.lastOrNull()?.second ?: ""
        val prior = turns.dropLast(1)
        val prompt = if (prior.isEmpty()) last else
            "Previous conversation:\n" +
                prior.joinToString("\n") { it.first + ": " + it.second } +
                "\n\nReply to the last user message:\n" + last
        return fullSys to prompt
    }
}
''',
    "app/src/main/java/com/local/pocketllama/LlamaService.kt": r'''
package com.local.pocketllama

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.drawable.Icon
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import kotlinx.coroutines.flow.MutableStateFlow
import java.io.File

/**
 * Foreground-сервис: держит процесс живым на Android 15+ (Galaxy S25),
 * пока работает HTTP-сервер и идут загрузки. Постоянное монохромное
 * уведомление с кнопкой STOP. Термозащита через PowerManager.
 */
class LlamaService : Service() {

    companion object {
        const val CH = "pocketllama"
        const val A_STOP = "com.local.pocketllama.STOP"
        const val A_RESTART = "com.local.pocketllama.RESTART"

        val running = MutableStateFlow(false)
        val serverInfo = MutableStateFlow("server: offline")
        val lastTps = MutableStateFlow(0f)

        fun start(ctx: Context) {
            ctx.startForegroundService(Intent(ctx, LlamaService::class.java))
        }

        fun restart(ctx: Context) {
            ctx.startForegroundService(Intent(ctx, LlamaService::class.java).setAction(A_RESTART))
        }

        fun stop(ctx: Context) {
            ctx.startForegroundService(Intent(ctx, LlamaService::class.java).setAction(A_STOP))
        }
    }

    private var server: HttpServer? = null
    private var pm: PowerManager? = null
    private var thermal: PowerManager.OnThermalStatusChangedListener? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        Prefs.init(this)
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel(CH, "PocketLLama", NotificationManager.IMPORTANCE_LOW)
        )
        val n = notification()
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(1, n)
        }
        if (Build.VERSION.SDK_INT >= 29) {
            pm = getSystemService(PowerManager::class.java)
            thermal = PowerManager.OnThermalStatusChangedListener { status ->
                val hot = status >= PowerManager.THERMAL_STATUS_SEVERE
                LlamaEngine.thermalBlocked = hot
                if (hot) LlamaEngine.cancelCurrent()
            }
            pm?.addThermalStatusListener(mainExecutor, thermal!!)
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == A_STOP) {
            stopSelf()
            return START_NOT_STICKY
        }
        startServer()
        return START_STICKY
    }

    private fun startServer() {
        server?.stop()
        val port = Prefs.int("port", 8080)
        val bind = if (Prefs.bool("bind_lan", false)) "0.0.0.0" else "127.0.0.1"
        server = HttpServer(File(filesDir, "html"), port, bind).also {
            try {
                it.start()
                serverInfo.value = "server: $bind:$port"
                running.value = true
            } catch (e: Exception) {
                serverInfo.value = "server: error " + (e.message ?: "bind")
                running.value = false
            }
        }
        getSystemService(NotificationManager::class.java).notify(1, notification())
    }

    private fun notification(): Notification {
        val flags = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        val stopPi = PendingIntent.getService(
            this, 0, Intent(this, LlamaService::class.java).setAction(A_STOP), flags
        )
        val openPi = PendingIntent.getActivity(this, 1, Intent(this, MainActivity::class.java), flags)
        return Notification.Builder(this, CH)
            .setSmallIcon(R.drawable.ic_stat)
            .setContentTitle("PocketLLama")
            .setContentText(serverInfo.value + " · " + LlamaEngine.modelName())
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setColor(0xFF0A0A0A.toInt())
            .setContentIntent(openPi)
            .addAction(
                Notification.Action.Builder(
                    Icon.createWithResource(this, R.drawable.ic_stat), "STOP", stopPi
                ).build()
            )
            .build()
    }

    override fun onDestroy() {
        server?.stop()
        server = null
        if (Build.VERSION.SDK_INT >= 29) thermal?.let { pm?.removeThermalStatusListener(it) }
        LlamaEngine.cancelCurrent()
        LlamaEngine.unload()
        running.value = false
        serverInfo.value = "server: offline"
        super.onDestroy()
    }
}
''',
    "app/src/main/java/com/local/pocketllama/HttpServer.kt": r'''
package com.local.pocketllama

import kotlinx.coroutines.runBlocking
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedInputStream
import java.io.BufferedOutputStream
import java.io.File
import java.net.InetAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.URLDecoder
import java.util.UUID
import java.util.concurrent.Executors
import kotlin.concurrent.thread

/**
 * Локальный HTTP-сервер без внешних зависимостей (ServerSocket + org.json).
 *  - CORS на всех ответах + обработка OPTIONS;
 *  - GET /v1/models, POST /v1/chat/completions (stream и non-stream);
 *  - статика из filesDir/html по /html/<имя>.html (same origin для скриптов);
 *  - файловая песочница /fs/list|read|write|delete|mkdir строго внутри
 *    filesDir/html c проверкой canonicalPath (запрет ../).
 */
class HttpServer(private val htmlRoot: File, private val port: Int, private val bind: String) {

    private var sock: ServerSocket? = null
    @Volatile private var alive = false
    private val pool = Executors.newCachedThreadPool()

    fun start() {
        htmlRoot.mkdirs()
        sock = ServerSocket(port, 50, InetAddress.getByName(bind))
        alive = true
        thread(name = "pocketllama-http", isDaemon = true) {
            while (alive) {
                try {
                    val c = sock!!.accept()
                    pool.execute { handle(c) }
                } catch (e: Exception) {
                    if (!alive) break
                }
            }
        }
    }

    fun stop() {
        alive = false
        try { sock?.close() } catch (_: Exception) {}
        pool.shutdownNow()
    }

    private fun readLine(inp: BufferedInputStream): String? {
        val sb = StringBuilder()
        while (true) {
            val b = inp.read()
            if (b < 0) return if (sb.isEmpty()) null else sb.toString()
            if (b == '\n'.code) break
            if (b != '\r'.code) sb.append(b.toChar())
        }
        return sb.toString()
    }

    private fun parseQuery(q: String): Map<String, String> {
        if (q.isEmpty()) return emptyMap()
        return q.split("&").mapNotNull {
            val i = it.indexOf('=')
            if (i <= 0) null else
                URLDecoder.decode(it.substring(0, i), "UTF-8") to
                    URLDecoder.decode(it.substring(i + 1), "UTF-8")
        }.toMap()
    }

    private fun handle(c: Socket) {
        try {
            c.use { s ->
                s.soTimeout = 120000
                val inp = BufferedInputStream(s.getInputStream())
                val out = BufferedOutputStream(s.getOutputStream())
                val req = readLine(inp) ?: return
                val parts = req.split(" ")
                if (parts.size < 2) return
                val method = parts[0]
                val target = parts[1]
                val headers = HashMap<String, String>()
                while (true) {
                    val h = readLine(inp) ?: break
                    if (h.isEmpty()) break
                    val i = h.indexOf(':')
                    if (i > 0) headers[h.substring(0, i).trim().lowercase()] = h.substring(i + 1).trim()
                }
                val len = headers["content-length"]?.toIntOrNull() ?: 0
                val body = ByteArray(len)
                var off = 0
                while (off < len) {
                    val r = inp.read(body, off, len - off)
                    if (r < 0) break
                    off += r
                }
                val path = URLDecoder.decode(target.substringBefore('?'), "UTF-8")
                val query = parseQuery(target.substringAfter('?', ""))
                route(method, path, query, String(body, Charsets.UTF_8), out)
                out.flush()
            }
        } catch (_: Exception) {
        }
    }

    private fun route(method: String, path: String, q: Map<String, String>, body: String, out: BufferedOutputStream) {
        if (method == "OPTIONS") { send(out, 204, "text/plain", ByteArray(0)); return }
        when {
            method == "GET" && path == "/v1/models" -> models(out)
            method == "POST" && path == "/v1/chat/completions" -> chat(body, out)
            method == "GET" && path.startsWith("/html/") -> static(path.removePrefix("/html/"), out)
            method == "GET" && path == "/fs/list" -> fsList(q["path"] ?: "", out)
            method == "GET" && path == "/fs/read" -> fsRead(q["path"] ?: "", out)
            method == "POST" && path == "/fs/write" -> fsWrite(body, out)
            method == "POST" && path == "/fs/delete" -> fsDelete(body, out)
            method == "POST" && path == "/fs/mkdir" -> fsMkdir(body, out)
            path == "/" -> send(out, 200, "text/plain; charset=utf-8", "PocketLLama local server: OK\n".toByteArray())
            else -> err(out, 404, "not found: $path")
        }
    }

    private fun reason(code: Int): String = when (code) {
        200 -> "OK"; 204 -> "No Content"; 400 -> "Bad Request"; 403 -> "Forbidden"
        404 -> "Not Found"; 500 -> "Internal Server Error"; else -> "Status"
    }

    private fun head(code: Int, type: String, len: Long?): String =
        "HTTP/1.1 $code ${reason(code)}\r\n" +
            "Content-Type: $type\r\n" +
            (if (len != null) "Content-Length: $len\r\n" else "") +
            "Access-Control-Allow-Origin: *\r\n" +
            "Access-Control-Allow-Headers: *\r\n" +
            "Access-Control-Allow-Methods: GET, POST, OPTIONS\r\n" +
            "Connection: close\r\n\r\n"

    private fun send(out: BufferedOutputStream, code: Int, type: String, bytes: ByteArray) {
        out.write(head(code, type, bytes.size.toLong()).toByteArray(Charsets.UTF_8))
        out.write(bytes)
    }

    private fun err(out: BufferedOutputStream, code: Int, msg: String) {
        send(out, code, "application/json", JSONObject().put("error", msg).toString().toByteArray())
    }

    private fun models(out: BufferedOutputStream) {
        val arr = JSONArray()
        File(htmlRoot.parentFile, "models").listFiles { f -> f.name.endsWith(".gguf") }
            ?.sortedBy { it.name }?.forEach {
                arr.put(
                    JSONObject().put("id", it.name).put("object", "model")
                        .put("owned_by", "local").put("bytes", it.length())
                )
            }
        send(out, 200, "application/json",
            JSONObject().put("object", "list").put("data", arr).toString().toByteArray())
    }

    private fun chat(body: String, out: BufferedOutputStream) {
        val req = try { JSONObject(body) } catch (e: Exception) { err(out, 400, "invalid JSON"); return }
        val msgs = req.optJSONArray("messages") ?: JSONArray()
        val pairs = ArrayList<Pair<String, String>>()
        for (i in 0 until msgs.length()) {
            val m = msgs.optJSONObject(i) ?: continue
            pairs.add(m.optString("role", "user") to m.optString("content", ""))
        }
        var system = Prefs.str("sys_prompt", D_SYS)
        if (req.optJSONObject("response_format")?.optString("type") == "json_object") {
            system += "\nRespond with a single valid JSON object and nothing else."
        }
        val d = GenParams.fromPrefs()
        val stops = when (val sv = req.opt("stop")) {
            is String -> listOf(sv)
            is JSONArray -> (0 until sv.length()).map { sv.optString(it) }
            else -> d.stop
        }
        val p = d.copy(
            maxTokens = req.optInt("max_tokens", d.maxTokens),
            temperature = req.optDouble("temperature", d.temperature.toDouble()).toFloat(),
            topP = req.optDouble("top_p", d.topP.toDouble()).toFloat(),
            topK = req.optInt("top_k", d.topK),
            minP = req.optDouble("min_p", d.minP.toDouble()).toFloat(),
            repeatPenalty = req.optDouble("repeat_penalty", d.repeatPenalty.toDouble()).toFloat(),
            presencePenalty = req.optDouble("presence_penalty", d.presencePenalty.toDouble()).toFloat(),
            frequencyPenalty = req.optDouble("frequency_penalty", d.frequencyPenalty.toDouble()).toFloat(),
            seed = req.optInt("seed", d.seed),
            stop = stops,
        )
        val (sys, prompt) = LlamaEngine.promptFromMessages(system, pairs)
        val stream = req.optBoolean("stream", false)
        val id = "chatcmpl-" + UUID.randomUUID().toString().replace("-", "").take(24)
        val created = System.currentTimeMillis() / 1000
        val model = File(Prefs.str("model_path", "local.gguf")).name

        if (stream) {
            out.write(head(200, "text/event-stream", null).toByteArray(Charsets.UTF_8))
            out.flush()
            var broken = false
            runBlocking {
                LlamaEngine.generate(sys, prompt, p) { tok ->
                    if (!broken) {
                        val chunk = JSONObject()
                            .put("id", id).put("object", "chat.completion.chunk")
                            .put("created", created).put("model", model)
                            .put("choices", JSONArray().put(
                                JSONObject().put("index", 0)
                                    .put("delta", JSONObject().put("content", tok))
                                    .put("finish_reason", JSONObject.NULL)
                            ))
                        try {
                            out.write(("data: $chunk\n\n").toByteArray(Charsets.UTF_8))
                            out.flush()
                        } catch (e: Exception) {
                            broken = true
                            LlamaEngine.cancelCurrent()
                        }
                    }
                }
            }
            if (!broken) {
                val fin = JSONObject()
                    .put("id", id).put("object", "chat.completion.chunk")
                    .put("created", created).put("model", model)
                    .put("choices", JSONArray().put(
                        JSONObject().put("index", 0)
                            .put("delta", JSONObject())
                            .put("finish_reason", "stop")
                    ))
                try {
                    out.write(("data: $fin\n\n").toByteArray(Charsets.UTF_8))
                    out.write("data: [DONE]\n\n".toByteArray(Charsets.UTF_8))
                    out.flush()
                } catch (_: Exception) {}
            }
        } else {
            var n = 0
            val text = runBlocking { LlamaEngine.generate(sys, prompt, p) { n++ } }
            val completion = if (LlamaEngine.lastTokens > 0) LlamaEngine.lastTokens else n
            val resp = JSONObject()
                .put("id", id).put("object", "chat.completion")
                .put("created", created).put("model", model)
                .put("choices", JSONArray().put(
                    JSONObject().put("index", 0)
                        .put("message", JSONObject().put("role", "assistant").put("content", text))
                        .put("finish_reason", "stop")
                ))
                .put("usage", JSONObject()
                    .put("prompt_tokens", prompt.length / 4)
                    .put("completion_tokens", completion)
                    .put("total_tokens", prompt.length / 4 + completion))
            send(out, 200, "application/json", resp.toString().toByteArray())
        }
        LlamaService.lastTps.value = LlamaEngine.lastTps
    }

    // Песочница: canonicalPath обязан остаться внутри filesDir/html.
    private fun safe(rel: String): File? {
        val rootC = htmlRoot.canonicalFile
        val f = File(rootC, rel).canonicalFile
        return if (f.path == rootC.path || f.path.startsWith(rootC.path + File.separator)) f else null
    }

    private fun mime(name: String): String = when (name.substringAfterLast('.', "").lowercase()) {
        "html", "htm" -> "text/html; charset=utf-8"
        "js", "mjs" -> "text/javascript; charset=utf-8"
        "css" -> "text/css; charset=utf-8"
        "json" -> "application/json"
        "txt" -> "text/plain; charset=utf-8"
        "png" -> "image/png"
        "jpg", "jpeg" -> "image/jpeg"
        "gif" -> "image/gif"
        "svg" -> "image/svg+xml"
        "webp" -> "image/webp"
        "wasm" -> "application/wasm"
        "mp3" -> "audio/mpeg"
        "ogg" -> "audio/ogg"
        "wav" -> "audio/wav"
        else -> "application/octet-stream"
    }

    private fun static(rel: String, out: BufferedOutputStream) {
        var f = safe(rel) ?: run { err(out, 403, "path outside sandbox"); return }
        if (f.isDirectory) f = File(f, "index.html")
        if (!f.isFile) { err(out, 404, "not found"); return }
        send(out, 200, mime(f.name), f.readBytes())
    }

    private fun fsList(rel: String, out: BufferedOutputStream) {
        val f = safe(rel) ?: run { err(out, 403, "path outside sandbox"); return }
        val arr = JSONArray()
        f.listFiles()?.sortedBy { it.name }?.forEach {
            arr.put(JSONObject().put("name", it.name).put("dir", it.isDirectory).put("size", it.length()))
        }
        send(out, 200, "application/json",
            JSONObject().put("path", rel).put("entries", arr).toString().toByteArray())
    }

    private fun fsRead(rel: String, out: BufferedOutputStream) {
        val f = safe(rel) ?: run { err(out, 403, "path outside sandbox"); return }
        if (!f.isFile) { err(out, 404, "not found"); return }
        send(out, 200, "application/json",
            JSONObject().put("path", rel).put("content", f.readText()).toString().toByteArray())
    }

    private fun fsWrite(body: String, out: BufferedOutputStream) {
        val req = try { JSONObject(body) } catch (e: Exception) { err(out, 400, "invalid JSON"); return }
        val f = safe(req.optString("path")) ?: run { err(out, 403, "path outside sandbox"); return }
        f.parentFile?.mkdirs()
        f.writeText(req.optString("content"))
        send(out, 200, "application/json",
            JSONObject().put("ok", true).put("bytes", f.length()).toString().toByteArray())
    }

    private fun fsDelete(body: String, out: BufferedOutputStream) {
        val req = try { JSONObject(body) } catch (e: Exception) { err(out, 400, "invalid JSON"); return }
        val f = safe(req.optString("path")) ?: run { err(out, 403, "path outside sandbox"); return }
        if (f.path == htmlRoot.canonicalFile.path) { err(out, 403, "cannot delete sandbox root"); return }
        val ok = f.deleteRecursively()
        send(out, 200, "application/json", JSONObject().put("ok", ok).toString().toByteArray())
    }

    private fun fsMkdir(body: String, out: BufferedOutputStream) {
        val req = try { JSONObject(body) } catch (e: Exception) { err(out, 400, "invalid JSON"); return }
        val f = safe(req.optString("path")) ?: run { err(out, 403, "path outside sandbox"); return }
        val ok = f.mkdirs() || f.isDirectory
        send(out, 200, "application/json", JSONObject().put("ok", ok).toString().toByteArray())
    }
}
''',
    "app/src/main/java/com/local/pocketllama/HfDownloader.kt": r'''
package com.local.pocketllama

import android.content.Context
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import org.json.JSONArray
import java.io.File
import java.io.RandomAccessFile
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

data class HfRepo(val id: String, val downloads: Long)
data class HfFile(val path: String, val size: Long)

/**
 * Клиент Hugging Face на HttpURLConnection (без внешних зависимостей).
 * Поиск:  /api/models?search=<query>&filter=gguf&sort=downloads&direction=-1&limit=20
 * Файлы:  /api/models/<repo_id>/tree/main?recursive=true  (JSON-версия страницы tree/main)
 * Скачать: /<repo_id>/resolve/main/<filename>  (+ Range для докачки, Bearer для gated)
 */
object Hf {
    private fun get(url: String, token: String): String {
        val c = URL(url).openConnection() as HttpURLConnection
        c.connectTimeout = 20000
        c.readTimeout = 30000
        c.setRequestProperty("User-Agent", "PocketLLama/1.0")
        if (token.isNotBlank()) c.setRequestProperty("Authorization", "Bearer $token")
        try {
            if (c.responseCode !in 200..299) throw RuntimeException("HTTP " + c.responseCode)
            return c.inputStream.bufferedReader().readText()
        } finally {
            c.disconnect()
        }
    }

    fun search(query: String, token: String): List<HfRepo> {
        val q = URLEncoder.encode(query, "UTF-8")
        val arr = JSONArray(get(
            "https://huggingface.co/api/models?search=$q&filter=gguf&sort=downloads&direction=-1&limit=20",
            token
        ))
        return (0 until arr.length()).map {
            val o = arr.getJSONObject(it)
            HfRepo(o.optString("id", o.optString("modelId")), o.optLong("downloads"))
        }
    }

    fun files(repo: String, token: String): List<HfFile> {
        val arr = JSONArray(get("https://huggingface.co/api/models/$repo/tree/main?recursive=true", token))
        val res = ArrayList<HfFile>()
        for (i in 0 until arr.length()) {
            val o = arr.getJSONObject(i)
            if (o.optString("type") != "file") continue
            val p = o.optString("path")
            if (!p.endsWith(".gguf")) continue
            val size = o.optJSONObject("lfs")?.optLong("size") ?: o.optLong("size")
            res.add(HfFile(p, size))
        }
        return res.sortedBy { it.path }
    }

    fun resolveUrl(repo: String, path: String): String {
        val enc = path.split("/").joinToString("/") {
            URLEncoder.encode(it, "UTF-8").replace("+", "%20")
        }
        return "https://huggingface.co/$repo/resolve/main/$enc"
    }
}

/**
 * Менеджер загрузок в filesDir/models: докачка через Range (.part-файл),
 * прогресс, скорость, пауза/отмена. Живёт в процессе, который держит LlamaService.
 */
object Downloads {

    class Task(val repo: String, val path: String, val total: Long, dir: File) {
        val name: String = path.substringAfterLast('/')
        val target = File(dir, name)
        val part = File(dir, name + ".part")
        val progress = MutableStateFlow(0L)
        val speed = MutableStateFlow(0L)
        val state = MutableStateFlow("queued")
        @Volatile var pause = false
        @Volatile var cancel = false
        var job: Job? = null
    }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    val tasks = MutableStateFlow<List<Task>>(emptyList())

    fun start(ctx: Context, repo: String, path: String, size: Long, token: String) {
        val dir = File(ctx.filesDir, "models").apply { mkdirs() }
        val t = Task(repo, path, size, dir)
        tasks.value = tasks.value + t
        run(t, token)
    }

    fun pause(t: Task) { t.pause = true }

    fun cancel(t: Task) { t.cancel = true }

    fun resume(t: Task, token: String) {
        t.pause = false
        t.cancel = false
        run(t, token)
    }

    private fun run(t: Task, token: String) {
        t.job = scope.launch {
            t.state.value = "downloading"
            try {
                var done = if (t.part.exists()) t.part.length() else 0L
                t.progress.value = done
                val c = URL(Hf.resolveUrl(t.repo, t.path)).openConnection() as HttpURLConnection
                c.connectTimeout = 20000
                c.readTimeout = 30000
                c.instanceFollowRedirects = true
                c.setRequestProperty("User-Agent", "PocketLLama/1.0")
                if (token.isNotBlank()) c.setRequestProperty("Authorization", "Bearer $token")
                if (done > 0) c.setRequestProperty("Range", "bytes=$done-")
                val code = c.responseCode
                if (code == 200 && done > 0) {
                    // Сервер проигнорировал Range — начинаем заново.
                    done = 0
                    t.part.delete()
                } else if (code !in 200..299) {
                    throw RuntimeException("HTTP $code")
                }
                val raf = RandomAccessFile(t.part, "rw")
                raf.seek(done)
                val input = c.inputStream
                val buf = ByteArray(65536)
                var lastT = System.currentTimeMillis()
                var lastB = done
                while (true) {
                    if (t.cancel) {
                        raf.close(); input.close(); c.disconnect()
                        t.part.delete()
                        t.state.value = "canceled"
                        t.speed.value = 0
                        return@launch
                    }
                    if (t.pause) {
                        raf.close(); input.close(); c.disconnect()
                        t.state.value = "paused"
                        t.speed.value = 0
                        return@launch
                    }
                    val r = input.read(buf)
                    if (r < 0) break
                    raf.write(buf, 0, r)
                    done += r
                    val now = System.currentTimeMillis()
                    if (now - lastT >= 500) {
                        t.progress.value = done
                        t.speed.value = (done - lastB) * 1000 / (now - lastT)
                        lastT = now
                        lastB = done
                    }
                }
                raf.close(); input.close(); c.disconnect()
                t.progress.value = done
                t.speed.value = 0
                if (t.target.exists()) t.target.delete()
                t.part.renameTo(t.target)
                t.state.value = "done"
                Bus.rev++
            } catch (e: Exception) {
                t.speed.value = 0
                t.state.value = if (t.cancel) "canceled" else "error: " + (e.message ?: "io")
            }
        }
    }
}
''',
    "app/src/main/java/com/local/pocketllama/WebViewActivity.kt": r'''
package com.local.pocketllama

import android.annotation.SuppressLint
import android.app.Activity
import android.graphics.Color
import android.graphics.Typeface
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.webkit.ConsoleMessage
import android.webkit.CookieManager
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.io.ByteArrayInputStream

/**
 * Полноэкранный изолированный WebView для .html-скриптов. Без Google-обвеса:
 * safeBrowsing выключен, формы не сохраняются, сторонние cookies запрещены,
 * геопозиция выключена, кэш на диск отключён (LOAD_NO_CACHE), внешние запросы
 * блокируются в shouldInterceptRequest (кроме 127.0.0.1/localhost), если
 * тумблер "allow external network" выключен. Сверху — компактное
 * полупрозрачное чёрно-белое меню: BACK / RELOAD / CONSOLE / FULLSCREEN.
 */
class WebViewActivity : Activity() {

    private lateinit var web: WebView
    private lateinit var consoleScroll: ScrollView
    private lateinit var consoleView: TextView
    private val logs = StringBuilder()
    private var allowNetwork = false
    private var full = false

    private val mp = ViewGroup.LayoutParams.MATCH_PARENT
    private val wc = ViewGroup.LayoutParams.WRAP_CONTENT

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Prefs.init(this)
        allowNetwork = intent.getBooleanExtra("allow_network", false)
        val url = intent.getStringExtra("url") ?: "http://127.0.0.1:8080/html/demo.html"

        val root = FrameLayout(this)
        web = WebView(this)
        val s = web.settings
        s.javaScriptEnabled = true
        s.domStorageEnabled = true
        s.safeBrowsingEnabled = false
        s.allowContentAccess = false
        s.allowFileAccess = false
        @Suppress("DEPRECATION")
        s.saveFormData = false
        s.cacheMode = WebSettings.LOAD_NO_CACHE
        s.setGeolocationEnabled(false)
        s.mediaPlaybackRequiresUserGesture = true
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false)
        web.setBackgroundColor(Color.BLACK)

        web.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
                val host = request.url.host ?: ""
                val local = host == "127.0.0.1" || host == "localhost" || host == "::1" || host == "[::1]"
                if (!allowNetwork && !local) {
                    // Пустой ответ вместо любого внешнего запроса.
                    return WebResourceResponse("text/plain", "utf-8", ByteArrayInputStream(ByteArray(0)))
                }
                return null
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onConsoleMessage(m: ConsoleMessage): Boolean {
                logs.append("[").append(m.messageLevel()).append("] ").append(m.message())
                    .append(" @").append(m.sourceId()).append(":").append(m.lineNumber()).append("\n")
                consoleView.text = logs.toString()
                return true
            }
        }
        root.addView(web, FrameLayout.LayoutParams(mp, mp))

        consoleView = TextView(this).apply {
            setTextColor(Color.WHITE)
            typeface = Typeface.MONOSPACE
            textSize = 11f
            setPadding(20, 20, 20, 20)
            text = "console: empty"
        }
        consoleScroll = ScrollView(this).apply {
            setBackgroundColor(0xCC000000.toInt())
            addView(consoleView)
            visibility = View.GONE
        }
        root.addView(consoleScroll, FrameLayout.LayoutParams(mp, mp))

        val menu = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setBackgroundColor(0xAA000000.toInt())
            setPadding(8, 8, 8, 8)
        }
        fun btn(label: String, act: () -> Unit): TextView = TextView(this).apply {
            text = label
            setTextColor(Color.WHITE)
            typeface = Typeface.MONOSPACE
            textSize = 11f
            setPadding(18, 10, 18, 10)
            setOnClickListener { act() }
        }
        menu.addView(btn("BACK") { if (web.canGoBack()) web.goBack() else finish() })
        menu.addView(btn("RELOAD") { web.reload() })
        menu.addView(btn("CONSOLE") {
            consoleScroll.visibility = if (consoleScroll.visibility == View.GONE) View.VISIBLE else View.GONE
        })
        menu.addView(btn("FULLSCREEN") { toggleFull() })
        root.addView(menu, FrameLayout.LayoutParams(wc, wc, Gravity.TOP or Gravity.END))

        setContentView(root)
        web.loadUrl(url)
    }

    private fun toggleFull() {
        full = !full
        if (Build.VERSION.SDK_INT >= 30) {
            val c = window.insetsController ?: return
            if (full) {
                c.hide(WindowInsets.Type.systemBars())
                c.systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            } else {
                c.show(WindowInsets.Type.systemBars())
            }
        } else {
            @Suppress("DEPRECATION")
            window.decorView.systemUiVisibility = if (full) {
                View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
                    View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
            } else {
                View.SYSTEM_UI_FLAG_VISIBLE
            }
        }
    }

    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack() else super.onBackPressed()
    }

    override fun onDestroy() {
        web.destroy()
        super.onDestroy()
    }
}
''',
    "app/src/main/java/com/local/pocketllama/MainActivity.kt": r'''
package com.local.pocketllama

import android.app.ActivityManager
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import android.provider.OpenableColumns
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import kotlin.math.roundToInt

// ---- Монохромная палитра: только чёрный, графит, серый, белый. ----
val Black = Color(0xFF000000)
val Carbon = Color(0xFF0A0A0A)
val Graphite12 = Color(0xFF121212)
val Graphite = Color(0xFF141414)
val Panel = Color(0xFF1F1F1F)
val Line = Color(0xFF2E2E2E)
val Dim = Color(0xFF8A8A8A)
val White = Color(0xFFFFFFFF)
val OffWhite = Color(0xFFE5E5E5)

val appScope = CoroutineScope(SupervisorJob() + Dispatchers.Main)

data class Msg(val role: String, val text: String, val tps: Float = 0f)

val chatMessages = mutableStateListOf<Msg>()
var chatBusy by mutableStateOf(false)
var chatStream by mutableStateOf("")
var chatInput by mutableStateOf("")

var hfQuery by mutableStateOf("qwen2.5 0.5b instruct")
var hfResults by mutableStateOf<List<HfRepo>>(emptyList())
var hfOpenRepo by mutableStateOf("")
var hfFiles by mutableStateOf<List<HfFile>>(emptyList())
var hfStatus by mutableStateOf("")

// Кастомизация интерфейса из настроек.
object Look {
    fun bg(): Color = when (Prefs.str("bg", "#000000")) {
        "#0A0A0A" -> Carbon
        "#121212" -> Graphite12
        else -> Black
    }
    fun font(): FontFamily =
        if (Prefs.str("font", "mono") == "mono") FontFamily.Monospace else FontFamily.SansSerif
    fun scale(): Float = Prefs.int("text_scale", 100) / 100f
    fun corner() = Prefs.int("corner", 4).dp
    fun border() = Prefs.int("border", 1).dp
    fun pad() = if (Prefs.bool("compact", false)) 6.dp else 12.dp
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Prefs.init(this)
        if (Build.VERSION.SDK_INT >= 33) {
            requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 1)
        }
        File(filesDir, "models").mkdirs()
        val html = File(filesDir, "html")
        html.mkdirs()
        if (html.listFiles().isNullOrEmpty()) {
            try {
                assets.open("demo.html").use { inp ->
                    File(html, "demo.html").outputStream().use { inp.copyTo(it) }
                }
            } catch (_: Exception) {}
        }
        LlamaService.start(this)
        setContent { App() }
    }
}

// ---- Базовые монохромные компоненты ----

@Composable
fun Txt(t: String, size: Int = 14, color: Color = OffWhite, bold: Boolean = false) {
    androidx.compose.material3.Text(
        text = t,
        fontSize = (size * Look.scale()).sp,
        color = color,
        fontFamily = Look.font(),
        fontWeight = if (bold) FontWeight.Bold else FontWeight.Normal,
    )
}

@Composable
fun Btn(label: String, onClick: () -> Unit) {
    Box(
        Modifier
            .border(Look.border(), Line, RoundedCornerShape(Look.corner()))
            .background(Graphite, RoundedCornerShape(Look.corner()))
            .clickable(onClick = onClick)
            .padding(horizontal = 10.dp, vertical = 6.dp)
    ) { Txt(label, 12, White) }
}

@Composable
fun Field(value: String, onChange: (String) -> Unit, modifier: Modifier = Modifier, singleLine: Boolean = true) {
    BasicTextField(
        value = value,
        onValueChange = onChange,
        singleLine = singleLine,
        textStyle = TextStyle(
            color = OffWhite,
            fontFamily = Look.font(),
            fontSize = (14 * Look.scale()).sp,
        ),
        cursorBrush = SolidColor(White),
        modifier = modifier
            .background(Panel, RoundedCornerShape(Look.corner()))
            .border(Look.border(), Line, RoundedCornerShape(Look.corner()))
            .padding(8.dp),
    )
}

@Composable
fun Card(content: @Composable () -> Unit) {
    Column(
        Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp)
            .background(Carbon, RoundedCornerShape(Look.corner()))
            .border(Look.border(), Line, RoundedCornerShape(Look.corner()))
            .padding(Look.pad())
    ) { content() }
}

@Composable
fun Section(title: String, content: @Composable () -> Unit) {
    var open by remember { mutableStateOf(false) }
    Column(
        Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp)
            .background(Carbon, RoundedCornerShape(Look.corner()))
            .border(Look.border(), Line, RoundedCornerShape(Look.corner()))
            .padding(Look.pad())
    ) {
        Row(
            Modifier.fillMaxWidth().clickable { open = !open },
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(Modifier.weight(1f)) { Txt(title, 14, White, true) }
            Txt(if (open) "[-]" else "[+]", 14, Dim)
        }
        if (open) {
            Spacer(Modifier.height(8.dp))
            content()
        }
    }
}

@Composable
fun SwitchRow(label: String, key: String, def: Boolean) {
    Row(
        Modifier.fillMaxWidth().padding(vertical = 2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.weight(1f)) { Txt(label, 12, Dim) }
        Switch(
            checked = Prefs.bool(key, def),
            onCheckedChange = { Prefs.setBool(key, it) },
            colors = SwitchDefaults.colors(
                checkedThumbColor = White,
                checkedTrackColor = Line,
                checkedBorderColor = Line,
                uncheckedThumbColor = Dim,
                uncheckedTrackColor = Panel,
                uncheckedBorderColor = Line,
            ),
        )
    }
}

@Composable
fun IntRow(label: String, key: String, def: Int, min: Int, max: Int) {
    var text by remember(key) { mutableStateOf(Prefs.int(key, def).toString()) }
    Row(
        Modifier.fillMaxWidth().padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.weight(1f)) { Txt(label, 12, Dim) }
        Field(text, { s ->
            text = s
            s.toIntOrNull()?.let { Prefs.setInt(key, it.coerceIn(min, max)) }
        }, Modifier.width(110.dp))
    }
}

@Composable
fun TextRow(label: String, key: String, def: String, singleLine: Boolean = true) {
    Column(Modifier.padding(vertical = 4.dp)) {
        Txt(label, 12, Dim)
        Spacer(Modifier.height(4.dp))
        Field(Prefs.str(key, def), { Prefs.setStr(key, it) }, Modifier.fillMaxWidth(), singleLine)
    }
}

@Composable
fun SliderIntRow(label: String, key: String, def: Int, min: Float, max: Float) {
    val v = Prefs.int(key, def)
    Column(Modifier.padding(vertical = 2.dp)) {
        Row {
            Box(Modifier.weight(1f)) { Txt(label, 12, Dim) }
            Txt(v.toString(), 12, White)
        }
        Slider(
            value = v.toFloat(),
            onValueChange = { Prefs.setInt(key, it.roundToInt()) },
            valueRange = min..max,
            colors = SliderDefaults.colors(
                thumbColor = White, activeTrackColor = OffWhite, inactiveTrackColor = Line,
            ),
        )
    }
}

@Composable
fun SliderFltRow(label: String, key: String, def: Float, min: Float, max: Float) {
    val v = Prefs.flt(key, def)
    Column(Modifier.padding(vertical = 2.dp)) {
        Row {
            Box(Modifier.weight(1f)) { Txt(label, 12, Dim) }
            Txt("%.2f".format(v), 12, White)
        }
        Slider(
            value = v,
            onValueChange = { Prefs.setFlt(key, it) },
            valueRange = min..max,
            colors = SliderDefaults.colors(
                thumbColor = White, activeTrackColor = OffWhite, inactiveTrackColor = Line,
            ),
        )
    }
}

@Composable
fun ChoiceRow(label: String, key: String, def: String, options: List<String>) {
    Column(Modifier.padding(vertical = 4.dp)) {
        Txt(label, 12, Dim)
        Spacer(Modifier.height(4.dp))
        Row {
            options.forEach { o ->
                val sel = Prefs.str(key, def) == o
                Box(
                    Modifier
                        .padding(end = 6.dp)
                        .border(if (sel) 1.dp else Look.border(), if (sel) White else Line,
                            RoundedCornerShape(Look.corner()))
                        .clickable { Prefs.setStr(key, o) }
                        .padding(horizontal = 10.dp, vertical = 6.dp)
                ) { Txt(o, 11, if (sel) White else Dim) }
            }
        }
    }
}

// ---- Каркас приложения: 4 вкладки HTML / CHAT / HF / CFG ----

@Composable
fun App() {
    Bus.rev
    val ctx = LocalContext.current
    var tab by remember { mutableIntStateOf(1) }
    var importKind by remember { mutableStateOf("html") }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) importFile(ctx, uri, importKind)
    }
    MaterialTheme(
        colorScheme = darkColorScheme(
            background = Look.bg(), surface = Look.bg(),
            primary = White, onPrimary = Black, secondary = Dim,
            onBackground = OffWhite, onSurface = OffWhite, outline = Line,
            surfaceVariant = Panel, onSurfaceVariant = OffWhite,
        )
    ) {
        Scaffold(
            containerColor = Look.bg(),
            bottomBar = {
                Row(Modifier.fillMaxWidth().background(Carbon).border(Look.border(), Line)) {
                    listOf("HTML", "CHAT", "HF", "CFG").forEachIndexed { i, t ->
                        Box(
                            Modifier.weight(1f).clickable { tab = i }.padding(vertical = 14.dp),
                            contentAlignment = Alignment.Center,
                        ) { Txt(t, 13, if (tab == i) White else Dim, tab == i) }
                    }
                }
            },
        ) { pad ->
            Column(Modifier.fillMaxSize().padding(pad).background(Look.bg())) {
                if (Prefs.bool("telemetry", true)) Telemetry()
                when (tab) {
                    0 -> HtmlScreen(ctx) { importKind = "html"; picker.launch(arrayOf("*/*")) }
                    1 -> ChatScreen(ctx)
                    2 -> HfScreen(ctx)
                    else -> CfgScreen(ctx) { importKind = "gguf"; picker.launch(arrayOf("*/*")) }
                }
            }
        }
    }
}

@Composable
fun Telemetry() {
    val ctx = LocalContext.current
    var ram by remember { mutableStateOf("") }
    val tps by LlamaService.lastTps.collectAsState()
    val srv by LlamaService.serverInfo.collectAsState()
    LaunchedEffect(Unit) {
        while (true) {
            val rt = Runtime.getRuntime()
            val used = (rt.totalMemory() - rt.freeMemory()) / 1048576
            val am = ctx.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
            val mi = ActivityManager.MemoryInfo()
            am.getMemoryInfo(mi)
            ram = "RAM ${used}M / avail ${mi.availMem / 1048576}M"
            delay(2000)
        }
    }
    Row(Modifier.fillMaxWidth().background(Carbon).padding(horizontal = Look.pad(), vertical = 6.dp)) {
        Txt("$ram · ${"%.1f".format(tps)} tok/s · $srv", 11, Dim)
    }
}

// ---- Вкладка HTML ----

@Composable
fun HtmlScreen(ctx: Context, onImport: () -> Unit) {
    Bus.rev
    val files = File(ctx.filesDir, "html").listFiles()?.filter { it.isFile }?.sortedBy { it.name }
        ?: emptyList()
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(Look.pad())) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) { Txt("HTML SANDBOX", 16, White, true) }
            Btn("IMPORT") { onImport() }
        }
        Spacer(Modifier.height(6.dp))
        Txt("origin: http://127.0.0.1:${Prefs.int("port", 8080)}/html/", 11, Dim)
        Spacer(Modifier.height(10.dp))
        if (files.isEmpty()) Txt("no .html files — IMPORT one", 13, Dim)
        files.forEach { f ->
            Card {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.weight(1f)) { Txt(f.name, 13, OffWhite) }
                    Btn("OPEN") { openHtml(ctx, f.name) }
                    Spacer(Modifier.width(6.dp))
                    Btn("DEL") { f.delete(); Bus.rev++ }
                }
            }
        }
    }
}

fun openHtml(ctx: Context, name: String) {
    val port = Prefs.int("port", 8080)
    ctx.startActivity(
        Intent(ctx, WebViewActivity::class.java)
            .putExtra("url", "http://127.0.0.1:$port/html/$name")
            .putExtra("allow_network", Prefs.bool("allow_network", false))
    )
}

// ---- Вкладка CHAT ----

@Composable
fun ChatScreen(ctx: Context) {
    val listState = rememberLazyListState()
    LaunchedEffect(chatMessages.size, chatStream) {
        val n = chatMessages.size + (if (chatBusy) 1 else 0)
        if (n > 0) listState.scrollToItem(n - 1)
    }
    Column(Modifier.fillMaxSize().padding(Look.pad())) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) { Txt("CHAT", 16, White, true) }
            Btn("CLEAR") { chatMessages.clear(); chatStream = "" }
        }
        Spacer(Modifier.height(6.dp))
        LazyColumn(Modifier.weight(1f).fillMaxWidth(), state = listState) {
            items(chatMessages) { m ->
                Column(
                    Modifier
                        .fillMaxWidth()
                        .padding(vertical = 4.dp)
                        .background(if (m.role == "user") Panel else Carbon, RoundedCornerShape(Look.corner()))
                        .border(Look.border(), Line, RoundedCornerShape(Look.corner()))
                        .clickable { copy(ctx, m.text) }
                        .padding(Look.pad())
                ) {
                    Txt(m.role.uppercase(), 10, Dim, true)
                    Spacer(Modifier.height(3.dp))
                    Txt(m.text, 14, OffWhite)
                    if (m.role == "assistant" && m.tps > 0f) {
                        Txt("%.1f tok/s · tap to copy".format(m.tps), 10, Dim)
                    }
                }
            }
            if (chatBusy) {
                item {
                    Column(
                        Modifier
                            .fillMaxWidth()
                            .padding(vertical = 4.dp)
                            .background(Carbon, RoundedCornerShape(Look.corner()))
                            .border(Look.border(), Line, RoundedCornerShape(Look.corner()))
                            .padding(Look.pad())
                    ) {
                        Txt("ASSISTANT", 10, Dim, true)
                        Txt(if (chatStream.isEmpty()) "…" else chatStream, 14, OffWhite)
                    }
                }
            }
        }
        Spacer(Modifier.height(6.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Field(chatInput, { chatInput = it }, Modifier.weight(1f))
            Spacer(Modifier.width(6.dp))
            if (chatBusy) {
                Btn("STOP") { LlamaEngine.cancelCurrent() }
            } else {
                Btn("SEND") {
                    val t = chatInput.trim()
                    if (t.isNotEmpty()) { chatInput = ""; sendChat(t) }
                }
            }
        }
    }
}

fun sendChat(input: String) {
    if (chatBusy) return
    chatMessages.add(Msg("user", input))
    chatBusy = true
    chatStream = ""
    appScope.launch {
        val sb = StringBuilder()
        val t0 = SystemClock.elapsedRealtime()
        val text = withContext(Dispatchers.IO) {
            val hist = chatMessages.toList().map { it.role to it.text }
            val (sys, prompt) = LlamaEngine.promptFromMessages(Prefs.str("sys_prompt", D_SYS), hist)
            LlamaEngine.generate(sys, prompt, GenParams.fromPrefs()) { tok ->
                sb.append(tok)
                chatStream = sb.toString()
            }
        }
        val dt = (SystemClock.elapsedRealtime() - t0) / 1000f
        val tps = if (LlamaEngine.lastTps > 0f) LlamaEngine.lastTps
        else if (dt > 0f) sb.length / 4f / dt else 0f
        LlamaService.lastTps.value = tps
        chatMessages.add(Msg("assistant", if (text.isEmpty()) "[cancelled]" else text, tps))
        chatStream = ""
        chatBusy = false
    }
}

fun copy(ctx: Context, text: String) {
    val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
    cm.setPrimaryClip(ClipData.newPlainText("PocketLLama", text))
    Toast.makeText(ctx, "copied", Toast.LENGTH_SHORT).show()
}

// ---- Вкладка HF ----

fun fmtSize(b: Long): String = when {
    b >= 1073741824L -> "%.2f GB".format(b / 1073741824.0)
    b >= 1048576L -> "%.1f MB".format(b / 1048576.0)
    b >= 1024L -> "%.0f KB".format(b / 1024.0)
    else -> "$b B"
}

@Composable
fun HfScreen(ctx: Context) {
    Bus.rev
    val tasks by Downloads.tasks.collectAsState()
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(Look.pad())) {
        Txt("HUGGING FACE", 16, White, true)
        Spacer(Modifier.height(6.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Field(hfQuery, { hfQuery = it }, Modifier.weight(1f))
            Spacer(Modifier.width(6.dp))
            Btn("SEARCH") {
                hfStatus = "searching…"
                appScope.launch {
                    try {
                        val r = withContext(Dispatchers.IO) {
                            Hf.search(hfQuery, Prefs.str("hf_token", ""))
                        }
                        hfResults = r
                        hfStatus = "${r.size} repos"
                    } catch (e: Exception) {
                        hfStatus = "error: " + (e.message ?: "network")
                    }
                }
            }
        }
        if (hfStatus.isNotEmpty()) Txt(hfStatus, 11, Dim)
        hfResults.forEach { r ->
            Card {
                Row(
                    Modifier.fillMaxWidth().clickable {
                        hfOpenRepo = if (hfOpenRepo == r.id) "" else r.id
                        if (hfOpenRepo.isNotEmpty()) {
                            hfFiles = emptyList()
                            appScope.launch {
                                try {
                                    hfFiles = withContext(Dispatchers.IO) {
                                        Hf.files(r.id, Prefs.str("hf_token", ""))
                                    }
                                } catch (e: Exception) {
                                    hfStatus = "error: " + (e.message ?: "network")
                                }
                            }
                        }
                    },
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Box(Modifier.weight(1f)) { Txt(r.id, 13, OffWhite) }
                    Txt("dl ${r.downloads}", 11, Dim)
                }
                if (hfOpenRepo == r.id) {
                    Spacer(Modifier.height(6.dp))
                    if (hfFiles.isEmpty()) Txt("loading files…", 11, Dim)
                    hfFiles.forEach { f ->
                        Row(Modifier.padding(vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.weight(1f)) {
                                Column {
                                    Txt(f.path, 12, OffWhite)
                                    Txt(fmtSize(f.size), 10, Dim)
                                }
                            }
                            Btn("GET") {
                                Downloads.start(ctx, r.id, f.path, f.size, Prefs.str("hf_token", ""))
                            }
                        }
                    }
                }
            }
        }
        if (tasks.isNotEmpty()) {
            Spacer(Modifier.height(10.dp))
            Txt("DOWNLOADS", 14, White, true)
            tasks.forEach { t -> DownloadRow(t) }
        }
    }
}

@Composable
fun DownloadRow(t: Downloads.Task) {
    val prog by t.progress.collectAsState()
    val speed by t.speed.collectAsState()
    val state by t.state.collectAsState()
    val total = if (t.total > 0) t.total else prog
    Card {
        Txt(t.name, 12, OffWhite)
        Spacer(Modifier.height(4.dp))
        LinearProgressIndicator(
            progress = { if (total > 0) (prog.toFloat() / total).coerceIn(0f, 1f) else 0f },
            modifier = Modifier.fillMaxWidth(),
            color = White,
            trackColor = Line,
        )
        Spacer(Modifier.height(4.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) {
                Txt("${fmtSize(prog)} / ${fmtSize(t.total)} · ${fmtSize(speed)}/s · $state", 10, Dim)
            }
            when (state) {
                "downloading" -> Btn("PAUSE") { Downloads.pause(t) }
                "paused" -> Btn("RESUME") { Downloads.resume(t, Prefs.str("hf_token", "")) }
            }
            Spacer(Modifier.width(6.dp))
            Btn("X") { Downloads.cancel(t) }
        }
    }
}

// ---- Вкладка CFG: все настройки по сворачиваемым секциям ----

@Composable
fun CfgScreen(ctx: Context, onImportGguf: () -> Unit) {
    Bus.rev
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(Look.pad())) {
        Txt("CONFIG", 16, White, true)
        Spacer(Modifier.height(6.dp))

        Section("MODEL") {
            val cur = Prefs.str("model_path", "")
            Txt(if (cur.isEmpty()) "no model selected" else cur, 11, Dim)
            Spacer(Modifier.height(6.dp))
            val models = File(ctx.filesDir, "models").listFiles()
                ?.filter { it.name.endsWith(".gguf") }?.sortedBy { it.name } ?: emptyList()
            models.forEach { f ->
                Row(
                    Modifier.fillMaxWidth()
                        .clickable { Prefs.setStr("model_path", f.absolutePath) }
                        .padding(vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Txt(if (cur == f.absolutePath) "* " else "  ", 12, White)
                    Box(Modifier.weight(1f)) { Txt(f.name, 12, OffWhite) }
                    Txt(fmtSize(f.length()), 10, Dim)
                }
            }
            Spacer(Modifier.height(6.dp))
            Btn("IMPORT .GGUF (SAF)") { onImportGguf() }
        }

        Section("INFERENCE") {
            SliderIntRow("n_ctx", "n_ctx", 4096, 512f, 32768f)
            SliderIntRow("n_threads", "n_threads", 4, 1f, 8f)
            IntRow("n_batch", "n_batch", 512, 1, 8192)
            IntRow("n_ubatch", "n_ubatch", 512, 1, 8192)
            IntRow("n_gpu_layers", "n_gpu_layers", 0, 0, 999)
            SwitchRow("flash_attn", "flash_attn", false)
            SwitchRow("mmap", "mmap", true)
            SwitchRow("mlock", "mlock", false)
            ChoiceRow("kv_cache", "kv_cache", "f16", listOf("f16", "q8_0", "q4_0"))
            Txt("free AAR 0.1.1: n_ctx/threads активны; gpu_layers>0 и batch/flash/mmap/mlock/kv — для Pro-моста", 10, Dim)
        }

        Section("SAMPLING") {
            SliderFltRow("temperature", "temperature", 0.8f, 0f, 2f)
            SliderFltRow("top_p", "top_p", 0.95f, 0f, 1f)
            IntRow("top_k", "top_k", 40, 0, 1000)
            SliderFltRow("min_p", "min_p", 0.05f, 0f, 1f)
            SliderFltRow("repeat_penalty", "repeat_penalty", 1.1f, 0.5f, 2f)
            SliderFltRow("presence_penalty", "presence_penalty", 0f, -2f, 2f)
            SliderFltRow("frequency_penalty", "frequency_penalty", 0f, -2f, 2f)
            IntRow("max_tokens", "max_tokens", 512, 1, 32768)
            IntRow("seed (-1 = random)", "seed", -1, -1, Int.MAX_VALUE)
            TextRow("stop sequences (separator ||)", "stop", "")
        }

        Section("SERVER") {
            IntRow("port", "port", 8080, 1, 65535)
            SwitchRow("bind 0.0.0.0 (LAN access)", "bind_lan", false)
            SwitchRow("cancel stale request", "cancel_old", true)
            SwitchRow("thermal guard", "thermal_guard", true)
            Spacer(Modifier.height(6.dp))
            Row {
                Btn("RESTART SERVER") { LlamaService.restart(ctx) }
                Spacer(Modifier.width(6.dp))
                Btn("STOP SERVER") { LlamaService.stop(ctx) }
            }
        }

        Section("SYSTEM PROMPT") {
            Row {
                Btn("DEFAULT") { Prefs.setStr("sys_prompt", D_SYS) }
                Spacer(Modifier.width(6.dp))
                Btn("CODER") { Prefs.setStr("sys_prompt", SYS_CODER) }
                Spacer(Modifier.width(6.dp))
                Btn("TERSE") { Prefs.setStr("sys_prompt", SYS_TERSE) }
            }
            Spacer(Modifier.height(6.dp))
            TextRow("custom system prompt", "sys_prompt", D_SYS, singleLine = false)
        }

        Section("INTERFACE") {
            ChoiceRow("background", "bg", "#000000", listOf("#000000", "#0A0A0A", "#121212"))
            SliderIntRow("border dp", "border", 1, 0f, 2f)
            SliderIntRow("corner dp", "corner", 4, 0f, 16f)
            ChoiceRow("font", "font", "mono", listOf("mono", "sans"))
            SliderIntRow("text scale %", "text_scale", 100, 85f, 130f)
            SwitchRow("compact paddings", "compact", false)
            SwitchRow("telemetry bar", "telemetry", true)
        }

        Section("WEB / NETWORK") {
            SwitchRow("allow external network in WebView", "allow_network", false)
            TextRow("HF token (gated repos)", "hf_token", "")
        }

        Spacer(Modifier.height(20.dp))
    }
}

// ---- Импорт файлов через системный SAF-пикер ----

fun importFile(ctx: Context, uri: Uri, kind: String) {
    appScope.launch {
        try {
            val name = withContext(Dispatchers.IO) {
                var n = "import_" + System.currentTimeMillis() + if (kind == "gguf") ".gguf" else ".html"
                ctx.contentResolver.query(uri, null, null, null, null)?.use { c ->
                    val i = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                    if (i >= 0 && c.moveToFirst()) n = c.getString(i)
                }
                val dir = File(ctx.filesDir, if (kind == "gguf") "models" else "html").apply { mkdirs() }
                val out = File(dir, n)
                ctx.contentResolver.openInputStream(uri)!!.use { inp ->
                    out.outputStream().use { inp.copyTo(it) }
                }
                if (kind == "gguf") Prefs.setStr("model_path", out.absolutePath)
                n
            }
            Bus.rev++
            Toast.makeText(ctx, "imported: $name", Toast.LENGTH_SHORT).show()
        } catch (e: Exception) {
            Toast.makeText(ctx, "import failed: " + (e.message ?: "io"), Toast.LENGTH_LONG).show()
        }
    }
}
''',
}


def main() -> None:
    root = Path(os.getcwd())
    for rel, raw in FILES.items():
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(textwrap.dedent(raw).lstrip("\n"), encoding="utf-8")
        print("created", rel)
    print("\nPocketLLama project ready: gradle assembleDebug --no-daemon (JDK 17, Gradle 8.9+)")


if __name__ == "__main__":
    main()