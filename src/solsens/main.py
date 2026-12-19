"""Start the SOLSENS desktop application."""
import sys

from PyQt6.QtWidgets import QApplication

from solsens import __version__
from solsens.gui.controls import set_style
from solsens.gui.window import Window


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("SOLSENS")
    app.setApplicationVersion(__version__)
    set_style(app)
    window = Window()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
