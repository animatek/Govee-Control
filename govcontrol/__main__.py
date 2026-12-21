"""python3 -m govcontrol"""
import sys
from pathlib import Path


def main() -> int:
    from PySide6.QtGui import QIcon
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtWidgets import QApplication

    from .ui import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Govee")
    app.setDesktopFileName("govee-control")
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("icon.svg"))))

    # un solo panel: si ya hay uno abierto, se le pide que se muestre y este se cierra
    s = QLocalSocket()
    s.connectToServer("govee-control")
    if s.waitForConnected(300):
        s.write(b"mostrar")
        s.waitForBytesWritten(300)
        return 0
    QLocalServer.removeServer("govee-control")
    server = QLocalServer()
    server.listen("govee-control")

    w = MainWindow()
    server.newConnection.connect(lambda: (server.nextPendingConnection(),
                                          w.showNormal(), w.raise_(), w.activateWindow()))
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
