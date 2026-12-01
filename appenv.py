"""Facts about the platform the app is running on."""
import os


def is_android() -> bool:
    # python-for-android sets this before starting the interpreter
    return "ANDROID_ARGUMENT" in os.environ
