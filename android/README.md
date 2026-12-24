# My Journal for Android

The phone app: a copy of your journal's logins, kept in step with My Journal on your PC over your Wi-Fi (both ways), and an autofill service that fills them in on websites. See **Your phone (Android)** in the [main README](../README.md) for using it.

Plain Kotlin and Android's own APIs (no AndroidX). The only library is Google's code scanner (`play-services-code-scanner`), which reads the pairing QR code without the app needing the camera permission.

| File | What's in it |
| --- | --- |
| `Crypto.kt` | scrypt, AES-256-GCM, the journal's sealed-logins format (`VaultFile`) and the messages between phone and PC (`Link`) |
| `Store.kt` | what the phone keeps (sealed), its keys in Android's keystore, and the logins while they're open (`Session`) |
| `Sync.kt` | finding your PC on the Wi-Fi and syncing with it; the background sync job |
| `Sites.kt` | which logins are for which website (the same rules as the browser extension) |
| `Maker.kt` | the password maker: passwords and passphrases, with the same choices as on your PC |
| `Tries.kt` | how long to wait after too many wrong passwords or PINs |
| `Autofill.kt`, `FillActivities.kt` | the autofill service, and its unlock and **Pick a login…** pages |
| `Page.kt`, `MainActivity.kt`, `Look.kt` | the app's pages, laid out on ruled paper like the journal's Passwords pages, in its three themes |

## Building it

You need a JDK (17 or later), Gradle 9.9 and the Android SDK (platform 36). Point `local.properties` at the SDK:

```
sdk.dir=C\:/Users/you/AppData/Local/Android/Sdk
```

Then, in this folder:

```
gradle testDebugUnitTest assembleRelease
```

A debug build installs as a separate app, **My Journal test** (`app.myjournal.phone.test`), beside the real one, with its own logins and pairing.

The unit tests check that the phone reads and writes exactly what the journal on your PC does (scrypt, the sealed logins, the messages), using vectors made by `journal.pyw`.

**Signing:** a release build is signed with the key in `~/.my-journal-android/signing.properties` (outside the repository):

```
storeFile=C:/Users/you/.my-journal-android/release.jks
storePassword=...
keyAlias=my-journal
keyPassword=...
```

Android only installs an update over the app if it's signed with the same key, so keep that folder safe. Without it, `assembleRelease` makes an unsigned APK.
