#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PocketLLama — генератор полного Android-проекта (Samsung Galaxy S25, arm64-v8a).

Запуск:  python3 setup.py   (в пустой папке)

Создаёт Kotlin + Jetpack Compose (Material 3) приложение com.local.pocketllama:
локальный llama.cpp-инференс через предсобранные libllama.so/libggml*.so
(app/src/main/jniLibs/arm64-v8a) и тонкий JNI-мост app/src/main/cpp/pocket_jni.cpp,
foreground-сервис, OpenAI-совместимый HTTP-сервер на 127.0.0.1:8080, песочницу html/fs,
изолированный системный WebView, загрузчик GGUF с Hugging Face и GitHub Actions workflow.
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
    // NDK/CMake нужны только для тонкого JNI-моста libpocket.so (pocket_jni.cpp).
    ndkVersion = "27.0.12077973"

    defaultConfig {
        applicationId = "com.local.pocketllama"
        minSdk = 28
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
        // Galaxy S25 — только arm64. Предсобранные llama.cpp-библиотеки тоже arm64-v8a.
        ndk { abiFilters += "arm64-v8a" }
        externalNativeBuild {
            cmake {
                // Мост статически линкует C++ runtime: вторая libc++_shared.so не нужна.
                arguments += "-DANDROID_STL=c++_static"
                cppFlags += "-std=c++17"
            }
        }
    }

    externalNativeBuild {
        cmake {
            path = file("src/main/cpp/CMakeLists.txt")
            version = "3.22.1"
        }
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
    packaging {
        // .so читаются прямо из APK (без распаковки): nativeLibraryDir указывает на них.
        jniLibs { useLegacyPackaging = false }
        resources.excludes += "/META-INF/{AL2.0,LGPL2.1}"
    }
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
    <!-- Только для Android 9 (minSdk 28): папка Download/PocketLLama без MediaStore. -->
    <uses-permission
        android:name="android.permission.WRITE_EXTERNAL_STORAGE"
        android:maxSdkVersion="28" />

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
            android:windowSoftInputMode="adjustResize"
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
<button onclick="dlDemo()">BLOB DOWNLOAD</button>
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
    body: JSON.stringify({ name: 'demo/note.txt', data: 'hello from sandbox ' + new Date().toISOString() })
  })
    .then(function () { return fetch('/fs/read?path=demo/note.txt'); })
    .then(function (r) { return r.json(); })
    .then(function (j) { return fetch('/fs/list?path=demo').then(function (r) { return r.json(); })
        .then(function (l) { log({ read: j, list: l }); }); })
    .catch(log);
}
function dlDemo() {
  var blob = new Blob(['hello from PocketLLama\n'], { type: 'text/plain' });
  var a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'pocket-demo.txt';
  document.body.appendChild(a);
  a.click();
  a.remove();
}
</script>
</body>
</html>
''',
    "README.md": r'''
# PocketLLama

Локальный LLM-сервер на Android (Galaxy S25, arm64-v8a): llama.cpp через предсобранные
`.so` и тонкий JNI-мост, OpenAI-совместимый API на 127.0.0.1:8080, HTML-песочница,
HF-загрузчик GGUF. Интерфейс: русский / английский (НАСТРОЙКИ -> ИНТЕРФЕЙС).

## Предсобранные библиотеки llama.cpp
Положите в `app/src/main/jniLibs/arm64-v8a/` сборку llama.cpp **той же версии**, что
указана в `app/src/main/cpp/CMakeLists.txt` (`LLAMA_CPP_TAG`, по умолчанию `v1.2.0`):
`libllama.so`, `libggml-base.so`, `libggml-cpu-*.so` (или `libggml.so`), а для
ускорителей — `libggml-opencl.so` и `libggml-hexagon.so` + `libggml-htp-v*.so`.
Сборка: CMake с `-DGGML_BACKEND_DL=ON -DBUILD_SHARED_LIBS=ON` (ускорители — `-DGGML_OPENCL=ON`,
`-DGGML_HEXAGON=ON` по документации соответствующих бэкендов), NDK 27, `-DANDROID_ABI=arm64-v8a`.
Мост (`libpocket.so`) собирается из исходников при каждой сборке APK; заголовки llama.cpp
CMake скачивает по тегу `LLAMA_CPP_TAG`.

## Сборка
- JDK 17, Android SDK (compileSdk 35), NDK 27.0.12077973, CMake 3.22.1:
  `gradle assembleDebug --no-daemon`
- или запушьте репозиторий на GitHub: workflow `.github/workflows/build.yml` соберёт APK
  и приложит его как artifact `PocketLLama-debug-apk`.

## Бэкенды
НАСТРОЙКИ -> ИНФЕРЕНС -> Бэкенд: `CPU`, `GPU (OpenCL)`, `NPU (Hexagon HTP0)`.
Если нужной библиотеки или устройства нет — автоматический откат на CPU; рядом
выводится фактически активный бэкенд. Перед загрузкой `.so` приложение выставляет
`LD_LIBRARY_PATH`, `ADSP_LIBRARY_PATH` и `GGML_BACKEND_PATH` = `applicationInfo.nativeLibraryDir`.

## Использование
1. Вкладка HF: найдите GGUF-модель (например Qwen2.5-0.5B-Instruct-GGUF), скачайте.
2. Вкладка НАСТРОЙКИ -> МОДЕЛЬ: выберите .gguf.
3. Вкладка ЧАТ: общайтесь. API: `POST http://127.0.0.1:8080/v1/chat/completions`
   (дополнительно `enable_thinking` и `thinking_budget`).
4. Вкладка HTML: открывайте локальные .html-скрипты в изолированном WebView;
   `EXT` открывает текущую страницу в системном браузере.
''',
    "app/src/main/cpp/CMakeLists.txt": r'''
cmake_minimum_required(VERSION 3.22.1)
project(pocket CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Тег llama.cpp, из которого собраны предсобранные .so и заголовки для моста.
# Версии должны совпадать: ABI libllama меняется между релизами.
set(LLAMA_CPP_TAG "v1.2.0" CACHE STRING "llama.cpp tag matching the prebuilt libs")

set(POCKET_LIBDIR "${CMAKE_CURRENT_SOURCE_DIR}/../jniLibs/${ANDROID_ABI}")
file(GLOB POCKET_CORE_LIBS
    "${POCKET_LIBDIR}/libllama.so"
    "${POCKET_LIBDIR}/libggml-base*.so"
    "${POCKET_LIBDIR}/libggml-cpu*.so"
    "${POCKET_LIBDIR}/libggml.so")
list(LENGTH POCKET_CORE_LIBS _pocket_n)
if(_pocket_n EQUAL 0)
    message(FATAL_ERROR "prebuilt llama.cpp libs not found in ${POCKET_LIBDIR}")
endif()

# Заголовки llama.cpp (llama.h, ggml.h, ggml-backend.h) — без сборки самого llama.cpp.
include(FetchContent)
FetchContent_Declare(llama
    URL https://github.com/ggml-org/llama.cpp/archive/refs/tags/${LLAMA_CPP_TAG}.tar.gz
    SOURCE_SUBDIR no-cmake)
FetchContent_MakeAvailable(llama)

add_library(pocket SHARED pocket_jni.cpp)
target_include_directories(pocket PRIVATE
    ${llama_SOURCE_DIR}/include
    ${llama_SOURCE_DIR}/ggml/include)
# Линкуем только ядро; libggml-opencl.so / libggml-hexagon.so загружаются
# ggml_backend_load_all* по запросу (иначе без NPU упало бы уже System.loadLibrary).
target_link_libraries(pocket ${POCKET_CORE_LIBS} log)
target_link_options(pocket PRIVATE
    "-Wl,--allow-shlib-undefined"
    "-Wl,-z,max-page-size=16384")
''',
    "app/src/main/cpp/pocket_jni.cpp": r'''
// Тонкий JNI-мост Kotlin <-> предсобранный llama.cpp (arm64-v8a, LLAMA_CPP_TAG из CMakeLists).
// Вся логика (шаблон промпта, теги мышления, лимит рассуждений, stop-последовательности)
// живёт в Kotlin; здесь только загрузка модели, токенизация, decode и сэмплер.
#pragma GCC diagnostic ignored "-Wdeprecated-declarations"

#include <jni.h>
#include <android/log.h>
#include <dlfcn.h>
#include <algorithm>
#include <string>
#include <vector>

#include "llama.h"
#include "ggml.h"
#include "ggml-backend.h"

#define LOGE(...) __android_log_print(ANDROID_LOG_ERROR, "PocketJNI", __VA_ARGS__)

namespace {

struct Pocket {
    llama_model *       model    = nullptr;
    llama_context *     ctx      = nullptr;
    const llama_vocab * vocab    = nullptr;
    llama_sampler *     smpl     = nullptr;
    std::string         backend;
    std::string         pending;   // незавершённый UTF-8 хвост последнего piece
    int32_t             n_batch = 512;
};

std::string g_error;
bool        g_loaded = false;

void set_error(const std::string & s) {
    g_error = s;
    LOGE("%s", s.c_str());
}

Pocket * P(jlong h) { return reinterpret_cast<Pocket *>(h); }

struct JStr {
    JNIEnv *     env;
    jstring      js;
    const char * c;
    jsize        len;
    JStr(JNIEnv * e, jstring s) : env(e), js(s), c(""), len(0) {
        if (s) {
            c   = e->GetStringUTFChars(s, nullptr);
            len = e->GetStringUTFLength(s);
        }
    }
    ~JStr() {
        if (js && c) env->ReleaseStringUTFChars(js, c);
    }
};

// Отдаёт только завершённые UTF-8 последовательности (pending + piece), хвост копит.
std::string push_utf8(Pocket * p, const std::string & piece) {
    std::string s = p->pending + piece;
    p->pending.clear();
    const size_t n = s.size();
    size_t cut = n;
    if (n > 0) {
        size_t i = n - 1;
        while (i > 0 && (static_cast<unsigned char>(s[i]) & 0xC0) == 0x80) {
            --i;
        }
        const unsigned char c = static_cast<unsigned char>(s[i]);
        size_t len = 1;
        if      ((c & 0xE0) == 0xC0) len = 2;
        else if ((c & 0xF0) == 0xE0) len = 3;
        else if ((c & 0xF8) == 0xF0) len = 4;
        if (i + len > n) cut = i;
    }
    p->pending = s.substr(cut);
    return s.substr(0, cut);
}

// Выбор устройства бэкенда: cpu | opencl | hexagon. nullptr = не найдено (Kotlin откатит на CPU).
ggml_backend_dev_t pick_device(const std::string & backend) {
    const size_t nd = ggml_backend_dev_count();
    if (backend == "opencl" || backend == "hexagon") {
        for (size_t i = 0; i < nd; ++i) {
            ggml_backend_dev_t d = ggml_backend_dev_get(i);
            std::string id = std::string(ggml_backend_dev_name(d)) + " " +
                             ggml_backend_dev_description(d);
            if (id.find(backend) != std::string::npos) {
                return d;
            }
        }
        if (backend == "opencl")  return ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_GPU);
        if (backend == "hexagon") return ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_ACCEL);
        return nullptr;
    }
    return ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_CPU);
}

std::string device_label(ggml_backend_dev_t d) {
    if (!d) return "";
    return std::string(ggml_backend_dev_name(d)) + " (" + ggml_backend_dev_description(d) + ")";
}

jstring to_jstring(JNIEnv * env, const std::string & s) {
    return env->NewStringUTF(s.c_str());
}

} // namespace

extern "C" {

// Регистрирует бэкенды из каталога с .so. Вызывается один раз после System.loadLibrary.
JNIEXPORT jboolean JNICALL
Java_com_local_pocketllama_NativeBridge_nativeInit(JNIEnv * env, jobject, jstring jdir) {
    JStr dir(env, jdir);
    if (!g_loaded) {
        g_loaded = true;
        typedef void (* load_from_path_fn)(const char *);
        void * sym = dlsym(RTLD_DEFAULT, "ggml_backend_load_all_from_path");
        if (sym) {
            reinterpret_cast<load_from_path_fn>(sym)(dir.c);   // llama.cpp >= v1.2.0
        } else {
            setenv("GGML_BACKEND_PATH", dir.c, 1);             // более старые сборки
            ggml_backend_load_all();
        }
    }
    if (!ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_CPU)) {
        set_error("CPU backend not registered: check libggml-cpu*.so / libggml*.so");
        return JNI_FALSE;
    }
    return JNI_TRUE;
}

// Список устройств "name|description|type" для отображения и проверки доступности.
JNIEXPORT jobjectArray JNICALL
Java_com_local_pocketllama_NativeBridge_nativeBackends(JNIEnv * env, jobject) {
    const size_t nd = ggml_backend_dev_count();
    jclass cls = env->FindClass("java/lang/String");
    jobjectArray arr = env->NewObjectArray((jsize) nd, cls, nullptr);
    for (size_t i = 0; i < nd; ++i) {
        ggml_backend_dev_t d = ggml_backend_dev_get(i);
        std::string row = std::string(ggml_backend_dev_name(d)) + "|" +
                          ggml_backend_dev_description(d) + "|" +
                          std::to_string((int) ggml_backend_dev_type(d));
        env->SetObjectArrayElement(arr, (jsize) i, to_jstring(env, row));
    }
    return arr;
}

JNIEXPORT jstring JNICALL
Java_com_local_pocketllama_NativeBridge_nativeError(JNIEnv * env, jobject) {
    return to_jstring(env, g_error);
}

// Загрузка модели и контекста. 0 = ошибка (текст в nativeError).
JNIEXPORT jlong JNICALL
Java_com_local_pocketllama_NativeBridge_nativeLoad(JNIEnv * env, jobject, jstring jpath,
                                                   jint n_ctx, jint n_threads,
                                                   jint n_batch, jint n_ubatch,
                                                   jstring jbackend, jboolean flash, jint kv) {
    JStr path(env, jpath);
    JStr backend(env, jbackend);
    const std::string want(backend.c);
    ggml_backend_dev_t dev = pick_device(want);
    if (!dev) {
        set_error("backend not available: " + want);
        return 0;
    }

    llama_model_params mp = llama_model_default_params();
    ggml_backend_dev_t devices[2] = { dev, nullptr };
    mp.devices      = devices;
    mp.n_gpu_layers = (want == "cpu") ? 0 : 999;   // ускоритель: все слои на устройстве

    llama_model * model = llama_model_load_from_file(path.c, mp);
    if (!model) {
        set_error("model load failed: " + std::string(path.c));
        return 0;
    }

    llama_context_params cp = llama_context_default_params();
    cp.n_ctx           = (uint32_t) n_ctx;
    cp.n_batch         = (uint32_t) n_batch;
    cp.n_ubatch        = (uint32_t) std::max(1, std::min(n_ubatch, n_batch));
    cp.n_threads       = n_threads;
    cp.n_threads_batch = n_threads;
    cp.flash_attn_type = flash ? LLAMA_FLASH_ATTN_TYPE_ENABLED : LLAMA_FLASH_ATTN_TYPE_DISABLED;
    switch (kv) {
        case 1:  cp.type_k = GGML_TYPE_Q8_0; cp.type_v = GGML_TYPE_Q8_0; break;
        case 2:  cp.type_k = GGML_TYPE_Q4_0; cp.type_v = GGML_TYPE_Q4_0; break;
        default: cp.type_k = GGML_TYPE_F16;  cp.type_v = GGML_TYPE_F16;  break;
    }

    llama_context * ctx = llama_init_from_model(model, cp);
    if (!ctx) {
        llama_model_free(model);
        set_error("context init failed (n_ctx too large for RAM?)");
        return 0;
    }

    Pocket * p = new Pocket();
    p->model   = model;
    p->ctx     = ctx;
    p->vocab   = llama_model_get_vocab(model);
    p->backend = device_label(dev);
    p->n_batch = n_batch;
    g_error.clear();
    return reinterpret_cast<jlong>(p);
}

JNIEXPORT void JNICALL
Java_com_local_pocketllama_NativeBridge_nativeFree(JNIEnv *, jobject, jlong h) {
    Pocket * p = P(h);
    if (!p) return;
    if (p->smpl)  llama_sampler_free(p->smpl);
    if (p->ctx)   llama_free(p->ctx);
    if (p->model) llama_model_free(p->model);
    delete p;
}

JNIEXPORT jstring JNICALL
Java_com_local_pocketllama_NativeBridge_nativeActiveBackend(JNIEnv * env, jobject, jlong h) {
    Pocket * p = P(h);
    return to_jstring(env, p ? p->backend : "");
}

// Jinja-шаблон чата из GGUF (для авто-выбора форматтера в Kotlin).
JNIEXPORT jstring JNICALL
Java_com_local_pocketllama_NativeBridge_nativeChatTemplate(JNIEnv * env, jobject, jlong h) {
    Pocket * p = P(h);
    if (!p || !p->model) return env->NewStringUTF("");
    const char * t = llama_model_chat_template(p->model, nullptr);
    return env->NewStringUTF(t ? t : "");
}

JNIEXPORT jint JNICALL
Java_com_local_pocketllama_NativeBridge_nativeNCtx(JNIEnv *, jobject, jlong h) {
    Pocket * p = P(h);
    return (p && p->ctx) ? (jint) llama_n_ctx(p->ctx) : 0;
}

JNIEXPORT jintArray JNICALL
Java_com_local_pocketllama_NativeBridge_nativeTokenize(JNIEnv * env, jobject, jlong h,
                                                       jstring jtext, jboolean add_special,
                                                       jboolean parse_special) {
    Pocket * p = P(h);
    jintArray empty = env->NewIntArray(0);
    if (!p || !p->vocab || !jtext) return empty;
    JStr text(env, jtext);
    const int32_t need = llama_tokenize(p->vocab, text.c, (int32_t) text.len, nullptr, 0,
                                        add_special, parse_special);
    if (need <= 0) return empty;
    std::vector<llama_token> toks((size_t) need);
    const int32_t n = llama_tokenize(p->vocab, text.c, (int32_t) text.len, toks.data(), need,
                                     add_special, parse_special);
    if (n <= 0) return empty;
    jintArray arr = env->NewIntArray(n);
    env->SetIntArrayRegion(arr, 0, n, reinterpret_cast<const jint *>(toks.data()));
    return arr;
}

// Текст одного токена (спецтокены печатаются как текст: <think, <|im_end|> и т.п.).
// token < 0 — сброс незавершённого UTF-8 хвоста.
JNIEXPORT jstring JNICALL
Java_com_local_pocketllama_NativeBridge_nativePiece(JNIEnv * env, jobject, jlong h, jint token) {
    Pocket * p = P(h);
    if (!p) return env->NewStringUTF("");
    if (token < 0) {
        std::string tail = p->pending;
        p->pending.clear();
        return to_jstring(env, tail);
    }
    std::string piece;
    char buf[256];
    const int32_t r = llama_token_to_piece(p->vocab, (llama_token) token, buf, sizeof(buf), 0, true);
    if (r < 0) {
        std::vector<char> big((size_t) (-r));
        const int32_t r2 = llama_token_to_piece(p->vocab, (llama_token) token, big.data(), -r, 0, true);
        piece.assign(big.data(), (size_t) std::max(0, r2));
    } else {
        piece.assign(buf, (size_t) r);
    }
    return to_jstring(env, push_utf8(p, piece));
}

JNIEXPORT jboolean JNICALL
Java_com_local_pocketllama_NativeBridge_nativeIsEog(JNIEnv *, jobject, jlong h, jint token) {
    Pocket * p = P(h);
    return (p && p->vocab && llama_vocab_is_eog(p->vocab, (llama_token) token)) ? JNI_TRUE : JNI_FALSE;
}

JNIEXPORT void JNICALL
Java_com_local_pocketllama_NativeBridge_nativeClear(JNIEnv *, jobject, jlong h) {
    Pocket * p = P(h);
    if (p && p->ctx) llama_memory_clear(llama_get_memory(p->ctx), true);
}

// Прогон токенов через модель (KV-кэш), батчами не больше n_batch.
JNIEXPORT jboolean JNICALL
Java_com_local_pocketllama_NativeBridge_nativeDecode(JNIEnv * env, jobject, jlong h, jintArray arr) {
    Pocket * p = P(h);
    if (!p || !p->ctx || !arr) return JNI_FALSE;
    const jsize n = env->GetArrayLength(arr);
    if (n == 0) return JNI_TRUE;
    jint * a = env->GetIntArrayElements(arr, nullptr);
    bool ok = true;
    for (jsize i = 0; i < n && ok; i += p->n_batch) {
        const int32_t k = (int32_t) std::min<jsize>(p->n_batch, n - i);
        const int32_t rc = llama_decode(p->ctx, llama_batch_get_one(a + i, k));
        if (rc != 0) {
            ok = false;
            set_error(rc == 1 ? "context full: no KV slot for batch"
                              : "decode failed, code " + std::to_string(rc));
        }
    }
    env->ReleaseIntArrayElements(arr, a, JNI_ABORT);
    return ok ? JNI_TRUE : JNI_FALSE;
}

// Цепочка сэмплеров: penalties -> top_k -> top_p -> min_p -> temp -> dist/greedy.
JNIEXPORT void JNICALL
Java_com_local_pocketllama_NativeBridge_nativeSamplerInit(JNIEnv *, jobject, jlong h,
                                                          jfloat temp, jfloat top_p, jint top_k,
                                                          jfloat min_p, jfloat repeat,
                                                          jfloat presence, jfloat frequency,
                                                          jint last_n, jint seed) {
    Pocket * p = P(h);
    if (!p) return;
    if (p->smpl) {
        llama_sampler_free(p->smpl);
        p->smpl = nullptr;
    }
    llama_sampler_chain_params cp = llama_sampler_chain_default_params();
    cp.no_perf = true;
    llama_sampler * ch = llama_sampler_chain_init(cp);
    const int32_t n_vocab = llama_vocab_n_tokens(p->vocab);
    if (repeat != 1.0f || presence != 0.0f || frequency != 0.0f) {
        llama_sampler_chain_add(ch, llama_sampler_init_penalties(n_vocab, last_n, repeat,
                                                                 frequency, presence));
    }
    if (top_k > 0)    llama_sampler_chain_add(ch, llama_sampler_init_top_k(top_k));
    if (top_p < 1.0f) llama_sampler_chain_add(ch, llama_sampler_init_top_p(top_p, 1));
    if (min_p > 0.0f) llama_sampler_chain_add(ch, llama_sampler_init_min_p(min_p, 1));
    llama_sampler_chain_add(ch, llama_sampler_init_temp(temp));
    llama_sampler_chain_add(ch, temp <= 0.0f ? llama_sampler_init_greedy()
                                             : llama_sampler_init_dist((uint32_t) seed));
    p->smpl = ch;
}

// Считывает следующий токен и передаёт его цепочке сэмплеров (penalties).
JNIEXPORT jint JNICALL
Java_com_local_pocketllama_NativeBridge_nativeSample(JNIEnv *, jobject, jlong h) {
    Pocket * p = P(h);
    if (!p || !p->ctx || !p->smpl) return -1;
    return (jint) llama_sampler_sample(p->smpl, p->ctx, -1);
}

// Промпт тоже должен попасть в penalties-окно сэмплера.
JNIEXPORT void JNICALL
Java_com_local_pocketllama_NativeBridge_nativeAccept(JNIEnv * env, jobject, jlong h, jintArray arr) {
    Pocket * p = P(h);
    if (!p || !p->smpl || !arr) return;
    const jsize n = env->GetArrayLength(arr);
    jint * a = env->GetIntArrayElements(arr, nullptr);
    for (jsize i = 0; i < n; ++i) {
        llama_sampler_accept(p->smpl, (llama_token) a[i]);
    }
    env->ReleaseIntArrayElements(arr, a, JNI_ABORT);
}

} // extern "C"
''',
    "app/src/main/java/com/local/pocketllama/Prefs.kt": r'''
package com.local.pocketllama

import android.content.Context
import android.content.SharedPreferences
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.setValue

// Системный промпт по умолчанию и пресеты для чата (обращены к модели — на английском).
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

// Локализация интерфейса RU / EN: ключ "lang" в Prefs (по умолчанию русский).
fun tr(ru: String, en: String): String = if (Prefs.str("lang", "ru") == "ru") ru else en
''',
    "app/src/main/java/com/local/pocketllama/LlamaEngine.kt": r'''
package com.local.pocketllama

import android.content.Context
import android.os.SystemClock
import android.system.Os
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.io.File
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.coroutines.coroutineContext

// Параметры генерации одного запроса.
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
    val enableThinking: Boolean,
    val thinkingBudget: Int,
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
            enableThinking = Prefs.bool("enable_thinking", true),
            thinkingBudget = Prefs.int("thinking_budget", 0),
        )
    }
}

/**
 * Тонкий JNI-мост к libpocket.so (app/src/main/cpp/pocket_jni.cpp).
 * Все extern-функции вызываются только из LlamaEngine под runMutex.
 */
object NativeBridge {
    @Volatile private var ready = false

    /**
     * Выставляет пути к нативным библиотекам и загружает мост.
     * LD_LIBRARY_PATH и ADSP_LIBRARY_PATH (Hexagon HTP) = nativeLibraryDir;
     * GGML_BACKEND_PATH — тот же каталог для ggml_backend_load_all().
     */
    fun prepare(ctx: Context): Boolean {
        if (ready) return true
        val dir = ctx.applicationInfo.nativeLibraryDir
        Os.setenv("LD_LIBRARY_PATH", dir, true)
        Os.setenv("ADSP_LIBRARY_PATH", dir, true)
        Os.setenv("GGML_BACKEND_PATH", dir, true)
        System.loadLibrary("pocket")
        ready = nativeInit(dir)
        return ready
    }

    external fun nativeInit(libDir: String): Boolean
    external fun nativeBackends(): Array<String>
    external fun nativeError(): String
    external fun nativeLoad(
        path: String, nCtx: Int, nThreads: Int, nBatch: Int, nUbatch: Int,
        backend: String, flash: Boolean, kv: Int,
    ): Long
    external fun nativeFree(h: Long)
    external fun nativeActiveBackend(h: Long): String
    external fun nativeChatTemplate(h: Long): String
    external fun nativeNCtx(h: Long): Int
    external fun nativeTokenize(h: Long, text: String, addSpecial: Boolean, parseSpecial: Boolean): IntArray
    external fun nativePiece(h: Long, token: Int): String
    external fun nativeIsEog(h: Long, token: Int): Boolean
    external fun nativeClear(h: Long)
    external fun nativeDecode(h: Long, tokens: IntArray): Boolean
    external fun nativeSamplerInit(
        h: Long, temp: Float, topP: Float, topK: Int, minP: Float, repeat: Float,
        presence: Float, frequency: Float, lastN: Int, seed: Int,
    )
    external fun nativeSample(h: Long): Int
    external fun nativeAccept(h: Long, tokens: IntArray)
}

// ---- Мышление: теги в стиле Qwen3 (закрывающий тег там без '>': "</think\n\n"). ----
private val THINK_OPEN = Regex("<think\\s*>")
private val THINK_CLOSE = Regex("</think\\s*>|</think\\s*\\n")
const val THINK_PREFILL = "<think\n\n</think\n\n"
const val THINK_FORCE_CLOSE = "\n</think\n\n"

/** Разделяет сырой ответ модели на (рассуждение, ответ). Незакрытый блок = ещё думает. */
fun splitThinking(raw: String): Pair<String, String> {
    val open = THINK_OPEN.find(raw)
    if (open == null) {
        val close = THINK_CLOSE.find(raw) ?: return "" to raw
        return "" to raw.removeRange(close.range)
    }
    val close = THINK_CLOSE.find(raw, open.range.last + 1)
    if (close == null) return raw.substring(open.range.last + 1) to ""
    return raw.substring(open.range.last + 1, close.range.first) to raw.substring(close.range.last + 1)
}

/**
 * Адаптер к предсобранному llama.cpp (CPU / GPU OpenCL / NPU Hexagon).
 *
 *  - бэкенд выбирается в CFG; если нет библиотеки или устройства — откат на CPU,
 *    фактически активный бэкенд публикуется в activeBackend;
 *  - отмена запроса — флаг stale: цикл генерации прерывается между токенами,
 *    новый запрос ждёт освобождения runMutex (модель не thread-safe);
 *  - мышление: при выключенном мышлении в ответ модели префиллится закрытый пустой
 *    блок THINK_PREFILL; при лимите N после N токенов рассуждения принудительно
 *    вставляется THINK_FORCE_CLOSE и генерация продолжается.
 */
object LlamaEngine {
    private const val PENALTY_LAST_N = 64

    private var handle = 0L
    private var loadedKey: String? = null
    private var lastError: String? = null
    private var nativeDir: String = ""
    private var detectedTemplate: String = ""
    @Volatile private var nativeReady = false
    @Volatile private var nativeProblem = "native bridge not loaded"
    @Volatile var activeBackend = "—"
    @Volatile var lastTps = 0f
    @Volatile var lastTokens = 0
    @Volatile var lastPromptTokens = 0
    private val stateLock = Any()
    private val runMutex = Mutex()
    @Volatile private var current: AtomicBoolean? = null
    @Volatile var thermalBlocked = false

    fun cancelCurrent() {
        synchronized(stateLock) { current?.set(true) }
    }

    /** Загрузка моста. Вызывается из MainActivity и LlamaService (главный поток). */
    fun init(ctx: Context) {
        if (nativeReady) return
        nativeDir = ctx.applicationInfo.nativeLibraryDir
        try {
            nativeReady = NativeBridge.prepare(ctx)
            if (!nativeReady) nativeProblem = NativeBridge.nativeError()
        } catch (e: Throwable) {
            nativeProblem = e.message ?: e.javaClass.simpleName
        }
    }

    /** Имена зарегистрированных устройств ggml (cpu / opencl / hexagon ...). */
    fun devices(): List<String> {
        if (!nativeReady) return emptyList()
        return try {
            NativeBridge.nativeBackends().map { it.substringBefore('|') }
        } catch (e: Throwable) {
            emptyList()
        }
    }

    fun backendLabel(b: String): String = when (b) {
        "opencl" -> "GPU (OpenCL)"
        "hexagon" -> "NPU (Hexagon HTP0)"
        else -> "CPU"
    }

    private fun hasDevice(name: String): Boolean = devices().any { it.contains(name, ignoreCase = true) }

    /** Требуемый бэкенд -> фактический с откатом на CPU (нет .so или устройства). */
    fun resolveBackend(): String {
        val want = Prefs.str("backend", "cpu")
        if (want == "cpu") return "cpu"
        val lib = if (want == "opencl") "libggml-opencl.so" else "libggml-hexagon.so"
        if (!File(nativeDir, lib).exists()) return "cpu"
        return if (hasDevice(want)) want else "cpu"
    }

    /** Строка для CFG: что выбрано, что доступно, что фактически активно. */
    fun backendInfo(): String {
        if (!nativeReady) return tr("нативный мост: ", "native bridge: ") + nativeProblem
        val opencl = File(nativeDir, "libggml-opencl.so").exists() && hasDevice("opencl")
        val hexagon = File(nativeDir, "libggml-hexagon.so").exists() && hasDevice("hexagon")
        val avail = mutableListOf(backendLabel("cpu"))
        if (opencl) avail.add(backendLabel("opencl"))
        if (hexagon) avail.add(backendLabel("hexagon"))
        val used = backendLabel(resolveBackend())
        return tr("доступно: ", "available: ") + avail.joinToString(", ") +
            "\n" + tr("активен: ", "active: ") + used + " · " + activeBackend
    }

    fun unload() {
        if (handle != 0L) {
            try { NativeBridge.nativeFree(handle) } catch (_: Throwable) {}
        }
        handle = 0L
        loadedKey = null
        activeBackend = "—"
        detectedTemplate = ""
    }

    fun modelName(): String {
        val p = Prefs.str("model_path", "")
        return if (p.isEmpty()) tr("нет модели", "no model") else File(p).name
    }

    // Загрузка/перезагрузка модели при смене пути, бэкенда или конфигурации.
    private fun ensureLoaded(p: GenParams): Boolean {
        val path = Prefs.str("model_path", "")
        if (path.isEmpty() || !File(path).exists()) {
            unload()
            lastError = null
            return false
        }
        val backend = resolveBackend()
        val nCtx = Prefs.int("n_ctx", 4096)
        val nThreads = Prefs.int("n_threads", 4)
        val nBatch = Prefs.int("n_batch", 512).coerceAtLeast(1)
        val nUbatch = Prefs.int("n_ubatch", 512).coerceAtLeast(1)
        val flash = Prefs.bool("flash_attn", false)
        val kv = listOf("f16", "q8_0", "q4_0").indexOf(Prefs.str("kv_cache", "f16")).coerceAtLeast(0)
        val key = "$path#$backend#$nCtx#$nThreads#$nBatch#$nUbatch#$flash#$kv"
        if (key == loadedKey && handle != 0L) return true
        unload()
        lastError = null
        var h = 0L
        try {
            h = NativeBridge.nativeLoad(path, nCtx, nThreads, nBatch, nUbatch, backend, flash, kv)
            if (h == 0L && backend != "cpu") {
                // Автоматический откат: ускоритель не инициализировался.
                h = NativeBridge.nativeLoad(path, nCtx, nThreads, nBatch, nUbatch, "cpu", flash, kv)
            }
        } catch (e: Throwable) {
            lastError = "load failed: " + (e.message ?: e.javaClass.simpleName)
        }
        if (h == 0L) {
            if (lastError == null) lastError = "load failed: " + NativeBridge.nativeError()
            return false
        }
        handle = h
        loadedKey = key
        activeBackend = NativeBridge.nativeActiveBackend(h).ifBlank { backendLabel(backend) }
        detectedTemplate = try { NativeBridge.nativeChatTemplate(h) } catch (e: Throwable) { "" }
        return true
    }

    /**
     * Генерация по готовому тексту промпта (см. buildPrompt). [onToken] получает
     * последовательные куски сырого текста (включая блок мышления).
     * Возвращает итоговый сырой текст (пустая строка = запрос отменён/устарел).
     */
    suspend fun generate(prompt: String, p: GenParams, onToken: (String) -> Unit): String {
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
            if (!nativeReady) return@withLock "[engine] " + nativeProblem
            if (!ensureLoaded(p)) {
                return@withLock "[engine] " + (lastError
                    ?: "no .gguf selected — download a model in HF tab or import one in CFG -> MODEL.")
            }
            val h = handle
            val budget = if (p.enableThinking && p.thinkingBudget > 0) p.thinkingBudget else 0
            val sb = StringBuilder()
            var n = 0
            var thinkTokens = 0
            var closed = false
            val t0 = SystemClock.elapsedRealtime()
            try {
                NativeBridge.nativeClear(h)
                NativeBridge.nativePiece(h, -1)
                val toks = NativeBridge.nativeTokenize(h, prompt, true, true)
                lastPromptTokens = toks.size
                if (toks.isEmpty()) return@withLock "[engine] empty prompt"
                if (!NativeBridge.nativeDecode(h, toks)) {
                    return@withLock "[engine] prompt ${toks.size} tok / n_ctx ${Prefs.int("n_ctx", 4096)}: " +
                        NativeBridge.nativeError()
                }
                NativeBridge.nativeSamplerInit(
                    h, p.temperature, p.topP, p.topK, p.minP, p.repeatPenalty,
                    p.presencePenalty, p.frequencyPenalty, PENALTY_LAST_N, p.seed,
                )
                NativeBridge.nativeAccept(h, toks)
                while (n < p.maxTokens && !stale.get()) {
                    coroutineContext.ensureActive()
                    val tok = NativeBridge.nativeSample(h)
                    if (tok < 0) break
                    if (NativeBridge.nativeIsEog(h, tok)) break
                    var piece = NativeBridge.nativePiece(h, tok)
                    if (!NativeBridge.nativeDecode(h, intArrayOf(tok))) break
                    n++
                    if (budget > 0 && !closed) {
                        val open = THINK_OPEN.find(sb)
                        val thinking = open != null && THINK_CLOSE.find(sb, open.range.last + 1) == null
                        if (thinking) {
                            thinkTokens++
                            if (thinkTokens >= budget) {
                                // Принудительно закрываем рассуждение и продолжаем генерацию.
                                val force = NativeBridge.nativeTokenize(h, THINK_FORCE_CLOSE, false, true)
                                if (!NativeBridge.nativeDecode(h, force)) break
                                piece += THINK_FORCE_CLOSE
                                closed = true
                            }
                        }
                    }
                    sb.append(piece)
                    onToken(piece)
                    val hit = p.stop.firstOrNull { sb.endsWith(it) }
                    if (hit != null) {
                        sb.setLength(sb.length - hit.length)
                        break
                    }
                }
                val tail = NativeBridge.nativePiece(h, -1)
                if (tail.isNotEmpty()) {
                    sb.append(tail)
                    onToken(tail)
                }
            } catch (e: Throwable) {
                if (n == 0) return@withLock "[engine] inference failed: " + (e.message ?: e.javaClass.simpleName)
            }
            val dt = (SystemClock.elapsedRealtime() - t0) / 1000f
            lastTps = if (dt > 0f) n / dt else 0f
            lastTokens = n
            if (stale.get()) "" else sb.toString()
        }
    }

    // ---- Шаблон промпта ----

    // auto | chatml | llama3 | mistral | raw; auto определяется по chat_template GGUF.
    private fun templateName(): String {
        val t = Prefs.str("chat_template", "auto")
        if (t != "auto") return t
        return when {
            detectedTemplate.contains("<|im_start|>") -> "chatml"
            detectedTemplate.contains("<|start_header_id|>") -> "llama3"
            detectedTemplate.contains("[INST]") -> "mistral"
            else -> "raw"
        }
    }

    private fun turn(t: String, role: String, content: String): String = when (t) {
        "llama3" -> "<|start_header_id|>$role<|end_header_id|>\n\n$content<|eot_id|>\n"
        "mistral" -> if (role == "assistant") " $content</s>" else "[INST] $content [/INST]"
        "raw" -> "${role.replaceFirstChar { it.uppercase() }}: $content\n\n"
        else -> "<|im_start|>$role\n$content<|im_end|>\n"
    }

    private fun assistantHeader(t: String): String = when (t) {
        "llama3" -> "<|start_header_id|>assistant<|end_header_id|>\n\n"
        "mistral" -> " "
        "raw" -> "Assistant: "
        else -> "<|im_start|>assistant\n"
    }

    /**
     * OpenAI messages -> текст промпта. Системные роли объединяются; история
     * сериализуется выбранным шаблоном; при выключенном мышлении ответ модели
     * начинается с закрытого пустого блока THINK_PREFILL.
     */
    fun buildPrompt(system: String, messages: List<Pair<String, String>>, p: GenParams): String {
        val t = templateName()
        val extraSys = messages.filter { it.first == "system" }.joinToString("\n") { it.second.trim() }
        val sys = listOf(system.trim(), extraSys).filter { it.isNotEmpty() }.joinToString("\n")
        val turns = messages.filter { it.first != "system" }
        val sb = StringBuilder()
        if (t == "mistral") {
            sb.append("<s>")
            var first = true
            for ((role, content) in turns) {
                val c = content.trim()
                if (role == "assistant") {
                    sb.append(turn(t, "assistant", c))
                    first = false
                } else {
                    val user = if (first && sys.isNotEmpty()) "$sys\n\n$c" else c
                    sb.append(turn(t, "user", user))
                    first = false
                }
            }
        } else {
            if (sys.isNotEmpty()) sb.append(turn(t, "system", sys))
            for ((role, content) in turns) {
                val r = if (role == "assistant") "assistant" else "user"
                sb.append(turn(t, r, content.trim()))
            }
        }
        sb.append(assistantHeader(t))
        if (!p.enableThinking) sb.append(THINK_PREFILL)
        return sb.toString()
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
 * уведомление с кнопкой СТОП. Термозащита через PowerManager.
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
        LlamaEngine.init(this)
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
                    Icon.createWithResource(this, R.drawable.ic_stat), tr("СТОП", "STOP"), stopPi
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
 *  - GET /v1/models, POST /v1/chat/completions (stream и non-stream,
 *    поля enable_thinking / thinking_budget);
 *  - статика из filesDir/html по /html/<имя>.html (same origin для скриптов);
 *  - файловая песочница /fs/list|read|write|delete|mkdir строго внутри
 *    filesDir/html c проверкой canonicalPath (запрет ../). Имя файла читается
 *    из path | name | file, содержимое — из content | data.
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
            method == "GET" && path == "/fs/list" -> fsList(fsPath(q), out)
            method == "GET" && path == "/fs/read" -> fsRead(fsPath(q), out)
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

    private fun chunkJson(id: String, created: Long, model: String, delta: JSONObject?, finish: Any?): JSONObject =
        JSONObject()
            .put("id", id).put("object", "chat.completion.chunk")
            .put("created", created).put("model", model)
            .put("choices", JSONArray().put(
                JSONObject().put("index", 0).put("delta", delta ?: JSONObject())
                    .put("finish_reason", finish ?: JSONObject.NULL)
            ))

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
            enableThinking = req.optBoolean("enable_thinking", d.enableThinking),
            thinkingBudget = req.optInt("thinking_budget", d.thinkingBudget).coerceIn(0, 2048),
        )
        val prompt = LlamaEngine.buildPrompt(system, pairs, p)
        val stream = req.optBoolean("stream", false)
        val id = "chatcmpl-" + UUID.randomUUID().toString().replace("-", "").take(24)
        val created = System.currentTimeMillis() / 1000
        val model = File(Prefs.str("model_path", "local.gguf")).name

        fun writeSse(text: String): Boolean = try {
            out.write(text.toByteArray(Charsets.UTF_8))
            out.flush()
            true
        } catch (e: Exception) {
            LlamaEngine.cancelCurrent()
            false
        }

        if (stream) {
            out.write(head(200, "text/event-stream", null).toByteArray(Charsets.UTF_8))
            out.flush()
            var alive = true
            val raw = StringBuilder()
            var sent = 0
            runBlocking {
                LlamaEngine.generate(prompt, p) { tok ->
                    if (alive) {
                        raw.append(tok)
                        // В поток уходит только видимая часть ответа (без блока мышления).
                        val visible = splitThinking(raw.toString()).second
                        if (visible.length > sent) {
                            val piece = visible.substring(sent)
                            sent = visible.length
                            alive = writeSse(
                                "data: " + chunkJson(
                                    id, created, model,
                                    JSONObject().put("content", piece), null,
                                ).toString() + "\n\n"
                            )
                        }
                    }
                }
            }
            if (alive) {
                writeSse("data: " + chunkJson(id, created, model, null, "stop").toString() + "\n\n")
                writeSse("data: [DONE]\n\n")
            }
        } else {
            var n = 0
            val text = runBlocking { LlamaEngine.generate(prompt, p) { n++ } }
            val (think, answer) = splitThinking(text)
            val completion = if (LlamaEngine.lastTokens > 0) LlamaEngine.lastTokens else n
            val message = JSONObject().put("role", "assistant")
                .put("content", answer.trim())
            if (think.isNotBlank()) message.put("reasoning_content", think.trim())
            val resp = JSONObject()
                .put("id", id).put("object", "chat.completion")
                .put("created", created).put("model", model)
                .put("choices", JSONArray().put(
                    JSONObject().put("index", 0)
                        .put("message", message)
                        .put("finish_reason", "stop")
                ))
                .put("usage", JSONObject()
                    .put("prompt_tokens", if (LlamaEngine.lastPromptTokens > 0) LlamaEngine.lastPromptTokens else prompt.length / 4)
                    .put("completion_tokens", completion)
                    .put("total_tokens", (if (LlamaEngine.lastPromptTokens > 0) LlamaEngine.lastPromptTokens else prompt.length / 4) + completion))
            send(out, 200, "application/json", resp.toString().toByteArray())
        }
        LlamaService.lastTps.value = LlamaEngine.lastTps
    }

    // ---- Песочница: canonicalPath обязан остаться внутри filesDir/html. ----

    private fun safe(rel: String): File? {
        val rootC = htmlRoot.canonicalFile
        val f = File(rootC, rel).canonicalFile
        return if (f.path == rootC.path || f.path.startsWith(rootC.path + File.separator)) f else null
    }

    // Имя файла из query: path | name | file.
    private fun fsPath(q: Map<String, String>): String =
        q["path"] ?: q["name"] ?: q["file"] ?: ""

    // Имя файла из JSON-тела: path | name | file; содержимое: content | data.
    private fun fsPath(o: JSONObject): String =
        listOf("path", "name", "file").firstNotNullOfOrNull { k ->
            o.optString(k, "").takeIf { it.isNotEmpty() }
        } ?: ""

    private fun fsContent(o: JSONObject): String {
        val c = o.opt("content")
        val v = c ?: o.opt("data")
        return if (v == null || v == JSONObject.NULL) "" else v.toString()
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
        val f = safe(fsPath(req)) ?: run { err(out, 403, "path outside sandbox"); return }
        try {
            f.parentFile?.mkdirs()
            f.writeText(fsContent(req))
        } catch (e: Exception) {
            err(out, 500, "write failed: " + (e.message ?: "io"))
            return
        }
        send(out, 200, "application/json",
            JSONObject().put("ok", true).put("path", fsPath(req)).put("bytes", f.length()).toString().toByteArray())
    }

    private fun fsDelete(body: String, out: BufferedOutputStream) {
        val req = try { JSONObject(body) } catch (e: Exception) { err(out, 400, "invalid JSON"); return }
        val f = safe(fsPath(req)) ?: run { err(out, 403, "path outside sandbox"); return }
        if (f.path == htmlRoot.canonicalFile.path) { err(out, 403, "cannot delete sandbox root"); return }
        val ok = f.deleteRecursively()
        send(out, 200, "application/json", JSONObject().put("ok", ok).toString().toByteArray())
    }

    private fun fsMkdir(body: String, out: BufferedOutputStream) {
        val req = try { JSONObject(body) } catch (e: Exception) { err(out, 400, "invalid JSON"); return }
        val f = safe(fsPath(req)) ?: run { err(out, 403, "path outside sandbox"); return }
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

    // Убирает завершённую/отменённую задачу из списка (.part при этом удаляется).
    fun remove(t: Task) {
        t.cancel = true
        t.part.delete()
        tasks.value = tasks.value - t
    }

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
                if (!t.part.renameTo(t.target)) throw RuntimeException("rename failed")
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

import android.Manifest
import android.content.ContentValues
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.provider.MediaStore
import android.util.Base64
import android.webkit.ConsoleMessage
import android.webkit.CookieManager
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.ActivityResultLauncher
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.displayCutoutPadding
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLDecoder

/**
 * Полноэкранный изолированный системный WebView для .html-скриптов (без вшитого Chromium,
 * Google-сервисов и телеметрии). Панель сверху: НАЗАД / ОБНОВИТЬ / КОНСОЛЬ /
 * ВО ВЕСЬ ЭКРАН / ВНЕШНИЙ (EXT — текущая страница в системном браузере).
 *
 * Совместимость: fetch к 127.0.0.1:<port> (same origin), localStorage, IndexedDB,
 * canvas, <input type=file> (onShowFileChooser), скачивание Blob/data:/http-файлов
 * в Download/PocketLLama (@JavascriptInterface Pocket + setDownloadListener),
 * сбор console.* и ошибок JS в панель КОНСОЛЬ.
 */
class WebViewActivity : ComponentActivity() {

    private lateinit var web: WebView
    private val logs = mutableStateListOf<String>()
    private var allowNetwork = false
    private var full by mutableStateOf(false)
    private var consoleOpen by mutableStateOf(false)
    private var pageUrl: String = ""
    private var fileCb: ValueCallback<Array<Uri>>? = null
    private var pendingSave: Triple<String, String, ByteArray>? = null
    private val chunks = HashMap<String, Chunks>()
    private lateinit var chooser: ActivityResultLauncher<Intent>

    private class Chunks(val name: String, val mime: String, total: Int) {
        val parts = arrayOfNulls<ByteArray>(total)
        var got = 0
    }

    private fun isLocal(url: String): Boolean {
        val host = try { Uri.parse(url).host ?: "" } catch (e: Exception) { "" }
        return host == "127.0.0.1" || host == "localhost" || host == "::1" || host == "[::1]"
    }

    @Suppress("DEPRECATION")
    private fun configure(s: WebSettings) {
        s.javaScriptEnabled = true
        s.domStorageEnabled = true            // localStorage
        s.databaseEnabled = true              // IndexedDB
        s.safeBrowsingEnabled = false
        s.allowContentAccess = false
        s.allowFileAccess = false
        s.saveFormData = false
        s.cacheMode = WebSettings.LOAD_NO_CACHE
        s.setGeolocationEnabled(false)
        s.mediaPlaybackRequiresUserGesture = true
        s.javaScriptCanOpenWindowsAutomatically = false
    }

    @android.annotation.SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        Prefs.init(this)
        allowNetwork = intent.getBooleanExtra("allow_network", false)
        val url = intent.getStringExtra("url")
            ?: "http://127.0.0.1:${Prefs.int("port", 8080)}/html/demo.html"
        pageUrl = url

        web = WebView(this)
        configure(web.settings)
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false)
        web.setBackgroundColor(android.graphics.Color.BLACK)

        chooser = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
            val cb = fileCb
            fileCb = null
            cb?.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(r.resultCode, r.data))
        }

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

            override fun onPageStarted(view: WebView, url: String?, favicon: android.graphics.Bitmap?) {
                pageUrl = url ?: ""
            }

            override fun onPageFinished(view: WebView, url: String?) {
                pageUrl = url ?: ""
                view.evaluateJavascript(HOOK_JS, null)
            }

            override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                addLog("[error] " + error.description + " " + request.url)
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onConsoleMessage(m: ConsoleMessage): Boolean {
                addLog("[" + m.messageLevel() + "] " + m.message() + " @" + m.sourceId() + ":" + m.lineNumber())
                return true
            }

            override fun onShowFileChooser(
                view: WebView, cb: ValueCallback<Array<Uri>>, params: FileChooserParams,
            ): Boolean {
                fileCb?.onReceiveValue(null)
                fileCb = cb
                try {
                    chooser.launch(params.createIntent())
                } catch (e: Exception) {
                    fileCb = null
                    cb.onReceiveValue(null)
                }
                return true
            }
        }
        // <a download href="blob:|data:|http:..."> -> Download/PocketLLama.
        web.setDownloadListener { u, _, disposition, mime, _ -> startDownload(u, disposition, mime) }
        web.addJavascriptInterface(PocketBridge(), "Pocket")

        setContent { Runner() }
        web.loadUrl(url)
    }

    @Composable
    private fun Runner() {
        // Системные бары + вырез камеры: контент не заходит под них, кроме режима ВО ВЕСЬ ЭКРАН.
        val bars = if (full) Modifier
        else Modifier.statusBarsPadding().displayCutoutPadding().navigationBarsPadding().imePadding()
        Box(Modifier.fillMaxSize().background(Color.Black).then(bars)) {
            AndroidView(factory = { web }, modifier = Modifier.fillMaxSize())
            if (consoleOpen) {
                Box(Modifier.fillMaxSize().background(Color(0xCC000000.toInt())).padding(12.dp)) {
                    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
                        Txt(tr("КОНСОЛЬ", "CONSOLE"), 12, Dim, true)
                        Spacer(Modifier.height(6.dp))
                        if (logs.isEmpty()) Txt(tr("пусто", "empty"), 11, Dim)
                        logs.forEach { Txt(it, 11, OffWhite) }
                    }
                }
            }
            Row(
                Modifier
                    .align(Alignment.TopEnd)
                    .background(Color(0xAA000000.toInt()))
                    .padding(4.dp)
                    .horizontalScroll(rememberScrollState()),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Btn(tr("НАЗАД", "BACK")) { if (web.canGoBack()) web.goBack() else finish() }
                Spacer(Modifier.width(4.dp))
                Btn(tr("ОБНОВИТЬ", "RELOAD")) { web.reload() }
                Spacer(Modifier.width(4.dp))
                Btn(tr("КОНСОЛЬ", "CONSOLE")) { consoleOpen = !consoleOpen }
                Spacer(Modifier.width(4.dp))
                Btn(tr("ВО ВЕСЬ ЭКРАН", "FULLSCREEN")) { toggleFull() }
                Spacer(Modifier.width(4.dp))
                Btn("EXT") { openExternal() }
            }
        }
    }

    // Полный экран: бары скрываются, свайп показывает их временно.
    private fun toggleFull() {
        full = !full
        val c = WindowInsetsControllerCompat(window, window.decorView)
        if (full) {
            c.hide(WindowInsetsCompat.Type.systemBars())
            c.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
        } else {
            c.show(WindowInsetsCompat.Type.systemBars())
        }
    }

    // Текущая страница в системном браузере (127.0.0.1 доступен с самого устройства).
    private fun openExternal() {
        val url = web.url ?: pageUrl
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        } catch (e: Exception) {
            toast(tr("нет браузера", "no browser"))
        }
    }

    private fun addLog(line: String) {
        if (logs.size > 500) logs.removeAt(0)
        logs.add(line)
    }

    private fun toast(msg: String) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }

    // ---- Скачивание файлов ----

    private fun startDownload(url: String, disposition: String, mime: String) {
        val name = URLUtil.guessFileName(url, disposition, mime)
        when {
            url.startsWith("data:") -> {
                val (dmime, bytes) = decodeDataUrl(url)
                saveToDownloads(name, dmime.ifBlank { mime }, bytes)
            }
            url.startsWith("blob:") -> web.evaluateJavascript(blobScript(url, name, mime), null)
            else -> appScope.launch {
                try {
                    val bytes = withContext(Dispatchers.IO) {
                        val c = URL(url).openConnection() as HttpURLConnection
                        c.connectTimeout = 20000
                        c.readTimeout = 60000
                        try {
                            if (c.responseCode !in 200..299) throw RuntimeException("HTTP " + c.responseCode)
                            c.inputStream.use { it.readBytes() }
                        } finally {
                            c.disconnect()
                        }
                    }
                    saveToDownloads(name, mime, bytes)
                } catch (e: Exception) {
                    toast(tr("загрузка не удалась: ", "download failed: ") + (e.message ?: "io"))
                }
            }
        }
    }

    // Blob недоступен нативно: страница читает его fetch-ем и передаёт base64-куски в Pocket.saveChunk.
    private fun blobScript(url: String, name: String, mime: String): String {
        val u = JSONObject.quote(url)
        val n = JSONObject.quote(name)
        val m = JSONObject.quote(mime)
        return "(function(){" +
            "var id='b'+Date.now()+Math.random().toString(16).slice(2);" +
            "fetch(" + u + ").then(function(r){return r.arrayBuffer();}).then(function(buf){" +
            "var bytes=new Uint8Array(buf),CH=3*65536,total=Math.ceil(bytes.length/CH);" +
            "if(total===0){Pocket.saveChunk(id," + n + "," + m + ",0,1,'');return;}" +
            "for(var i=0;i<total;i++){" +
            "var part=bytes.subarray(i*CH,Math.min((i+1)*CH,bytes.length)),bin='';" +
            "for(var j=0;j<part.length;j+=32768){" +
            "bin+=String.fromCharCode.apply(null,part.subarray(j,Math.min(j+32768,part.length)));}" +
            "Pocket.saveChunk(id," + n + "," + m + ",i,total,btoa(bin));}" +
            "}).catch(function(e){Pocket.saveError(id,String(e));});" +
            "})();"
    }

    private fun decodeDataUrl(url: String): Pair<String, ByteArray> {
        val comma = url.indexOf(',')
        val head = if (comma > 0) url.substring(5, comma) else ""
        val data = if (comma > 0) url.substring(comma + 1) else ""
        val parts = head.split(';')
        val mime = parts.firstOrNull()?.takeIf { it.contains('/') } ?: ""
        return if (parts.contains("base64")) {
            mime to Base64.decode(data, Base64.DEFAULT)
        } else {
            mime to URLDecoder.decode(data, "UTF-8").toByteArray(Charsets.UTF_8)
        }
    }

    private fun saveToDownloads(name: String, mime: String, bytes: ByteArray) {
        try {
            val clean = name.replace(Regex("[/\\\\:*?\"<>|\\p{Cntrl}]"), "_").ifBlank { "download.bin" }
            val type = mime.ifBlank { "application/octet-stream" }
            if (Build.VERSION.SDK_INT >= 29) {
                val cv = ContentValues().apply {
                    put(MediaStore.MediaColumns.DISPLAY_NAME, clean)
                    put(MediaStore.MediaColumns.MIME_TYPE, type)
                    put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/PocketLLama")
                }
                val uri = contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv)
                    ?: throw RuntimeException("MediaStore insert")
                contentResolver.openOutputStream(uri)?.use { it.write(bytes) }
                    ?: throw RuntimeException("openOutputStream")
            } else {
                if (checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED) {
                    pendingSave = Triple(clean, type, bytes)
                    requestPermissions(arrayOf(Manifest.permission.WRITE_EXTERNAL_STORAGE), 7)
                    return
                }
                val dir = File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "PocketLLama")
                dir.mkdirs()
                File(dir, clean).writeBytes(bytes)
            }
            toast(tr("сохранено: Download/PocketLLama/", "saved: Download/PocketLLama/") + clean)
        } catch (e: Exception) {
            toast(tr("не удалось сохранить: ", "save failed: ") + (e.message ?: "io"))
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 7 && grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) {
            pendingSave?.let { (n, m, b) -> saveToDownloads(n, m, b) }
        }
        pendingSave = null
    }

    // JS-мост страницы: приём кусков Blob, ошибок, сообщений console.
    private inner class PocketBridge {
        @android.webkit.JavascriptInterface
        fun saveChunk(id: String, name: String, mime: String, idx: Int, total: Int, b64: String) {
            if (!isLocal(pageUrl)) return
            var ready: Chunks? = null
            synchronized(chunks) {
                val c = chunks.getOrPut(id) { Chunks(name, mime, total.coerceAtLeast(1)) }
                if (idx in c.parts.indices) {
                    c.parts[idx] = Base64.decode(b64, Base64.DEFAULT)
                    c.got++
                    if (c.got >= c.parts.size) {
                        chunks.remove(id)
                        ready = c
                    }
                }
            }
            ready?.let { c ->
                val out = ByteArrayOutputStream()
                c.parts.forEach { out.write(it!!) }
                val bytes = out.toByteArray()
                runOnUiThread { saveToDownloads(c.name, c.mime, bytes) }
            }
        }

        @android.webkit.JavascriptInterface
        fun saveError(id: String, message: String) {
            synchronized(chunks) { chunks.remove(id) }
            runOnUiThread { toast(tr("загрузка не удалась: ", "download failed: ") + message) }
        }

        @android.webkit.JavascriptInterface
        fun log(level: String, message: String) {
            runOnUiThread { addLog("[" + level + "] " + message) }
        }
    }

    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack() else super.onBackPressed()
    }

    override fun onDestroy() {
        fileCb?.onReceiveValue(null)
        fileCb = null
        (web.parent as? android.view.ViewGroup)?.removeView(web)
        web.destroy()
        super.onDestroy()
    }

    private companion object {
        // Ошибки JS и неотловленные rejection -> Pocket.log -> панель КОНСОЛЬ.
        const val HOOK_JS = "(function(){" +
            "if(window.__pocketHook)return;window.__pocketHook=1;" +
            "window.addEventListener(\"error\",function(e){" +
            "try{Pocket.log(\"error\",(e.message||\"error\")+\" @\"+(e.filename||\"\")+\":\"+(e.lineno||0));}catch(_){}});" +
            "window.addEventListener(\"unhandledrejection\",function(e){" +
            "try{Pocket.log(\"error\",\"unhandled rejection: \"+String(e.reason));}catch(_){}});" +
            "})();"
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

data class Msg(val role: String, val text: String, val tps: Float = 0f, val think: String = "")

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
        LlamaEngine.init(this)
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
private fun sliderColors() = SliderDefaults.colors(
    thumbColor = White, activeTrackColor = OffWhite, inactiveTrackColor = Line,
)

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
            colors = sliderColors(),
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
            colors = sliderColors(),
        )
    }
}

// Целочисленный ползунок с фиксированным шагом (например, лимит токенов рассуждений: 0..2048, шаг 64).
@Composable
fun SliderStepIntRow(label: String, key: String, def: Int, min: Int, max: Int, step: Int) {
    val v = Prefs.int(key, def).coerceIn(min, max)
    Column(Modifier.padding(vertical = 2.dp)) {
        Row {
            Box(Modifier.weight(1f)) { Txt(label, 12, Dim) }
            Txt(if (v == min && min == 0) tr("нет", "none") else v.toString(), 12, White)
        }
        Slider(
            value = v.toFloat(),
            onValueChange = { Prefs.setInt(key, ((it / step).roundToInt() * step).coerceIn(min, max)) },
            valueRange = min.toFloat()..max.toFloat(),
            steps = ((max - min) / step - 1).coerceAtLeast(0),
            colors = sliderColors(),
        )
    }
}

@Composable
fun ChoiceRow(label: String, key: String, def: String, options: List<String>, labels: List<String> = options) {
    Column(Modifier.padding(vertical = 4.dp)) {
        Txt(label, 12, Dim)
        Spacer(Modifier.height(4.dp))
        Row {
            options.forEachIndexed { i, o ->
                val sel = Prefs.str(key, def) == o
                Box(
                    Modifier
                        .padding(end = 6.dp)
                        .border(if (sel) 1.dp else Look.border(), if (sel) White else Line,
                            RoundedCornerShape(Look.corner()))
                        .clickable { Prefs.setStr(key, o) }
                        .padding(horizontal = 10.dp, vertical = 6.dp)
                ) { Txt(labels[i], 11, if (sel) White else Dim) }
            }
        }
    }
}

// ---- Каркас приложения: 4 вкладки HTML / ЧАТ / HF / НАСТРОЙКИ ----

@Composable
fun App() {
    Bus.rev
    val ctx = LocalContext.current
    var tab by remember { mutableIntStateOf(1) }
    var importKind by remember { mutableStateOf("html") }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) importFile(ctx, uri, importKind)
    }
    val tabs = listOf("HTML", tr("ЧАТ", "CHAT"), "HF", tr("НАСТРОЙКИ", "CFG"))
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
                    tabs.forEachIndexed { i, t ->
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
            ram = "RAM ${used}M / ${mi.availMem / 1048576}M"
            delay(2000)
        }
    }
    Row(Modifier.fillMaxWidth().background(Carbon).padding(horizontal = Look.pad(), vertical = 6.dp)) {
        Txt("$ram · ${"%.1f".format(tps)} tok/s · ${LlamaEngine.activeBackend} · $srv", 11, Dim)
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
            Box(Modifier.weight(1f)) { Txt(tr("ПЕСОЧНИЦА HTML", "HTML SANDBOX"), 16, White, true) }
            Btn(tr("ИМПОРТ", "IMPORT")) { onImport() }
        }
        Spacer(Modifier.height(6.dp))
        Txt("origin: http://127.0.0.1:${Prefs.int("port", 8080)}/html/", 11, Dim)
        Spacer(Modifier.height(10.dp))
        if (files.isEmpty()) Txt(tr("нет .html-файлов — нажмите ИМПОРТ", "no .html files — IMPORT one"), 13, Dim)
        files.forEach { f ->
            Card {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.weight(1f)) { Txt(f.name, 13, OffWhite) }
                    Btn(tr("ОТКРЫТЬ", "OPEN")) { openHtml(ctx, f.name) }
                    Spacer(Modifier.width(6.dp))
                    Btn(tr("УДАЛИТЬ", "DEL")) { f.delete(); Bus.rev++ }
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

// ---- Вкладка ЧАТ ----

// Компактная сворачиваемая строка [МЫСЛИ] над ответом; пустые блокы не показываются.
@Composable
fun ThinkingRow(think: String) {
    if (think.isBlank()) return
    var open by remember(think) { mutableStateOf(false) }
    Column(Modifier.fillMaxWidth().padding(bottom = 4.dp)) {
        Txt(
            (if (open) "[-] " else "[+] ") + tr("МЫСЛИ", "THOUGHTS"),
            11, Dim, true,
        )
        if (open) {
            Spacer(Modifier.height(3.dp))
            Txt(think.trim(), 11, Dim)
        }
    }
}

@Composable
fun ChatScreen(ctx: Context) {
    val listState = rememberLazyListState()
    LaunchedEffect(chatMessages.size, chatStream) {
        val n = chatMessages.size + (if (chatBusy) 1 else 0)
        if (n > 0) listState.scrollToItem(n - 1)
    }
    val thinking = Prefs.bool("enable_thinking", true)
    Column(Modifier.fillMaxSize().padding(Look.pad())) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) { Txt(tr("ЧАТ", "CHAT"), 16, White, true) }
            Btn(
                if (thinking) tr("МЫШЛЕНИЕ: ВКЛ", "THINKING: ON")
                else tr("МЫШЛЕНИЕ: ВЫКЛ", "THINKING: OFF")
            ) { Prefs.setBool("enable_thinking", !thinking) }
            Spacer(Modifier.width(6.dp))
            Btn(tr("ОЧИСТИТЬ", "CLEAR")) { chatMessages.clear(); chatStream = "" }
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
                    ThinkingRow(m.think)
                    Txt(m.text, 14, OffWhite)
                    if (m.role == "assistant" && m.tps > 0f) {
                        Txt("%.1f tok/s · ".format(m.tps) + tr("нажмите, чтобы скопировать", "tap to copy"), 10, Dim)
                    }
                }
            }
            if (chatBusy) {
                item {
                    val (sThink, sText) = splitThinking(chatStream)
                    Column(
                        Modifier
                            .fillMaxWidth()
                            .padding(vertical = 4.dp)
                            .background(Carbon, RoundedCornerShape(Look.corner()))
                            .border(Look.border(), Line, RoundedCornerShape(Look.corner()))
                            .padding(Look.pad())
                    ) {
                        Txt("ASSISTANT", 10, Dim, true)
                        Spacer(Modifier.height(3.dp))
                        ThinkingRow(sThink)
                        Txt(if (sText.isEmpty() && sThink.isBlank()) "…" else sText, 14, OffWhite)
                    }
                }
            }
        }
        Spacer(Modifier.height(6.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Field(chatInput, { chatInput = it }, Modifier.weight(1f))
            Spacer(Modifier.width(6.dp))
            if (chatBusy) {
                Btn(tr("СТОП", "STOP")) { LlamaEngine.cancelCurrent() }
            } else {
                Btn(tr("ОТПРАВИТЬ", "SEND")) {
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
        val raw = StringBuilder()
        val t0 = SystemClock.elapsedRealtime()
        withContext(Dispatchers.IO) {
            val p = GenParams.fromPrefs()
            val hist = chatMessages.toList().map { it.role to it.text }
            val prompt = LlamaEngine.buildPrompt(Prefs.str("sys_prompt", D_SYS), hist, p)
            LlamaEngine.generate(prompt, p) { tok ->
                raw.append(tok)
                chatStream = raw.toString()
            }
        }
        val dt = (SystemClock.elapsedRealtime() - t0) / 1000f
        val tps = if (LlamaEngine.lastTps > 0f) LlamaEngine.lastTps
        else if (dt > 0f) raw.length / 4f / dt else 0f
        LlamaService.lastTps.value = tps
        val (think, answer) = splitThinking(raw.toString())
        val text = answer.trim().ifEmpty { if (raw.isEmpty()) tr("[отменено]", "[cancelled]") else "" }
        chatMessages.add(Msg("assistant", text, tps, think))
        chatStream = ""
        chatBusy = false
    }
}

fun copy(ctx: Context, text: String) {
    val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
    cm.setPrimaryClip(ClipData.newPlainText("PocketLLama", text))
    Toast.makeText(ctx, tr("скопировано", "copied"), Toast.LENGTH_SHORT).show()
}

// ---- Вкладка HF ----

fun fmtSize(b: Long): String = when {
    b >= 1073741824L -> "%.2f GB".format(b / 1073741824.0)
    b >= 1048576L -> "%.1f MB".format(b / 1048576.0)
    b >= 1024L -> "%.0f KB".format(b / 1024.0)
    else -> "$b B"
}

fun fmtMB(b: Long): String = "%.1f МБ".format(b / 1048576.0)

fun fmtSpeed(bps: Long): String =
    if (bps >= 1048576L) "%.1f МБ/с".format(bps / 1048576.0)
    else "%.0f КБ/с".format(bps / 1024.0)

fun stateLabel(state: String): String = when {
    state == "queued" -> tr("в очереди", "queued")
    state == "downloading" -> tr("скачивается", "downloading")
    state == "paused" -> tr("пауза", "paused")
    state == "done" -> tr("готово", "done")
    state == "canceled" -> tr("отменено", "canceled")
    state.startsWith("error") -> tr("ошибка", "error") + state.removePrefix("error")
    else -> state
}

// Монохромная линия загрузки: белый прогресс на тёмно-сером, %, МБ / всего, скорость, пауза/отмена.
@Composable
fun DownloadProgress(t: Downloads.Task) {
    val prog by t.progress.collectAsState()
    val speed by t.speed.collectAsState()
    val state by t.state.collectAsState()
    val total = t.total
    val pct = if (total > 0) (prog * 100.0 / total).toInt().coerceIn(0, 100) else 0
    val frac = if (total > 0) (prog.toFloat() / total).coerceIn(0f, 1f) else 0f
    Column(Modifier.fillMaxWidth().padding(top = 4.dp)) {
        LinearProgressIndicator(
            progress = { frac },
            modifier = Modifier.fillMaxWidth().height(4.dp),
            color = White,
            trackColor = Line,
        )
        Spacer(Modifier.height(4.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) {
                Txt(
                    "$pct% · ${fmtMB(prog)} / " + (if (total > 0) fmtMB(total) else "?") +
                        " · " + fmtSpeed(speed) + " · " + stateLabel(state),
                    10, Dim,
                )
            }
            when (state) {
                "downloading" -> Btn(tr("ПАУЗА", "PAUSE")) { Downloads.pause(t) }
                "paused" -> Btn(tr("ПРОДОЛЖИТЬ", "RESUME")) { Downloads.resume(t, Prefs.str("hf_token", "")) }
            }
            if (state != "downloading") {
                Spacer(Modifier.width(6.dp))
                Btn("X") { Downloads.remove(t) }
            }
        }
    }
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
            Btn(tr("ПОИСК", "SEARCH")) {
                hfStatus = tr("поиск…", "searching…")
                appScope.launch {
                    try {
                        val r = withContext(Dispatchers.IO) {
                            Hf.search(hfQuery, Prefs.str("hf_token", ""))
                        }
                        hfResults = r
                        hfStatus = "${r.size} " + tr("репозиториев", "repos")
                    } catch (e: Exception) {
                        hfStatus = tr("ошибка: ", "error: ") + (e.message ?: "network")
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
                                    hfStatus = tr("ошибка: ", "error: ") + (e.message ?: "network")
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
                    if (hfFiles.isEmpty()) Txt(tr("загрузка списка файлов…", "loading files…"), 11, Dim)
                    hfFiles.forEach { f ->
                        val task = tasks.firstOrNull { it.repo == r.id && it.path == f.path }
                        Column(Modifier.padding(vertical = 3.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Box(Modifier.weight(1f)) {
                                    Column {
                                        Txt(f.path, 12, OffWhite)
                                        Txt(fmtSize(f.size), 10, Dim)
                                    }
                                }
                                when (task?.state?.value) {
                                    "downloading" -> Btn(tr("ПАУЗА", "PAUSE")) { Downloads.pause(task!!) }
                                    "paused" -> Btn(tr("ПРОДОЛЖИТЬ", "RESUME")) {
                                        Downloads.resume(task!!, Prefs.str("hf_token", ""))
                                    }
                                    "done" -> Btn(tr("ГОТОВО", "DONE")) { Bus.rev++ }
                                    else -> Btn(tr("СКАЧАТЬ", "GET")) {
                                        Downloads.start(ctx, r.id, f.path, f.size, Prefs.str("hf_token", ""))
                                    }
                                }
                            }
                            // Линия загрузки прямо на карточке .gguf.
                            if (task != null && task.state.value != "done") DownloadProgress(task)
                        }
                    }
                }
            }
        }
        if (tasks.isNotEmpty()) {
            Spacer(Modifier.height(10.dp))
            Txt(tr("ЗАГРУЗКИ", "DOWNLOADS"), 14, White, true)
            tasks.forEach { t ->
                Card {
                    Txt(t.name, 12, OffWhite)
                    Spacer(Modifier.height(4.dp))
                    DownloadProgress(t)
                }
            }
        }
    }
}

// ---- Вкладка НАСТРОЙКИ: секции ----

@Composable
fun CfgScreen(ctx: Context, onImportGguf: () -> Unit) {
    Bus.rev
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(Look.pad())) {
        Txt(tr("НАСТРОЙКИ", "CONFIG"), 16, White, true)
        Spacer(Modifier.height(6.dp))

        Section(tr("МОДЕЛЬ", "MODEL")) {
            val cur = Prefs.str("model_path", "")
            Txt(if (cur.isEmpty()) tr("модель не выбрана", "no model selected") else cur, 11, Dim)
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
            Btn(tr("ИМПОРТ .GGUF (SAF)", "IMPORT .GGUF (SAF)")) { onImportGguf() }
        }

        Section(tr("ИНФЕРЕНС", "INFERENCE")) {
            ChoiceRow(
                tr("Бэкенд", "Backend"), "backend", "cpu",
                listOf("cpu", "opencl", "hexagon"),
                listOf("CPU", "GPU (OpenCL)", "NPU (Hexagon HTP0)"),
            )
            Txt(LlamaEngine.backendInfo(), 11, Dim)
            Spacer(Modifier.height(6.dp))
            SliderIntRow("n_ctx", "n_ctx", 4096, 512f, 32768f)
            SliderIntRow("n_threads", "n_threads", 4, 1f, 8f)
            IntRow("n_batch", "n_batch", 512, 1, 8192)
            IntRow("n_ubatch", "n_ubatch", 512, 1, 8192)
            SwitchRow("flash_attn", "flash_attn", false)
            ChoiceRow("kv_cache", "kv_cache", "f16", listOf("f16", "q8_0", "q4_0"))
            ChoiceRow(
                tr("Шаблон чата", "Chat template"), "chat_template", "auto",
                listOf("auto", "chatml", "llama3", "mistral", "raw"),
            )
            Txt(tr("auto определяет шаблон по chat_template модели (GGUF)", "auto detects the template from the GGUF chat_template"), 10, Dim)
        }

        Section(tr("СЭМПЛИНГ", "SAMPLING")) {
            SwitchRow(tr("Мышление", "Thinking"), "enable_thinking", true)
            SliderStepIntRow(
                tr("Лимит токенов на рассуждения (0 = без лимита)", "Thinking token budget (0 = unlimited)"),
                "thinking_budget", 0, 0, 2048, 64,
            )
            Spacer(Modifier.height(6.dp))
            SliderFltRow("temperature", "temperature", 0.8f, 0f, 2f)
            SliderFltRow("top_p", "top_p", 0.95f, 0f, 1f)
            IntRow("top_k", "top_k", 40, 0, 1000)
            SliderFltRow("min_p", "min_p", 0.05f, 0f, 1f)
            SliderFltRow("repeat_penalty", "repeat_penalty", 1.1f, 0.5f, 2f)
            SliderFltRow("presence_penalty", "presence_penalty", 0f, -2f, 2f)
            SliderFltRow("frequency_penalty", "frequency_penalty", 0f, -2f, 2f)
            IntRow("max_tokens", "max_tokens", 512, 1, 32768)
            IntRow(tr("seed (-1 = случайно)", "seed (-1 = random)"), "seed", -1, -1, Int.MAX_VALUE)
            TextRow(tr("stop-последовательности (разделитель ||)", "stop sequences (separator ||)"), "stop", "")
        }

        Section(tr("СЕРВЕР", "SERVER")) {
            IntRow(tr("порт", "port"), "port", 8080, 1, 65535)
            SwitchRow(tr("bind 0.0.0.0 (доступ из LAN)", "bind 0.0.0.0 (LAN access)"), "bind_lan", false)
            SwitchRow(tr("отменять устаревший запрос", "cancel stale request"), "cancel_old", true)
            SwitchRow(tr("термозащита", "thermal guard"), "thermal_guard", true)
            Spacer(Modifier.height(6.dp))
            Row {
                Btn(tr("ПЕРЕЗАПУСТИТЬ", "RESTART SERVER")) { LlamaService.restart(ctx) }
                Spacer(Modifier.width(6.dp))
                Btn(tr("ОСТАНОВИТЬ", "STOP SERVER")) { LlamaService.stop(ctx) }
            }
        }

        Section(tr("СИСТЕМНЫЙ ПРОМПТ", "SYSTEM PROMPT")) {
            Row {
                Btn(tr("ПО УМОЛЧАНИЮ", "DEFAULT")) { Prefs.setStr("sys_prompt", D_SYS) }
                Spacer(Modifier.width(6.dp))
                Btn(tr("КОДЕР", "CODER")) { Prefs.setStr("sys_prompt", SYS_CODER) }
                Spacer(Modifier.width(6.dp))
                Btn(tr("КРАТКО", "TERSE")) { Prefs.setStr("sys_prompt", SYS_TERSE) }
            }
            Spacer(Modifier.height(6.dp))
            TextRow(tr("свой системный промпт", "custom system prompt"), "sys_prompt", D_SYS, singleLine = false)
        }

        Section(tr("ИНТЕРФЕЙС", "INTERFACE")) {
            ChoiceRow(tr("Язык", "Language"), "lang", "ru", listOf("ru", "en"), listOf("RU", "EN"))
            ChoiceRow(tr("фон", "background"), "bg", "#000000", listOf("#000000", "#0A0A0A", "#121212"))
            SliderIntRow(tr("граница dp", "border dp"), "border", 1, 0f, 2f)
            SliderIntRow(tr("угол dp", "corner dp"), "corner", 4, 0f, 16f)
            ChoiceRow(tr("шрифт", "font"), "font", "mono", listOf("mono", "sans"))
            SliderIntRow(tr("масштаб текста %", "text scale %"), "text_scale", 100, 85f, 130f)
            SwitchRow(tr("компактные отступы", "compact paddings"), "compact", false)
            SwitchRow(tr("панель телеметрии", "telemetry bar"), "telemetry", true)
        }

        Section(tr("WEB / СЕТЬ", "WEB / NETWORK")) {
            SwitchRow(tr("внешняя сеть в WebView", "allow external network in WebView"), "allow_network", false)
            TextRow(tr("токен HF (gated-репозитории)", "HF token (gated repos)"), "hf_token", "")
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
            Toast.makeText(ctx, tr("импортировано: ", "imported: ") + name, Toast.LENGTH_SHORT).show()
        } catch (e: Exception) {
            Toast.makeText(ctx, tr("импорт не удался: ", "import failed: ") + (e.message ?: "io"), Toast.LENGTH_LONG).show()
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
    print("\nPocketLLama project ready: gradle assembleDebug --no-daemon (JDK 17, Gradle 8.9+, NDK 27, CMake 3.22.1)")


if __name__ == "__main__":
    main()
