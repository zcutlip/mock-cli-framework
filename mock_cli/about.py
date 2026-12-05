from . import __title__, __version__


class MockCLIAbout:

    def __str__(self):
        return f"{__title__} version {__version__}"
