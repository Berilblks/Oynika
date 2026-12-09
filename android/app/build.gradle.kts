import org.jetbrains.kotlin.gradle.dsl.JvmTarget
import java.util.Properties

plugins {
    id("com.android.application")
    id("kotlin-android")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

val uploadPropertiesFile = rootProject.file("key.properties")
val uploadProperties = Properties()
var uploadPropertiesReadable = false
if (uploadPropertiesFile.isFile) {
    try {
        uploadPropertiesFile.inputStream().use { uploadProperties.load(it) }
        uploadPropertiesReadable = true
    } catch (_: Exception) {
        // Do not print file contents or exception details containing credentials.
    }
}
val uploadStorePath = uploadProperties.getProperty("storeFile")
val uploadStoreFile = uploadStorePath?.takeIf { it.isNotBlank() }
    ?.let { rootProject.file(it) }

val validateReleaseSigning = tasks.register("validateReleaseSigning") {
    group = "verification"
    description = "Checks local upload signing configuration without displaying secrets."
    doLast {
        if (!uploadPropertiesReadable) {
            throw GradleException(
                "Release signing requires a readable android/key.properties. " +
                    "Copy android/key.properties.example and configure your upload key."
            )
        }
        val missingKeys = listOf("storeFile", "storePassword", "keyAlias", "keyPassword")
            .filter { uploadProperties.getProperty(it).isNullOrBlank() }
        if (missingKeys.isNotEmpty()) {
            throw GradleException(
                "Release signing is incomplete. Required property names: " +
                    missingKeys.joinToString(", ") + ". No debug signing fallback is allowed."
            )
        }
        if (uploadStoreFile?.isFile != true) {
            throw GradleException("Upload keystore file is missing or is not a regular file.")
        }
    }
}

// Guard every release task, including packaging tasks invoked directly.
// Debug builds and configuration-only tasks do not require upload credentials.
tasks.configureEach {
    if (name.contains("release", ignoreCase = true) && name != "validateReleaseSigning") {
        dependsOn(validateReleaseSigning)
    }
}

android {
    namespace = "com.oynika.app"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = "27.0.12077973"

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "com.oynika.app"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    signingConfigs {
        create("release") {
            storeFile = uploadStoreFile
            storePassword = uploadProperties.getProperty("storePassword")
            keyAlias = uploadProperties.getProperty("keyAlias")
            keyPassword = uploadProperties.getProperty("keyPassword")
        }
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.getByName("release")
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_11)
    }
}

flutter {
    source = "../.."
}
