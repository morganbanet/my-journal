import java.util.Properties

plugins {
    id("com.android.application")
}

// The key the app is signed with, kept outside the repository: ~/.my-journal-android (see android/README.md)
val signing = Properties().apply {
    val f = File(System.getProperty("user.home"), ".my-journal-android/signing.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}

android {
    namespace = "app.myjournal.phone"
    compileSdk = 36

    defaultConfig {
        applicationId = "app.myjournal.phone"
        minSdk = 30
        targetSdk = 36
        versionCode = 10
        versionName = "1.0.9"
    }

    signingConfigs {
        if (signing.getProperty("storeFile") != null) {
            create("release") {
                storeFile = file(signing.getProperty("storeFile"))
                storePassword = signing.getProperty("storePassword")
                keyAlias = signing.getProperty("keyAlias")
                keyPassword = signing.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        debug {
            applicationIdSuffix = ".test"            // a test build sits beside the real app, with its own logins
        }
        release {
            isMinifyEnabled = false
            if (signing.getProperty("storeFile") != null) signingConfig = signingConfigs.getByName("release")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation("com.google.android.gms:play-services-code-scanner:16.1.0")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
