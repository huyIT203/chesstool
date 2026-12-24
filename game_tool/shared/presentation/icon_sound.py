from game_tool.config import PROJECT_ROOT


def play_icon_sound(name):
    from PySide6.QtCore import QOperatingSystemVersion

    if QOperatingSystemVersion.currentType() == QOperatingSystemVersion.OSType.Windows:
        import winsound

        try:
            winsound.PlaySound(
                str(PROJECT_ROOT / "assets" / "jiggicons" / f"{name}.wav"),
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
            )
        except RuntimeError:
            pass
